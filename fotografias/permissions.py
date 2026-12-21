from django.conf import settings
from rest_framework.permissions import BasePermission
from .authentication import AuthUnavailable


class StockPhotographyPermission(BasePermission):
    message = 'Sem permissão para fotografias do estoque.'

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated or not isinstance(request.auth, dict):
            return False
        source = getattr(settings, 'PHOTOS_ROLE_SOURCE', '')
        if source == 'realm':
            namespace = request.auth.get('realm_access', {})
        elif source == 'client':
            client = getattr(settings, 'PHOTOS_ROLE_CLIENT', '')
            if not isinstance(client, str) or not client.strip():
                raise AuthUnavailable()
            resources = request.auth.get('resource_access', {})
            namespace = resources.get(client, {}) if isinstance(resources, dict) else {}
        else:
            raise AuthUnavailable()
        # Never merge roles from arbitrary clients or from an ID token.
        roles = namespace.get('roles', []) if isinstance(namespace, dict) else []
        required_role = getattr(
            settings,
            'PHOTOS_REQUIRED_ROLE',
            'USER-ESTOQUE-SEMMALP',
        )
        return isinstance(roles, list) and required_role in roles
