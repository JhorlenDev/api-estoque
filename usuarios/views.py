from rest_framework import viewsets

from .models import Usuario
from .serializers import UsuarioSerializer


def parametro_booleano(valor):
    if valor is None:
        return None

    return valor.lower() in ["1", "true", "sim", "yes"]


class UsuarioViewSet(viewsets.ModelViewSet):
    queryset = Usuario.objects.select_related("secretaria").all()
    serializer_class = UsuarioSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        secretaria_id = self.request.query_params.get("secretaria")
        perfil = self.request.query_params.get("perfil")
        ativo = self.request.query_params.get("ativo")

        if secretaria_id:
            queryset = queryset.filter(secretaria_id=secretaria_id)

        if perfil:
            queryset = queryset.filter(perfil=perfil)

        ativo = parametro_booleano(ativo)

        if ativo is not None:
            queryset = queryset.filter(is_active=ativo)

        return queryset
