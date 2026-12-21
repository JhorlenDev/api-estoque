from django.db import IntegrityError, transaction
from rest_framework import serializers

from .models import (
    Categoria,
    Entrada,
    EntradaItem,
    Produto,
    Saida,
    SaidaItem,
)
from .normalization import normalize_product_name


def duplicate_product_error(secretaria, nome):
    normalized = normalize_product_name(nome)
    duplicate = (
        Produto.objects.filter(
            secretaria=secretaria,
            nome_normalizado=normalized,
        )
        .order_by("id")
        .first()
    )
    return {
        "code": "duplicate_product",
        "message": "Já existe um produto cadastrado com esse nome.",
        "produto_id": duplicate.id if duplicate else None,
        "produto_nome": duplicate.nome if duplicate else nome,
        "produto_ativo": duplicate.ativo if duplicate else None,
    }


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = [
            "id",
            "secretaria",
            "nome",
            "nome_normalizado",
            "icone",
            "ativo",
            "criado_em",
            "atualizado_em",
        ]
        read_only_fields = [
            "id",
            "nome_normalizado",
            "criado_em",
            "atualizado_em",
        ]

    def validate(self, attrs):
        nome = (attrs.get("nome") or getattr(self.instance, "nome", "")).strip()
        secretaria = attrs.get("secretaria") or getattr(
            self.instance,
            "secretaria",
            None,
        )
        if not nome:
            raise serializers.ValidationError(
                {"nome": "Informe o nome da categoria."}
            )
        if secretaria is None:
            raise serializers.ValidationError(
                {"secretaria": "Informe a secretaria da categoria."}
            )
        normalized = normalize_product_name(nome)
        duplicate = Categoria.objects.filter(
            secretaria=secretaria,
            nome_normalizado=normalized,
        )
        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError(
                {"nome": "Já existe uma categoria com esse nome."}
            )
        attrs["nome"] = nome
        return attrs

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except IntegrityError as error:
            if "nome_normalizado" in str(error):
                raise serializers.ValidationError(
                    {"nome": "Já existe uma categoria com esse nome."}
                ) from error
            raise

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except IntegrityError as error:
            if "nome_normalizado" in str(error):
                raise serializers.ValidationError(
                    {"nome": "Já existe uma categoria com esse nome."}
                ) from error
            raise


class ProdutoSerializer(serializers.ModelSerializer):
    secretaria_nome = serializers.CharField(
        source="secretaria.nome",
        read_only=True,
    )
    cadastrado_por_nome = serializers.SerializerMethodField()
    estoque_baixo = serializers.BooleanField(read_only=True)

    class Meta:
        model = Produto
        fields = [
            "id",
            "secretaria",
            "secretaria_nome",
            "cadastrado_por",
            "cadastrado_por_nome",
            "nome",
            "categoria",
            "icone",
            "descricao",
            "unidade_medida",
            "quantidade_atual",
            "estoque_minimo",
            "estoque_baixo",
            "ativo",
            "criado_em",
            "atualizado_em",
        ]

        read_only_fields = [
            "id",
            "secretaria_nome",
            "cadastrado_por_nome",
            "quantidade_atual",
            "estoque_baixo",
            "criado_em",
            "atualizado_em",
        ]

    def get_cadastrado_por_nome(self, obj):
        if not obj.cadastrado_por:
            return ""

        return obj.cadastrado_por.get_full_name() or obj.cadastrado_por.username

    def validate(self, attrs):
        if "quantidade_atual" in self.initial_data:
            raise serializers.ValidationError(
                {
                    "quantidade_atual": (
                        "A quantidade atual é controlada por entradas e saídas."
                    )
                }
            )

        secretaria = attrs.get("secretaria") or getattr(
            self.instance,
            "secretaria",
            None,
        )
        usuario = attrs.get("cadastrado_por") or getattr(
            self.instance,
            "cadastrado_por",
            None,
        )

        if secretaria and usuario and usuario.secretaria_id != secretaria.id:
            raise serializers.ValidationError(
                {
                    "cadastrado_por": (
                        "O usuário não pertence a essa secretaria."
                    )
                }
            )

        nome = attrs.get("nome") or getattr(self.instance, "nome", "")
        nome_normalizado = normalize_product_name(nome)
        duplicates = Produto.objects.filter(
            secretaria=secretaria,
            nome_normalizado=nome_normalizado,
        )
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        duplicate = duplicates.order_by("id").first()
        if duplicate:
            raise serializers.ValidationError(
                {"nome": duplicate_product_error(secretaria, nome)}
            )

        return attrs

    def _canonicalize_category(self, validated_data):
        secretaria = validated_data.get("secretaria") or getattr(
            self.instance,
            "secretaria",
            None,
        )
        nome = (
            validated_data.get("categoria")
            if "categoria" in validated_data
            else getattr(self.instance, "categoria", "")
        )
        nome = (nome or "").strip()
        if not secretaria or not nome:
            validated_data["categoria"] = nome
            return validated_data

        normalized = normalize_product_name(nome)
        try:
            with transaction.atomic():
                categoria, _ = Categoria.objects.get_or_create(
                    secretaria=secretaria,
                    nome_normalizado=normalized,
                    defaults={"nome": nome},
                )
        except IntegrityError:
            categoria = Categoria.objects.get(
                secretaria=secretaria,
                nome_normalizado=normalized,
            )
        validated_data["categoria"] = categoria.nome
        return validated_data

    @transaction.atomic
    def create(self, validated_data):
        validated_data = self._canonicalize_category(validated_data)
        try:
            return super().create(validated_data)
        except IntegrityError as error:
            if (
                "uniq_produto_secretaria_nome_normalizado" in str(error)
                or "nome_normalizado" in str(error)
            ):
                raise serializers.ValidationError(
                    {
                        "nome": duplicate_product_error(
                            validated_data.get("secretaria"),
                            validated_data.get("nome", ""),
                        )
                    }
                ) from error
            raise

    def update(self, instance, validated_data):
        validated_data = self._canonicalize_category(validated_data)
        try:
            return super().update(instance, validated_data)
        except IntegrityError as error:
            if (
                "uniq_produto_secretaria_nome_normalizado" in str(error)
                or "nome_normalizado" in str(error)
            ):
                secretaria = validated_data.get(
                    "secretaria", instance.secretaria
                )
                nome = validated_data.get("nome", instance.nome)
                raise serializers.ValidationError(
                    {"nome": duplicate_product_error(secretaria, nome)}
                ) from error
            raise


class EntradaItemSerializer(serializers.ModelSerializer):
    produto_nome = serializers.CharField(
        source="produto.nome",
        read_only=True,
    )
    unidade_medida = serializers.CharField(
        source="produto.unidade_medida",
        read_only=True,
    )

    class Meta:
        model = EntradaItem
        fields = [
            "id",
            "produto",
            "produto_nome",
            "unidade_medida",
            "quantidade",
        ]
        read_only_fields = [
            "id",
            "produto_nome",
            "unidade_medida",
        ]


class EntradaSerializer(serializers.ModelSerializer):
    itens = EntradaItemSerializer(many=True)
    secretaria_nome = serializers.CharField(
        source="secretaria.nome",
        read_only=True,
    )
    registrado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = Entrada
        fields = [
            "id",
            "secretaria",
            "secretaria_nome",
            "registrado_por",
            "registrado_por_nome",
            "data",
            "observacao",
            "itens",
        ]
        read_only_fields = [
            "id",
            "secretaria_nome",
            "registrado_por_nome",
            "data",
        ]

    def get_registrado_por_nome(self, obj):
        return (
            obj.registrado_por.get_full_name()
            or obj.registrado_por.username
        )

    def validate_itens(self, itens):
        if not itens:
            raise serializers.ValidationError(
                "Adicione pelo menos um produto na entrada."
            )

        produtos = [item["produto"].id for item in itens]

        if len(produtos) != len(set(produtos)):
            raise serializers.ValidationError(
                "O mesmo produto não pode aparecer duas vezes."
            )

        return itens

    def validate(self, attrs):
        secretaria = attrs.get("secretaria")
        usuario = attrs.get("registrado_por")
        itens = attrs.get("itens", [])

        if usuario.secretaria_id != secretaria.id:
            raise serializers.ValidationError(
                {
                    "registrado_por": (
                        "O usuário não pertence a essa secretaria."
                    )
                }
            )

        for item in itens:
            produto = item["produto"]

            if produto.secretaria_id != secretaria.id:
                raise serializers.ValidationError(
                    {
                        "itens": (
                            f"O produto {produto.nome} não pertence "
                            "a essa secretaria."
                        )
                    }
                )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        itens = validated_data.pop("itens")

        entrada = Entrada.objects.create(**validated_data)

        for item in itens:
            produto = Produto.objects.select_for_update().get(
                id=item["produto"].id
            )

            quantidade = item["quantidade"]

            EntradaItem.objects.create(
                entrada=entrada,
                produto=produto,
                quantidade=quantidade,
            )

            produto.quantidade_atual += quantidade
            produto.save(
                update_fields=[
                    "quantidade_atual",
                    "atualizado_em",
                ]
            )

        return entrada


class SaidaItemSerializer(serializers.ModelSerializer):
    produto_nome = serializers.CharField(
        source="produto.nome",
        read_only=True,
    )
    unidade_medida = serializers.CharField(
        source="produto.unidade_medida",
        read_only=True,
    )

    class Meta:
        model = SaidaItem
        fields = [
            "id",
            "produto",
            "produto_nome",
            "unidade_medida",
            "quantidade",
        ]
        read_only_fields = [
            "id",
            "produto_nome",
            "unidade_medida",
        ]


class SaidaSerializer(serializers.ModelSerializer):
    itens = SaidaItemSerializer(many=True)
    setor = serializers.SerializerMethodField()
    setor_nome = serializers.SerializerMethodField()
    secretaria_nome = serializers.CharField(
        source="secretaria.nome",
        read_only=True,
    )
    coordenador_nome = serializers.CharField(
        source="coordenador.nome",
        read_only=True,
    )
    monitor_nome = serializers.CharField(
        source="monitor.nome",
        read_only=True,
    )
    liberado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = Saida
        fields = [
            "id",
            "secretaria",
            "secretaria_nome",
            "setor",
            "setor_nome",
            "coordenador",
            "coordenador_nome",
            "monitor",
            "monitor_nome",
            "liberado_por",
            "liberado_por_nome",
            "data",
            "observacao",
            "itens",
        ]
        read_only_fields = [
            "id",
            "secretaria_nome",
            "setor",
            "setor_nome",
            "coordenador_nome",
            "monitor_nome",
            "liberado_por_nome",
            "data",
        ]

    def get_liberado_por_nome(self, obj):
        return (
            obj.liberado_por.get_full_name()
            or obj.liberado_por.username
        )

    def _destinatario_setor(self, obj):
        destinatario = obj.coordenador or obj.monitor
        return getattr(destinatario, "setor", None)

    def get_setor(self, obj):
        setor = self._destinatario_setor(obj)
        return setor.id if setor else None

    def get_setor_nome(self, obj):
        setor = self._destinatario_setor(obj)
        return setor.nome if setor else ""

    def validate_itens(self, itens):
        if not itens:
            raise serializers.ValidationError(
                "Adicione pelo menos um produto na saída."
            )

        produtos = [item["produto"].id for item in itens]

        if len(produtos) != len(set(produtos)):
            raise serializers.ValidationError(
                "O mesmo produto não pode aparecer duas vezes."
            )

        return itens

    def validate(self, attrs):
        secretaria = attrs.get("secretaria")
        coordenador = attrs.get("coordenador")
        monitor = attrs.get("monitor")
        usuario = attrs.get("liberado_por")
        itens = attrs.get("itens", [])

        if not coordenador and not monitor:
            raise serializers.ValidationError(
                {
                    "coordenador": (
                        "Informe um coordenador ou um monitor para receber."
                    )
                }
            )

        if coordenador and monitor:
            raise serializers.ValidationError(
                {
                    "monitor": (
                        "Informe apenas um destinatário: coordenador ou monitor."
                    )
                }
            )

        if coordenador and coordenador.secretaria_id != secretaria.id:
            raise serializers.ValidationError(
                {
                    "coordenador": (
                        "O coordenador não pertence a essa secretaria."
                    )
                }
            )

        if monitor and monitor.secretaria_id != secretaria.id:
            raise serializers.ValidationError(
                {
                    "monitor": (
                        "O monitor não pertence a essa secretaria."
                    )
                }
            )

        if usuario.secretaria_id != secretaria.id:
            raise serializers.ValidationError(
                {
                    "liberado_por": (
                        "O usuário não pertence a essa secretaria."
                    )
                }
            )

        for item in itens:
            produto = item["produto"]

            if produto.secretaria_id != secretaria.id:
                raise serializers.ValidationError(
                    {
                        "itens": (
                            f"O produto {produto.nome} não pertence "
                            "a essa secretaria."
                        )
                    }
                )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        itens = validated_data.pop("itens")

        produtos_bloqueados = {}

        for item in itens:
            produto = Produto.objects.select_for_update().get(
                id=item["produto"].id
            )
            produtos_bloqueados[produto.id] = produto

            quantidade = item["quantidade"]

            if quantidade > produto.quantidade_atual:
                raise serializers.ValidationError(
                    {
                        "itens": (
                            f"Estoque insuficiente para {produto.nome}. "
                            f"Disponível: {produto.quantidade_atual}."
                        )
                    }
                )

        saida = Saida.objects.create(**validated_data)

        for item in itens:
            produto = produtos_bloqueados[item["produto"].id]
            quantidade = item["quantidade"]

            SaidaItem.objects.create(
                saida=saida,
                produto=produto,
                quantidade=quantidade,
            )

            produto.quantidade_atual -= quantidade
            produto.save(
                update_fields=[
                    "quantidade_atual",
                    "atualizado_em",
                ]
            )

        return saida
