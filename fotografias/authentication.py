from functools import lru_cache
from urllib.parse import urlparse

import jwt
from django.conf import settings
from django.views.decorators.debug import sensitive_variables
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed, APIException

from .models import IdentidadeFotografias


class AuthUnavailable(APIException):
    status_code = 503
    default_detail = 'Autorização de fotografias indisponível ou não configurada.'


OIDC_REQUEST_HEADERS = {
    'User-Agent': 'SIGEST-API/1.0',
    'Accept': 'application/json',
}


@lru_cache(maxsize=4)
def jwks_client(uri):
    # Trusted configuration only, never jku/x5u or issuer supplied by a token.
    return jwt.PyJWKClient(
        uri,
        headers=OIDC_REQUEST_HEADERS,
        timeout=5,
        lifespan=300,
    )


def trusted_https_url(value):
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return (parsed.scheme == 'https' and bool(parsed.hostname)
            and not parsed.username and not parsed.password
            and not parsed.query and not parsed.fragment)


class KeycloakPhotographyAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return 'Bearer'

    @sensitive_variables()
    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header:
            return None
        if len(header) != 2 or header[0].lower() != b'bearer':
            raise AuthenticationFailed('Token Bearer obrigatório.')
        issuer = getattr(settings, 'PHOTOS_JWT_ISSUER', '')
        audience = getattr(settings, 'PHOTOS_JWT_AUDIENCE', '')
        jwks_uri = getattr(settings, 'PHOTOS_JWT_JWKS_URI', '')
        authorized_party = getattr(settings, 'PHOTOS_JWT_AUTHORIZED_PARTY', '')
        if (not trusted_https_url(issuer) or not trusted_https_url(jwks_uri)
                or urlparse(issuer).netloc != urlparse(jwks_uri).netloc
                or not isinstance(audience, str) or not audience.strip()
                or not isinstance(authorized_party, str) or not authorized_party):
            raise AuthUnavailable()
        try:
            token = header[1].decode('ascii')
            untrusted_header = jwt.get_unverified_header(token)
            if untrusted_header.get('alg') != 'RS256' or not untrusted_header.get('kid'):
                raise AuthenticationFailed('Token inválido.')
            key = jwks_client(jwks_uri).get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=['RS256'], audience=audience,
                                issuer=issuer, options={'require': ['exp', 'iat', 'iss', 'aud', 'sub', 'azp']})
            if claims.get('typ') != 'Bearer':
                raise AuthenticationFailed('É necessário um access token.')
            if claims['azp'] != authorized_party:
                raise AuthenticationFailed('Cliente não autorizado para esta API.')
        except jwt.PyJWKClientConnectionError as exc:
            raise AuthUnavailable() from exc
        except (jwt.PyJWTError, UnicodeError, ValueError, TypeError) as exc:
            raise AuthenticationFailed('Token inválido ou expirado.') from exc
        identity = IdentidadeFotografias.objects.select_related('usuario', 'usuario__secretaria').filter(
            issuer=issuer, subject=claims['sub']).first()
        if (identity is None or not identity.usuario.is_active or identity.secretaria_id is None
                or identity.secretaria_id != identity.usuario.secretaria_id):
            raise AuthenticationFailed('Identidade não habilitada para fotografias.')
        return identity.usuario, claims
