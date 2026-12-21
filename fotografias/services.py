import hashlib
import json

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from .models import Fotografia, Galeria, OperacaoGaleria
from .storage import persist_image, private_path


class Conflict(APIException):
    status_code = 409
    default_detail = 'Conflito; atualize a galeria antes de tentar novamente.'


def photo_data(photo):
    return dict(id=str(photo.id), sha256=photo.sha256, mime=photo.mime,
                tamanho=photo.tamanho, largura=photo.largura, altura=photo.altura,
                ordem=photo.ordem, persistida=True,
                estado='removida' if photo.removida_em else 'ativa' if photo.ativa else 'preparada')


def snapshot(gallery):
    if gallery is None:
        return dict(id=None, versao=0, limite=5, principal=None, fotografias=[], preparadas=[])
    photos = list(gallery.fotografias.filter(removida_em__isnull=True).order_by('ordem', 'criado_em', 'id'))
    return dict(id=str(gallery.id), versao=gallery.versao, limite=gallery.limite,
                principal=str(gallery.principal_id) if gallery.principal_id else None,
                fotografias=[photo_data(p) for p in photos if p.ativa],
                preparadas=[photo_data(p) for p in photos if not p.ativa])


def lock_gallery(gallery):
    # Acquire a write lock also on SQLite. Contention may require client retry.
    Galeria.objects.filter(pk=gallery.pk).update(versao=F('versao'))
    gallery.refresh_from_db()
    return gallery


@transaction.atomic
def upload_photo(gallery, photo_id, prepared, user):
    gallery = lock_gallery(gallery)
    existing = Fotografia.objects.filter(pk=photo_id).first()
    if existing is not None:
        if existing.galeria_id != gallery.id or existing.sha256 != prepared['sha256']:
            raise Conflict('UUID já utilizado com outro conteúdo ou vínculo.')
        # Repair missing files after an interrupted write, without reviving tombstones.
        if not existing.removida_em:
            persist_image(gallery.id, photo_id, prepared)
        return photo_data(existing), False
    # Bound unpublished staging independently from the active-gallery limit.
    if gallery.fotografias.filter(ativa=False, removida_em__isnull=True).count() >= 10:
        raise Conflict('Finalize ou descarte fotografias preparadas antes de enviar outras.')
    original, thumbnail = persist_image(gallery.id, photo_id, prepared)
    photo = Fotografia.objects.create(
        id=photo_id, galeria=gallery, arquivo=original, miniatura=thumbnail,
        autor=user, **{key: prepared[key] for key in ['sha256', 'mime', 'tamanho', 'largura', 'altura']})
    return photo_data(photo), True


@transaction.atomic
def mutate_gallery(gallery, data, user, *, require_principal=False):
    gallery = lock_gallery(gallery)
    canonical = dict(versao=data['versao'], fotografias=[str(i) for i in data['fotografias']],
                     principal=str(data['principal']) if data['principal'] else None,
                     descartar=[str(i) for i in data.get('descartar', [])])
    digest = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    previous = OperacaoGaleria.objects.filter(pk=data['operacao']).first()
    if previous:
        if previous.galeria_id != gallery.id or previous.autor_id != user.id or previous.payload_sha256 != digest:
            raise Conflict('Operação já utilizada com outro conteúdo, autor ou vínculo.')
        return previous.resultado
    if gallery.versao != data['versao']:
        raise Conflict('Versão desatualizada da galeria.')
    ids = data['fotografias']
    discard = data.get('descartar', [])
    if len(ids) > gallery.limite:
        raise ValidationError(f'Limite de {gallery.limite} fotografias ativas.')
    if require_principal and bool(ids) != bool(data['principal']):
        raise ValidationError('Esta galeria precisa de uma fotografia principal.')
    photos = list(gallery.fotografias.filter(pk__in=ids + discard, removida_em__isnull=True))
    if len(photos) != len(ids) + len(discard):
        raise ValidationError('Fotografia inexistente, removida ou vinculada a outro registro.')
    for photo in photos:
        if photo.id in ids and (not private_path(photo.arquivo).is_file() or not private_path(photo.miniatura).is_file()):
            raise Conflict('Arquivo pendente de recuperação; reenvie antes de vincular.')
    gallery.fotografias.filter(ativa=True).exclude(pk__in=ids).update(ativa=False, removida_em=timezone.now())
    gallery.fotografias.filter(pk__in=discard).update(ativa=False, removida_em=timezone.now())
    for position, photo_id in enumerate(ids):
        gallery.fotografias.filter(pk=photo_id).update(ativa=True, ordem=position)
    gallery.principal_id = data['principal']
    gallery.versao += 1
    gallery.save(update_fields=['principal', 'versao'])
    result = snapshot(gallery)
    OperacaoGaleria.objects.create(id=data['operacao'], galeria=gallery, autor=user,
                                  payload_sha256=digest, resultado=result)
    return result
