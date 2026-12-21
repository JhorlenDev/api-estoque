from django.db import models
from rest_framework import viewsets

from .models import Categoria, Entrada, Produto, Saida
from .serializers import (
    CategoriaSerializer,
    EntradaSerializer,
    ProdutoSerializer,
    SaidaSerializer,
)


def parametro_booleano(valor):
    if valor is None:
        return None

    return valor.lower() in ["1", "true", "sim", "yes"]


class CategoriaViewSet(viewsets.ModelViewSet):
    queryset = Categoria.objects.select_related("secretaria").all()
    serializer_class = CategoriaSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        secretaria_id = self.request.query_params.get("secretaria")
        ativo = parametro_booleano(self.request.query_params.get("ativo"))
        if secretaria_id:
            queryset = queryset.filter(secretaria_id=secretaria_id)
        if ativo is not None:
            queryset = queryset.filter(ativo=ativo)
        return queryset


class ProdutoViewSet(viewsets.ModelViewSet):
    queryset = Produto.objects.select_related("secretaria", "cadastrado_por").all()
    serializer_class = ProdutoSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        secretaria_id = self.request.query_params.get("secretaria")
        ativo = self.request.query_params.get("ativo")
        estoque_baixo = self.request.query_params.get("estoque_baixo")

        if secretaria_id:
            queryset = queryset.filter(secretaria_id=secretaria_id)

        ativo = parametro_booleano(ativo)
        estoque_baixo = parametro_booleano(estoque_baixo)

        if ativo is not None:
            queryset = queryset.filter(ativo=ativo)

        if estoque_baixo is not None:
            if estoque_baixo:
                queryset = queryset.filter(
                    quantidade_atual__lte=models.F("estoque_minimo")
                )
            else:
                queryset = queryset.filter(
                    quantidade_atual__gt=models.F("estoque_minimo")
                )

        return queryset


class EntradaViewSet(viewsets.ModelViewSet):
    queryset = (
        Entrada.objects
        .select_related(
            "secretaria",
            "registrado_por",
        )
        .prefetch_related(
            "itens",
            "itens__produto",
        )
        .all()
    )
    serializer_class = EntradaSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        queryset = super().get_queryset()

        secretaria_id = self.request.query_params.get("secretaria")

        if secretaria_id:
            queryset = queryset.filter(secretaria_id=secretaria_id)

        return queryset


class SaidaViewSet(viewsets.ModelViewSet):
    queryset = (
        Saida.objects
        .select_related(
            "secretaria",
            "coordenador",
            "coordenador__setor",
            "monitor",
            "monitor__setor",
            "liberado_por",
        )
        .prefetch_related(
            "itens",
            "itens__produto",
        )
        .all()
    )
    serializer_class = SaidaSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        queryset = super().get_queryset()

        secretaria_id = self.request.query_params.get("secretaria")
        coordenador_id = self.request.query_params.get("coordenador")
        monitor_id = self.request.query_params.get("monitor")

        if secretaria_id:
            queryset = queryset.filter(secretaria_id=secretaria_id)

        if coordenador_id:
            queryset = queryset.filter(coordenador_id=coordenador_id)

        if monitor_id:
            queryset = queryset.filter(monitor_id=monitor_id)

        return queryset
