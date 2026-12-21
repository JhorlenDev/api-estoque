from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    class Perfil(models.TextChoices):
        ADMINISTRADOR = "ADMINISTRADOR", "Administrador"
        RESPONSAVEL = "RESPONSAVEL", "Responsável"
        ESTOQUISTA = "ESTOQUISTA", "Estoquista"

    secretaria = models.ForeignKey(
        "organizacoes.Secretaria",
        on_delete=models.PROTECT,
        related_name="usuarios",
        null=True,
        blank=True,
    )
    perfil = models.CharField(
        max_length=20,
        choices=Perfil.choices,
        default=Perfil.ESTOQUISTA,
    )

    class Meta:
        ordering = ["username"]

    def __str__(self):
        return self.get_full_name() or self.username
