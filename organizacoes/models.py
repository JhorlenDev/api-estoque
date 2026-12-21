from django.db import models
from django.utils import timezone
from django.db.models import Q

from estoque.normalization import normalize_product_name

# organizacoes/models.py


class ModeloBase(models.Model):
    criado_em = models.DateTimeField(default=timezone.now, editable=False)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Secretaria(ModeloBase):
    nome = models.CharField(max_length=150)
    sigla = models.CharField(max_length=20, blank=True)
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Setor(ModeloBase):
    codigo = models.CharField(max_length=20, blank=True)
    nome = models.CharField(max_length=200)
    nome_normalizado = models.CharField(
        max_length=200,
        editable=False,
        db_index=True,
    )
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name_plural = "setores"
        constraints = [
            models.UniqueConstraint(
                fields=["nome_normalizado"],
                condition=Q(ativo=True),
                name="uniq_setor_nome_normalizado_ativo",
            )
        ]

    def save(self, *args, **kwargs):
        self.nome = self.nome.strip()
        self.nome_normalizado = normalize_product_name(self.nome)[:200]
        super().save(*args, **kwargs)

    def __str__(self):
        if self.codigo:
            return f"{self.codigo} - {self.nome}"

        return self.nome


class Coordenador(ModeloBase):
    secretaria = models.ForeignKey(
        Secretaria,
        on_delete=models.PROTECT,
        related_name="coordenadores",
    )
    nome = models.CharField(max_length=150)
    nome_normalizado = models.CharField(
        max_length=150,
        editable=False,
        db_index=True,
    )
    setor = models.ForeignKey(
        Setor,
        on_delete=models.PROTECT,
        related_name="coordenadores",
        null=True,
        blank=True,
    )
    telefone = models.CharField(max_length=20, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["secretaria", "nome_normalizado"],
                condition=Q(ativo=True),
                name="uniq_coordenador_secretaria_nome_ativo",
            )
        ]

    def save(self, *args, **kwargs):
        self.nome = self.nome.strip()
        self.nome_normalizado = normalize_product_name(self.nome)[:150]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nome


class Monitor(ModeloBase):
    secretaria = models.ForeignKey(
        Secretaria,
        on_delete=models.PROTECT,
        related_name="monitores",
    )
    nome = models.CharField(max_length=150)
    nome_normalizado = models.CharField(
        max_length=150,
        editable=False,
        db_index=True,
    )
    setor = models.ForeignKey(
        Setor,
        on_delete=models.PROTECT,
        related_name="monitores",
        null=True,
        blank=True,
    )
    telefone = models.CharField(max_length=20, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["secretaria", "nome_normalizado"],
                condition=Q(ativo=True),
                name="uniq_monitor_secretaria_nome_ativo",
            )
        ]

    def save(self, *args, **kwargs):
        self.nome = self.nome.strip()
        self.nome_normalizado = normalize_product_name(self.nome)[:150]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nome
