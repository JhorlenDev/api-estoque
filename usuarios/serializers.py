from rest_framework import serializers

from .models import Usuario


class UsuarioSerializer(serializers.ModelSerializer):
    secretaria_nome = serializers.CharField(
        source="secretaria.nome",
        read_only=True,
    )

    password = serializers.CharField(
        write_only=True,
        required=False,
        min_length=6,
    )

    class Meta:
        model = Usuario
        fields = [
            "id",
            "username",
            "password",
            "first_name",
            "last_name",
            "email",
            "secretaria",
            "secretaria_nome",
            "perfil",
            "is_active",
            "date_joined",
        ]

        read_only_fields = [
            "id",
            "secretaria_nome",
            "date_joined",
        ]

    def create(self, validated_data):
        password = validated_data.pop("password", None)

        usuario = Usuario(**validated_data)

        if password:
            usuario.set_password(password)
        else:
            usuario.set_unusable_password()

        usuario.save()

        return usuario

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)

        for atributo, valor in validated_data.items():
            setattr(instance, atributo, valor)

        if password:
            instance.set_password(password)

        instance.save()

        return instance