from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator
from decimal import Decimal

from .normalization import normalize_product_name

# estoque/models.py


class ModeloBase(models.Model):
    criado_em = models.DateTimeField(default=timezone.now, editable=False)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Categoria(ModeloBase):
    secretaria = models.ForeignKey(
        "organizacoes.Secretaria",
        on_delete=models.PROTECT,
        related_name="categorias",
    )
    nome = models.CharField(max_length=60)
    nome_normalizado = models.CharField(
        max_length=60,
        editable=False,
        db_index=True,
    )
    icone = models.CharField(max_length=40, blank=True, default="category")
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["secretaria", "nome_normalizado"],
                name="uniq_categoria_secretaria_nome_normalizado",
            )
        ]

    def save(self, *args, **kwargs):
        self.nome = self.nome.strip()
        self.nome_normalizado = normalize_product_name(self.nome)[:60]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nome


class Produto(ModeloBase):
    secretaria = models.ForeignKey(
        "organizacoes.Secretaria",
        on_delete=models.PROTECT,
        related_name="produtos",
    )
    cadastrado_por = models.ForeignKey(
        "usuarios.Usuario",
        on_delete=models.PROTECT,
        related_name="produtos_cadastrados",
        null=True,
        blank=True,
    )
    nome = models.CharField(max_length=150)
    nome_normalizado = models.CharField(
        max_length=150,
        editable=False,
        db_index=True,
    )
    categoria = models.CharField(max_length=60, blank=True, default="")
    icone = models.CharField(max_length=40, blank=True, default="inventory_2")
    descricao = models.TextField(blank=True)
    unidade_medida = models.CharField(max_length=10)
    quantidade_atual = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    estoque_minimo = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["secretaria", "nome_normalizado"],
                name="uniq_produto_secretaria_nome_normalizado",
            )
        ]

    def save(self, *args, **kwargs):
        self.nome_normalizado = normalize_product_name(self.nome)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nome

    @property
    def estoque_baixo(self):
        return self.quantidade_atual <= self.estoque_minimo


class Entrada(ModeloBase):
    secretaria = models.ForeignKey(
        "organizacoes.Secretaria",
        on_delete=models.PROTECT,
        related_name="entradas",
    )
    registrado_por = models.ForeignKey(
        "usuarios.Usuario",
        on_delete=models.PROTECT,
        related_name="entradas_registradas",
    )
    data = models.DateTimeField(auto_now_add=True)
    observacao = models.TextField(blank=True)

    class Meta:
        ordering = ["-data"]

    def __str__(self):
        return f"Entrada #{self.id}"


class EntradaItem(models.Model):
    entrada = models.ForeignKey(
        Entrada,
        on_delete=models.CASCADE,
        related_name="itens",
    )
    produto = models.ForeignKey(
        Produto,
        on_delete=models.PROTECT,
    )
    quantidade = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    def __str__(self):
        return f"{self.produto} - {self.quantidade}"


class Saida(ModeloBase):
    secretaria = models.ForeignKey(
        "organizacoes.Secretaria",
        on_delete=models.PROTECT,
        related_name="saidas",
    )
    coordenador = models.ForeignKey(
        "organizacoes.Coordenador",
        on_delete=models.PROTECT,
        related_name="materiais_recebidos",
        null=True,
        blank=True,
    )
    monitor = models.ForeignKey(
        "organizacoes.Monitor",
        on_delete=models.PROTECT,
        related_name="materiais_recebidos",
        null=True,
        blank=True,
    )
    liberado_por = models.ForeignKey(
        "usuarios.Usuario",
        on_delete=models.PROTECT,
        related_name="saidas_liberadas",
    )
    data = models.DateTimeField(auto_now_add=True)
    observacao = models.TextField(blank=True)

    class Meta:
        ordering = ["-data"]

    def __str__(self):
        return f"Saida #{self.id}"


class SaidaItem(models.Model):
    saida = models.ForeignKey(
        Saida,
        on_delete=models.CASCADE,
        related_name="itens",
    )
    produto = models.ForeignKey(
        Produto,
        on_delete=models.PROTECT,
    )
    quantidade = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    def __str__(self):
        return f"{self.produto} - {self.quantidade}"
