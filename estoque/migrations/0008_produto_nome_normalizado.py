from django.db import migrations, models


def populate_normalized_names(apps, schema_editor):
    Produto = apps.get_model("estoque", "Produto")
    from estoque.normalization import normalize_product_name

    seen = {}
    for produto in Produto.objects.order_by("id").iterator():
        normalized = normalize_product_name(produto.nome)
        key = (produto.secretaria_id, normalized)
        previous_id = seen.get(key)
        if previous_id is not None:
            raise RuntimeError(
                "Não foi possível criar a restrição de nomes de produtos: "
                f"os produtos #{previous_id} e #{produto.id} têm o mesmo "
                "nome normalizado na mesma secretaria. Resolva a duplicidade "
                "antes de executar a migração novamente."
            )
        seen[key] = produto.id
        Produto.objects.filter(pk=produto.pk).update(nome_normalizado=normalized)


class Migration(migrations.Migration):
    dependencies = [("estoque", "0007_produto_categoria_produto_icone")]

    operations = [
        migrations.AddField(
            model_name="produto",
            name="nome_normalizado",
            field=models.CharField(
                db_index=True,
                editable=False,
                max_length=150,
                default="",
            ),
            preserve_default=False,
        ),
        migrations.RunPython(
            populate_normalized_names,
            migrations.RunPython.noop,
        ),
        migrations.AddConstraint(
            model_name="produto",
            constraint=models.UniqueConstraint(
                fields=("secretaria", "nome_normalizado"),
                name="uniq_produto_secretaria_nome_normalizado",
            ),
        ),
    ]
