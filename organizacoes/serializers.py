from django.db import IntegrityError
from rest_framework import serializers

from estoque.normalization import normalize_product_name
from .models import Coordenador, Monitor, Secretaria, Setor


class SecretariaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Secretaria
        fields = [
            "id",
            "nome",
            "sigla",
            "ativa",
            "criado_em",
            "atualizado_em",
        ]
        read_only_fields = [
            "id",
            "criado_em",
            "atualizado_em",
        ]


class SetorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Setor
        fields = [
            "id",
            "codigo",
            "nome",
            "nome_normalizado",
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
        if not nome:
            raise serializers.ValidationError({"nome": "Informe o nome do setor."})
        normalized = normalize_product_name(nome)
        duplicate = Setor.objects.filter(nome_normalizado=normalized)
        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError(
                {"nome": "Já existe um setor cadastrado com esse nome."}
            )
        attrs["nome"] = nome
        return attrs

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except IntegrityError as error:
            if "nome_normalizado" in str(error):
                raise serializers.ValidationError(
                    {"nome": "Já existe um setor cadastrado com esse nome."}
                ) from error
            raise

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except IntegrityError as error:
            if "nome_normalizado" in str(error):
                raise serializers.ValidationError(
                    {"nome": "Já existe um setor cadastrado com esse nome."}
                ) from error
            raise


class CoordenadorSerializer(serializers.ModelSerializer):
    secretaria_nome = serializers.CharField(
        source="secretaria.nome",
        read_only=True,
    )
    setor_nome = serializers.CharField(
        source="setor.nome",
        read_only=True,
    )

    class Meta:
        model = Coordenador
        fields = [
            "id",
            "secretaria",
            "secretaria_nome",
            "nome",
            "nome_normalizado",
            "setor",
            "setor_nome",
            "telefone",
            "ativo",
            "criado_em",
            "atualizado_em",
        ]
        read_only_fields = [
            "id",
            "secretaria_nome",
            "setor_nome",
            "nome_normalizado",
            "criado_em",
            "atualizado_em",
        ]

    def validate(self, attrs):
        nome = (attrs.get("nome") or getattr(self.instance, "nome", "")).strip()
        secretaria = attrs.get("secretaria") or getattr(
            self.instance, "secretaria", None
        )
        if not nome:
            raise serializers.ValidationError(
                {"nome": "Informe o nome do coordenador."}
            )
        if secretaria is None:
            raise serializers.ValidationError(
                {"secretaria": "Informe a secretaria do coordenador."}
            )
        duplicate = Coordenador.objects.filter(
            secretaria=secretaria,
            nome_normalizado=normalize_product_name(nome),
        )
        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError(
                {"nome": "Já existe um coordenador cadastrado com esse nome."}
            )
        attrs["nome"] = nome
        return attrs

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except IntegrityError as error:
            if "nome_normalizado" in str(error):
                raise serializers.ValidationError(
                    {"nome": "Já existe um coordenador cadastrado com esse nome."}
                ) from error
            raise

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except IntegrityError as error:
            if "nome_normalizado" in str(error):
                raise serializers.ValidationError(
                    {"nome": "Já existe um coordenador cadastrado com esse nome."}
                ) from error
            raise


class MonitorSerializer(serializers.ModelSerializer):
    secretaria_nome = serializers.CharField(
        source="secretaria.nome",
        read_only=True,
    )
    setor_nome = serializers.CharField(
        source="setor.nome",
        read_only=True,
    )

    class Meta:
        model = Monitor
        fields = [
            "id",
            "secretaria",
            "secretaria_nome",
            "nome",
            "nome_normalizado",
            "setor",
            "setor_nome",
            "telefone",
            "ativo",
            "criado_em",
            "atualizado_em",
        ]
        read_only_fields = [
            "id",
            "secretaria_nome",
            "setor_nome",
            "nome_normalizado",
            "criado_em",
            "atualizado_em",
        ]

    def validate(self, attrs):
        nome = (attrs.get("nome") or getattr(self.instance, "nome", "")).strip()
        secretaria = attrs.get("secretaria") or getattr(
            self.instance, "secretaria", None
        )
        if not nome:
            raise serializers.ValidationError({"nome": "Informe o nome do monitor."})
        if secretaria is None:
            raise serializers.ValidationError(
                {"secretaria": "Informe a secretaria do monitor."}
            )
        duplicate = Monitor.objects.filter(
            secretaria=secretaria,
            nome_normalizado=normalize_product_name(nome),
        )
        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError(
                {"nome": "Já existe um monitor cadastrado com esse nome."}
            )
        attrs["nome"] = nome
        return attrs

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except IntegrityError as error:
            if "nome_normalizado" in str(error):
                raise serializers.ValidationError(
                    {"nome": "Já existe um monitor cadastrado com esse nome."}
                ) from error
            raise

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except IntegrityError as error:
            if "nome_normalizado" in str(error):
                raise serializers.ValidationError(
                    {"nome": "Já existe um monitor cadastrado com esse nome."}
                ) from error
            raise
