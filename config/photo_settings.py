"""Private photographs in the existing stock API. JWT remains fail-closed."""
import os
from pathlib import Path

PHOTOS_PRIVATE_ROOT = str(Path(__file__).resolve().parent.parent / ".private-photos")
PHOTOS_JWT_ISSUER = os.environ.get('PHOTOS_JWT_ISSUER', 'https://sso.tefe.am.gov.br/realms/prefeitura')
# Deliberately no guessed audience; authenticated requests fail closed until set.
PHOTOS_JWT_AUDIENCE = os.environ.get('PHOTOS_JWT_AUDIENCE', '')
# Confirm jwks_uri from discovery/admin; do not silently assume an accessible URL.
PHOTOS_JWT_JWKS_URI = os.environ.get('PHOTOS_JWT_JWKS_URI', '')
# This identifies the Flutter client (azp), not the API audience (aud).
# PHOTOS_JWT_AZP is the public environment name used by the deployment
# instructions; keep the older setting as a compatibility alias.
PHOTOS_JWT_AUTHORIZED_PARTY = os.environ.get(
    'PHOTOS_JWT_AZP',
    os.environ.get('PHOTOS_JWT_AUTHORIZED_PARTY', 'app-mobile'),
)
# Required role is explicit and fail-closed. The default preserves the role
# already required by the SIGEST application.
PHOTOS_REQUIRED_ROLE = os.environ.get(
    'PHOTOS_REQUIRED_ROLE',
    'USER-ESTOQUE-SEMMALP',
)
# Explicit policy: "realm" or "client"; no role namespace is assumed.
PHOTOS_ROLE_SOURCE = os.environ.get('PHOTOS_ROLE_SOURCE', '')
PHOTOS_ROLE_CLIENT = os.environ.get('PHOTOS_ROLE_CLIENT', '')
PHOTOS_MAX_BYTES = 10 * 1024 * 1024
PHOTOS_MAX_PIXELS = 24_000_000
FILE_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
