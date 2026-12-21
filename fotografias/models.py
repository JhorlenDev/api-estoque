import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class IdentidadeFotografias(models.Model):
    """Explicit, administrator-provisioned OIDC identity; never match display names."""

    issuer = models.URLField(max_length=255)
    subject = models.CharField(max_length=255)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    # Approved independently from the writable legacy user endpoint.
    secretaria = models.ForeignKey('organizacoes.Secretaria', null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['issuer', 'subject'], name='foto_identidade_unica')]


class Galeria(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    versao = models.PositiveIntegerField(default=0)
    limite = models.PositiveSmallIntegerField(default=5)
    # Server-written provenance survives deletion of a legacy owner; never used
    # as authorization input. Future module adapters may use their own shape.
    referencia = models.JSONField(default=dict, editable=False)
    principal = models.ForeignKey('Fotografia', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    criado_em = models.DateTimeField(auto_now_add=True)


class VinculoEstoque(models.Model):
    """Stock adapter. Future nursery adapters reference Galeria independently."""

    galeria = models.OneToOneField(Galeria, on_delete=models.PROTECT, related_name='estoque')
    # Only the binding cascades. The independent gallery and files survive.
    # This avoids introducing ProtectedError into the unchanged legacy views.
    produto = models.OneToOneField('estoque.Produto', null=True, blank=True, on_delete=models.CASCADE)
    entrada = models.OneToOneField('estoque.Entrada', null=True, blank=True, on_delete=models.CASCADE)
    saida = models.OneToOneField('estoque.Saida', null=True, blank=True, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=(Q(produto__isnull=False, entrada__isnull=True, saida__isnull=True)
                       | Q(produto__isnull=True, entrada__isnull=False, saida__isnull=True)
                       | Q(produto__isnull=True, entrada__isnull=True, saida__isnull=False)),
            name='foto_vinculo_exatamente_um',
        )]


class Fotografia(models.Model):
    id = models.UUIDField(primary_key=True, editable=False)
    galeria = models.ForeignKey(Galeria, on_delete=models.PROTECT, related_name='fotografias')
    arquivo = models.CharField(max_length=255)
    miniatura = models.CharField(max_length=255)
    sha256 = models.CharField(max_length=64)
    mime = models.CharField(max_length=32)
    tamanho = models.PositiveIntegerField()
    largura = models.PositiveIntegerField()
    altura = models.PositiveIntegerField()
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    ativa = models.BooleanField(default=False)
    ordem = models.PositiveSmallIntegerField(default=0)
    removida_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['galeria', 'ativa'], name='foto_galeria_ativa_idx')]


class OperacaoGaleria(models.Model):
    id = models.UUIDField(primary_key=True, editable=False)
    galeria = models.ForeignKey(Galeria, on_delete=models.PROTECT)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    payload_sha256 = models.CharField(max_length=64)
    resultado = models.JSONField()
    criado_em = models.DateTimeField(auto_now_add=True)
