"""Stock-specific associations; the gallery/storage services are domain independent."""
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import NotFound

from estoque.models import Entrada, Produto, Saida
from .models import Galeria, VinculoEstoque
from .services import mutate_gallery, upload_photo


def authorized_owner(request, tipo, pk):
    adapters = {'produtos': (Produto, 'produto'), 'entradas': (Entrada, 'entrada'), 'saidas': (Saida, 'saida')}
    if tipo not in adapters or request.user.secretaria_id is None:
        raise NotFound()
    model, field = adapters[tipo]
    owner = get_object_or_404(model, pk=pk, secretaria_id=request.user.secretaria_id, secretaria__ativa=True)
    gallery = find_gallery(field, owner)
    if gallery is not None and gallery.referencia.get('secretaria_id') != request.user.secretaria_id:
        # An edit through a legacy endpoint must not transfer access to evidence.
        raise NotFound()
    return owner, field


def find_gallery(field, owner):
    binding = VinculoEstoque.objects.select_related('galeria').filter(**{field: owner}).first()
    return binding.galeria if binding else None


def ensure_gallery(field, owner):
    gallery = find_gallery(field, owner)
    if gallery is None:
        gallery = Galeria.objects.create(limite=5, referencia={
            'modulo': 'estoque', 'tipo': field, 'registro_id': owner.pk,
            'secretaria_id': owner.secretaria_id,
        })
        VinculoEstoque.objects.create(galeria=gallery, **{field: owner})
    return gallery


@transaction.atomic
def upload_for_stock(field, owner, photo_id, prepared, user):
    return upload_photo(ensure_gallery(field, owner), photo_id, prepared, user)


@transaction.atomic
def mutate_for_stock(field, owner, data, user):
    return mutate_gallery(ensure_gallery(field, owner), data, user, require_principal=field == 'produto')
