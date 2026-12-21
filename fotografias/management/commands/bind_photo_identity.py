from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from fotografias.models import IdentidadeFotografias


class Command(BaseCommand):
    help = 'Vincula um sub Keycloak previamente conferido a um usuário local; não cria usuários.'

    def add_arguments(self, parser):
        parser.add_argument('--subject', required=True)
        parser.add_argument('--username', required=True)

    def handle(self, *args, **options):
        issuer = getattr(settings, 'PHOTOS_JWT_ISSUER', '').rstrip('/')
        if not issuer or not options['subject'].strip() or len(options['subject']) > 255:
            raise CommandError('Issuer e subject válidos são obrigatórios.')
        try:
            user = get_user_model().objects.get(username=options['username'], is_active=True)
        except get_user_model().DoesNotExist as exc:
            raise CommandError('Usuário local ativo não encontrado.') from exc
        if not user.secretaria_id:
            raise CommandError('Usuário precisa de uma secretaria aprovada.')
        identity, _ = IdentidadeFotografias.objects.get_or_create(
            issuer=issuer, subject=options['subject'], defaults={'usuario': user, 'secretaria_id': user.secretaria_id})
        if identity.usuario_id != user.id or identity.secretaria_id != user.secretaria_id:
            raise CommandError('Subject já vinculado a outro usuário/secretaria; alteração automática recusada.')
        self.stdout.write('Vínculo de identidade confirmado.')
