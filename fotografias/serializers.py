from rest_framework import serializers


class UploadSerializer(serializers.Serializer):
    arquivo = serializers.FileField()
    sha256 = serializers.RegexField(r'^[0-9a-f]{64}$')


class GalleryMutationSerializer(serializers.Serializer):
    operacao = serializers.UUIDField()
    versao = serializers.IntegerField(min_value=0)
    fotografias = serializers.ListField(child=serializers.UUIDField(), max_length=100)
    principal = serializers.UUIDField(allow_null=True)
    descartar = serializers.ListField(child=serializers.UUIDField(), max_length=100, default=list)

    def validate(self, attrs):
        ids = attrs['fotografias']
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError('Fotografias repetidas.')
        if attrs['principal'] is not None and attrs['principal'] not in ids:
            raise serializers.ValidationError('Principal deve pertencer à galeria ativa.')
        discard = attrs['descartar']
        if len(discard) != len(set(discard)) or set(discard) & set(ids):
            raise serializers.ValidationError('Descarte contém duplicação ou fotografia ativa na solicitação.')
        return attrs
