"""Read-only diagnostics: never takes, prints or stores a token."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlparse

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from fotografias.authentication import OIDC_REQUEST_HEADERS, trusted_https_url


class Command(BaseCommand):
    help = 'Verifica configuração de autenticação; --network consulta apenas discovery/JWKS públicos.'

    def add_arguments(self, parser):
        parser.add_argument('--network', action='store_true')

    def handle(self, *args, **options):
        issuer = settings.PHOTOS_JWT_ISSUER
        uri = settings.PHOTOS_JWT_JWKS_URI
        pending = []
        if not trusted_https_url(issuer):
            pending.append('PHOTOS_JWT_ISSUER')
        if not settings.PHOTOS_JWT_AUDIENCE.strip():
            pending.append('PHOTOS_JWT_AUDIENCE')
        if not trusted_https_url(uri) or urlparse(uri).netloc != urlparse(issuer).netloc:
            pending.append('PHOTOS_JWT_JWKS_URI')
        if settings.PHOTOS_ROLE_SOURCE not in ('realm', 'client'):
            pending.append('PHOTOS_ROLE_SOURCE')
        elif settings.PHOTOS_ROLE_SOURCE == 'client' and not settings.PHOTOS_ROLE_CLIENT.strip():
            pending.append('PHOTOS_ROLE_CLIENT')
        if not settings.PHOTOS_JWT_AUTHORIZED_PARTY:
            pending.append('PHOTOS_JWT_AUTHORIZED_PARTY')
        self.stdout.write('Configuração: ' + ('pendente: ' + ', '.join(pending) if pending else 'preenchida'))
        network_ok = not options['network']
        if options['network'] and trusted_https_url(issuer):
            try:
                with urlopen(Request(issuer.rstrip('/') + '/.well-known/openid-configuration',
                                     headers=OIDC_REQUEST_HEADERS), timeout=10) as response:
                    discovery = json.load(response)
                discovered = discovery.get('jwks_uri', '')
                if discovery.get('issuer') != issuer or not trusted_https_url(discovered) or urlparse(discovered).netloc != urlparse(issuer).netloc:
                    raise ValueError()
                if uri and discovered != uri:
                    raise ValueError()
                with urlopen(Request(discovered, headers=OIDC_REQUEST_HEADERS), timeout=10) as response:
                    keys = json.load(response)
                network_ok = any(k.get('kty') == 'RSA' and k.get('use') == 'sig'
                                 and k.get('alg') == 'RS256' for k in keys.get('keys', []) if isinstance(k, dict))
                self.stdout.write('Discovery e JWKS: ' + ('compatíveis com RS256' if network_ok else 'RS256 não confirmado'))
            except HTTPError as exc:
                self.stdout.write(f'Discovery/JWKS: HTTP {exc.code}; conteúdo da resposta omitido.')
            except (URLError, OSError, ValueError, TypeError, AttributeError):
                self.stdout.write('Discovery/JWKS: indisponível ou resposta incompatível; detalhes omitidos.')
        if pending or not network_ok:
            raise CommandError('Integração real pendente; acesso não liberado por esta verificação.')
        self.stdout.write('Configuração verificada. Token real e vínculo local ainda precisam de teste autorizado.')
