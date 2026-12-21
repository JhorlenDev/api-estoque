from rest_framework import viewsets

from .models import Coordenador, Monitor, Secretaria, Setor
from .serializers import (
    CoordenadorSerializer,
    MonitorSerializer,
    SecretariaSerializer,
    SetorSerializer,
)


class SecretariaViewSet(viewsets.ModelViewSet):
    queryset = Secretaria.objects.all()
    serializer_class = SecretariaSerializer


class SetorViewSet(viewsets.ModelViewSet):
    queryset = Setor.objects.all()
    serializer_class = SetorSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        ativo = self.request.query_params.get("ativo")

        if ativo is not None:
            queryset = queryset.filter(
                ativo=ativo.lower() in ["1", "true", "sim", "yes"]
            )

        return queryset


class CoordenadorViewSet(viewsets.ModelViewSet):
    queryset = Coordenador.objects.select_related("secretaria", "setor").all()
    serializer_class = CoordenadorSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        secretaria_id = self.request.query_params.get("secretaria")

        if secretaria_id:
            queryset = queryset.filter(secretaria_id=secretaria_id)

        return queryset


class MonitorViewSet(viewsets.ModelViewSet):
    queryset = Monitor.objects.select_related("secretaria", "setor").all()
    serializer_class = MonitorSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        secretaria_id = self.request.query_params.get("secretaria")

        if secretaria_id:
            queryset = queryset.filter(secretaria_id=secretaria_id)

        return queryset
