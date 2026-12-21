from django.db import migrations, models
from django.db.models import deletion
from django.utils import timezone


def populate_categories(apps, schema_editor):
    Categoria = apps.get_model("estoque", "Categoria")
    Produto = apps.get_model("estoque", "Produto")
    from estoque.normalization import normalize_product_name

    for produto in Produto.objects.order_by("id").iterator():
        nome = (produto.categoria or "").strip()
        if not nome:
            continue
        normalized = normalize_product_name(nome)[:60]
        categoria = (
            Categoria.objects.filter(
                secretaria_id=produto.secretaria_id,
                nome_normalizado=normalized,
            )
            .order_by("id")
            .first()
        )
        if categoria is None:
            categoria = Categoria.objects.create(
                secretaria_id=produto.secretaria_id,
                nome=nome[:60],
                nome_normalizado=normalized,
                icone=produto.icone or "category",
                ativo=True,
            )
        if produto.categoria != categoria.nome:
            Produto.objects.filter(pk=produto.pk).update(
                categoria=categoria.nome
            )


class Migration(migrations.Migration):
    dependencies = [("estoque", "0008_produto_nome_normalizado")]

    operations = [
        migrations.CreateModel(
            name="Categoria",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "criado_em",
                    models.DateTimeField(
                        default=timezone.now,
                        editable=False,
                    ),
                ),
                ("atualizado_em", models.DateTimeField(auto_now=True)),
                ("nome", models.CharField(max_length=60)),
                (
                    "nome_normalizado",
                    models.CharField(db_index=True, editable=False, max_length=60),
                ),
                (
                    "icone",
                    models.CharField(
                        blank=True,
                        default="category",
                        max_length=40,
                    ),
                ),
                ("ativo", models.BooleanField(default=True)),
                (
                    "secretaria",
                    models.ForeignKey(
                        on_delete=deletion.PROTECT,
                        related_name="categorias",
                        to="organizacoes.secretaria",
                    ),
                ),
            ],
            options={
                "ordering": ["nome"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("secretaria", "nome_normalizado"),
                        name="uniq_categoria_secretaria_nome_normalizado",
                    )
                ],
            },
        ),
        migrations.RunPython(populate_categories, migrations.RunPython.noop),
    ]
