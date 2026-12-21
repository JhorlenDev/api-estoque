from django.db import migrations, models
from django.db.models import Q


def normalize(value):
    from estoque.normalization import normalize_product_name

    return normalize_product_name(value)


def backfill_and_dedupe(apps, schema_editor):
    Setor = apps.get_model("organizacoes", "Setor")
    Coordenador = apps.get_model("organizacoes", "Coordenador")
    Monitor = apps.get_model("organizacoes", "Monitor")

    for model, max_length, scoped in [
        (Setor, 200, False),
        (Coordenador, 150, True),
        (Monitor, 150, True),
    ]:
        seen = set()
        for item in model.objects.order_by("-ativo", "id").iterator():
            normalized = normalize(item.nome)[:max_length]
            key = (item.secretaria_id, normalized) if scoped else normalized
            duplicate = key in seen
            if duplicate and item.ativo:
                item.ativo = False
            seen.add(key)
            item.nome_normalizado = normalized
            item.save(update_fields=["nome_normalizado", "ativo"])


class Migration(migrations.Migration):
    dependencies = [("organizacoes", "0005_setor_alter_coordenador_setor_alter_monitor_setor")]

    operations = [
        migrations.AddField(
            model_name="setor",
            name="nome_normalizado",
            field=models.CharField(
                db_index=True,
                editable=False,
                max_length=200,
                default="",
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="coordenador",
            name="nome_normalizado",
            field=models.CharField(
                db_index=True,
                editable=False,
                max_length=150,
                default="",
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="monitor",
            name="nome_normalizado",
            field=models.CharField(
                db_index=True,
                editable=False,
                max_length=150,
                default="",
            ),
            preserve_default=False,
        ),
        migrations.RunPython(backfill_and_dedupe, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="setor",
            constraint=models.UniqueConstraint(
                condition=Q(ativo=True),
                fields=("nome_normalizado",),
                name="uniq_setor_nome_normalizado_ativo",
            ),
        ),
        migrations.AddConstraint(
            model_name="coordenador",
            constraint=models.UniqueConstraint(
                condition=Q(ativo=True),
                fields=("secretaria", "nome_normalizado"),
                name="uniq_coordenador_secretaria_nome_ativo",
            ),
        ),
        migrations.AddConstraint(
            model_name="monitor",
            constraint=models.UniqueConstraint(
                condition=Q(ativo=True),
                fields=("secretaria", "nome_normalizado"),
                name="uniq_monitor_secretaria_nome_ativo",
            ),
        ),
    ]
