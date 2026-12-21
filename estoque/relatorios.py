from decimal import Decimal

from django.db import models
from django.db.models import Sum
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import EntradaItem, Produto, SaidaItem


def decimal_para_texto(valor):
    return f"{valor or Decimal('0.00'):.2f}"


def aplicar_filtros_produto(queryset, params):
    secretaria_id = params.get("secretaria")
    ativo = params.get("ativo")

    if secretaria_id:
        queryset = queryset.filter(secretaria_id=secretaria_id)

    if ativo is not None:
        queryset = queryset.filter(
            ativo=ativo.lower() in ["1", "true", "sim", "yes"]
        )

    return queryset


def aplicar_filtros_periodo(queryset, params, campo_data):
    data_inicio = params.get("data_inicio")
    data_fim = params.get("data_fim")

    if data_inicio:
        queryset = queryset.filter(**{f"{campo_data}__date__gte": data_inicio})

    if data_fim:
        queryset = queryset.filter(**{f"{campo_data}__date__lte": data_fim})

    return queryset


class ResumoRelatorioView(APIView):
    def get(self, request):
        produtos = aplicar_filtros_produto(
            Produto.objects.all(),
            request.query_params,
        )
        entradas = EntradaItem.objects.filter(
            entrada__secretaria_id__in=produtos.values("secretaria_id")
        )
        saidas = SaidaItem.objects.filter(
            saida__secretaria_id__in=produtos.values("secretaria_id")
        )

        secretaria_id = request.query_params.get("secretaria")

        if secretaria_id:
            entradas = entradas.filter(entrada__secretaria_id=secretaria_id)
            saidas = saidas.filter(saida__secretaria_id=secretaria_id)

        total_entradas = entradas.aggregate(total=Sum("quantidade"))["total"]
        total_saidas = saidas.aggregate(total=Sum("quantidade"))["total"]

        estoque_baixo = [
            produto
            for produto in produtos
            if produto.quantidade_atual <= produto.estoque_minimo
        ]

        return Response(
            {
                "produtos": produtos.count(),
                "produtos_ativos": produtos.filter(ativo=True).count(),
                "produtos_estoque_baixo": len(estoque_baixo),
                "quantidade_total_atual": decimal_para_texto(
                    produtos.aggregate(total=Sum("quantidade_atual"))["total"]
                ),
                "quantidade_total_entradas": decimal_para_texto(total_entradas),
                "quantidade_total_saidas": decimal_para_texto(total_saidas),
            }
        )


class EstoqueAtualRelatorioView(APIView):
    def get(self, request):
        produtos = aplicar_filtros_produto(
            Produto.objects.select_related("secretaria"),
            request.query_params,
        )

        dados = [
            {
                "produto": produto.id,
                "produto_nome": produto.nome,
                "secretaria": produto.secretaria_id,
                "secretaria_nome": produto.secretaria.nome,
                "unidade_medida": produto.unidade_medida,
                "quantidade_atual": decimal_para_texto(produto.quantidade_atual),
                "estoque_minimo": decimal_para_texto(produto.estoque_minimo),
                "estoque_baixo": produto.estoque_baixo,
                "ativo": produto.ativo,
            }
            for produto in produtos
        ]

        return Response(dados)


class EstoqueBaixoRelatorioView(APIView):
    def get(self, request):
        produtos = aplicar_filtros_produto(
            Produto.objects.select_related("secretaria"),
            request.query_params,
        )
        produtos = produtos.filter(quantidade_atual__lte=models.F("estoque_minimo"))

        dados = [
            {
                "produto": produto.id,
                "produto_nome": produto.nome,
                "secretaria": produto.secretaria_id,
                "secretaria_nome": produto.secretaria.nome,
                "unidade_medida": produto.unidade_medida,
                "quantidade_atual": decimal_para_texto(produto.quantidade_atual),
                "estoque_minimo": decimal_para_texto(produto.estoque_minimo),
            }
            for produto in produtos
        ]

        return Response(dados)


class EntradasRelatorioView(APIView):
    def get(self, request):
        itens = EntradaItem.objects.select_related(
            "entrada",
            "entrada__secretaria",
            "entrada__registrado_por",
            "produto",
        )
        itens = aplicar_filtros_periodo(
            itens,
            request.query_params,
            "entrada__data",
        )

        secretaria_id = request.query_params.get("secretaria")
        produto_id = request.query_params.get("produto")

        if secretaria_id:
            itens = itens.filter(entrada__secretaria_id=secretaria_id)

        if produto_id:
            itens = itens.filter(produto_id=produto_id)

        dados = [
            {
                "entrada": item.entrada_id,
                "data": item.entrada.data,
                "secretaria": item.entrada.secretaria_id,
                "secretaria_nome": item.entrada.secretaria.nome,
                "registrado_por": item.entrada.registrado_por_id,
                "registrado_por_nome": (
                    item.entrada.registrado_por.get_full_name()
                    or item.entrada.registrado_por.username
                ),
                "produto": item.produto_id,
                "produto_nome": item.produto.nome,
                "unidade_medida": item.produto.unidade_medida,
                "quantidade": decimal_para_texto(item.quantidade),
                "observacao": item.entrada.observacao,
            }
            for item in itens.order_by("-entrada__data", "produto__nome")
        ]

        return Response(dados)


class SaidasRelatorioView(APIView):
    def get(self, request):
        itens = SaidaItem.objects.select_related(
            "saida",
            "saida__secretaria",
            "saida__coordenador",
            "saida__monitor",
            "saida__liberado_por",
            "produto",
        )
        itens = aplicar_filtros_periodo(
            itens,
            request.query_params,
            "saida__data",
        )

        secretaria_id = request.query_params.get("secretaria")
        produto_id = request.query_params.get("produto")
        coordenador_id = request.query_params.get("coordenador")
        monitor_id = request.query_params.get("monitor")

        if secretaria_id:
            itens = itens.filter(saida__secretaria_id=secretaria_id)

        if produto_id:
            itens = itens.filter(produto_id=produto_id)

        if coordenador_id:
            itens = itens.filter(saida__coordenador_id=coordenador_id)

        if monitor_id:
            itens = itens.filter(saida__monitor_id=monitor_id)

        dados = [serializar_saida_item(item) for item in itens.order_by("-saida__data")]

        return Response(dados)


class ExtratoProdutoRelatorioView(APIView):
    def get(self, request):
        produto_id = request.query_params.get("produto")

        if not produto_id:
            return Response(
                {"produto": "Informe o produto para gerar o extrato."},
                status=400,
            )

        try:
            produto = Produto.objects.select_related("secretaria").get(id=produto_id)
        except Produto.DoesNotExist:
            return Response({"produto": "Produto não encontrado."}, status=404)

        entradas = EntradaItem.objects.filter(produto=produto).select_related(
            "entrada",
            "entrada__secretaria",
            "entrada__registrado_por",
        )
        saidas = SaidaItem.objects.filter(produto=produto).select_related(
            "saida",
            "saida__secretaria",
            "saida__coordenador",
            "saida__monitor",
            "saida__liberado_por",
        )

        entradas = aplicar_filtros_periodo(
            entradas,
            request.query_params,
            "entrada__data",
        )
        saidas = aplicar_filtros_periodo(saidas, request.query_params, "saida__data")

        movimentos = []

        for item in entradas:
            movimentos.append(
                {
                    "data": item.entrada.data,
                    "tipo": "entrada",
                    "movimentacao": item.entrada_id,
                    "quantidade": item.quantidade,
                    "responsavel_nome": (
                        item.entrada.registrado_por.get_full_name()
                        or item.entrada.registrado_por.username
                    ),
                    "observacao": item.entrada.observacao,
                }
            )

        for item in saidas:
            movimentos.append(
                {
                    "data": item.saida.data,
                    "tipo": "saida",
                    "movimentacao": item.saida_id,
                    "quantidade": item.quantidade,
                    "responsavel_nome": destinatario_nome(item.saida),
                    "observacao": item.saida.observacao,
                }
            )

        saldo = Decimal("0.00")
        dados_movimentos = []

        for movimento in sorted(movimentos, key=lambda item: item["data"]):
            if movimento["tipo"] == "entrada":
                saldo += movimento["quantidade"]
            else:
                saldo -= movimento["quantidade"]

            dados_movimentos.append(
                {
                    **movimento,
                    "quantidade": decimal_para_texto(movimento["quantidade"]),
                    "saldo": decimal_para_texto(saldo),
                }
            )

        return Response(
            {
                "produto": produto.id,
                "produto_nome": produto.nome,
                "secretaria": produto.secretaria_id,
                "secretaria_nome": produto.secretaria.nome,
                "unidade_medida": produto.unidade_medida,
                "quantidade_atual": decimal_para_texto(produto.quantidade_atual),
                "movimentos": dados_movimentos,
            }
        )


class EntregasDestinatarioRelatorioView(APIView):
    def get(self, request):
        itens = SaidaItem.objects.select_related(
            "saida",
            "saida__secretaria",
            "saida__coordenador",
            "saida__monitor",
            "produto",
        )
        itens = aplicar_filtros_periodo(
            itens,
            request.query_params,
            "saida__data",
        )

        secretaria_id = request.query_params.get("secretaria")
        coordenador_id = request.query_params.get("coordenador")
        monitor_id = request.query_params.get("monitor")

        if secretaria_id:
            itens = itens.filter(saida__secretaria_id=secretaria_id)

        if coordenador_id:
            itens = itens.filter(saida__coordenador_id=coordenador_id)

        if monitor_id:
            itens = itens.filter(saida__monitor_id=monitor_id)

        resumo = {}

        for item in itens:
            tipo = "coordenador" if item.saida.coordenador_id else "monitor"
            destinatario_id = item.saida.coordenador_id or item.saida.monitor_id
            chave = (
                tipo,
                destinatario_id,
                item.produto_id,
            )

            if chave not in resumo:
                resumo[chave] = {
                    "destinatario_tipo": tipo,
                    "destinatario": destinatario_id,
                    "destinatario_nome": destinatario_nome(item.saida),
                    "produto": item.produto_id,
                    "produto_nome": item.produto.nome,
                    "unidade_medida": item.produto.unidade_medida,
                    "quantidade_total": Decimal("0.00"),
                }

            resumo[chave]["quantidade_total"] += item.quantidade

        dados = [
            {
                **item,
                "quantidade_total": decimal_para_texto(item["quantidade_total"]),
            }
            for item in resumo.values()
        ]

        dados.sort(
            key=lambda item: (
                item["destinatario_tipo"],
                item["destinatario_nome"],
                item["produto_nome"],
            )
        )

        return Response(dados)


def destinatario_nome(saida):
    if saida.coordenador_id:
        return saida.coordenador.nome

    return saida.monitor.nome


def serializar_saida_item(item):
    tipo = "coordenador" if item.saida.coordenador_id else "monitor"
    destinatario_id = item.saida.coordenador_id or item.saida.monitor_id

    return {
        "saida": item.saida_id,
        "data": item.saida.data,
        "secretaria": item.saida.secretaria_id,
        "secretaria_nome": item.saida.secretaria.nome,
        "destinatario_tipo": tipo,
        "destinatario": destinatario_id,
        "destinatario_nome": destinatario_nome(item.saida),
        "liberado_por": item.saida.liberado_por_id,
        "liberado_por_nome": (
            item.saida.liberado_por.get_full_name()
            or item.saida.liberado_por.username
        ),
        "produto": item.produto_id,
        "produto_nome": item.produto.nome,
        "unidade_medida": item.produto.unidade_medida,
        "quantidade": decimal_para_texto(item.quantidade),
        "observacao": item.saida.observacao,
    }
