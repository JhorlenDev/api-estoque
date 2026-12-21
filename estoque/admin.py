from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import transaction
from django.forms import ModelForm
from django.forms.models import BaseInlineFormSet

from .models import Categoria, Entrada, EntradaItem, Produto, Saida, SaidaItem


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ["nome", "secretaria", "icone", "ativo"]
    list_filter = ["secretaria", "ativo"]
    search_fields = ["nome", "secretaria__nome"]
    readonly_fields = ["nome_normalizado", "criado_em", "atualizado_em"]


class EntradaAdminForm(ModelForm):
    class Meta:
        model = Entrada
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        secretaria = cleaned_data.get("secretaria")
        registrado_por = cleaned_data.get("registrado_por")

        if (
            secretaria
            and registrado_por
            and registrado_por.secretaria_id != secretaria.id
        ):
            self.add_error(
                "registrado_por",
                "O usuário não pertence à secretaria informada.",
            )

        return cleaned_data


class SaidaAdminForm(ModelForm):
    class Meta:
        model = Saida
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        secretaria = cleaned_data.get("secretaria")
        coordenador = cleaned_data.get("coordenador")
        monitor = cleaned_data.get("monitor")
        liberado_por = cleaned_data.get("liberado_por")

        if not coordenador and not monitor:
            self.add_error(
                "coordenador",
                "Informe um coordenador ou um monitor para receber.",
            )

        if coordenador and monitor:
            self.add_error(
                "monitor",
                "Informe apenas um destinatário: coordenador ou monitor.",
            )

        if (
            secretaria
            and coordenador
            and coordenador.secretaria_id != secretaria.id
        ):
            self.add_error(
                "coordenador",
                "O coordenador não pertence à secretaria informada.",
            )

        if (
            secretaria
            and monitor
            and monitor.secretaria_id != secretaria.id
        ):
            self.add_error(
                "monitor",
                "O monitor não pertence à secretaria informada.",
            )

        if (
            secretaria
            and liberado_por
            and liberado_por.secretaria_id != secretaria.id
        ):
            self.add_error(
                "liberado_por",
                "O usuário não pertence à secretaria informada.",
            )

        return cleaned_data


class MovimentacaoItemFormSet(BaseInlineFormSet):
    tipo_movimentacao = None

    def clean(self):
        super().clean()

        if any(self.errors):
            return

        produtos = []

        for form in self.forms:
            cleaned_data = getattr(form, "cleaned_data", None)

            if not cleaned_data or cleaned_data.get("DELETE"):
                continue

            produto = cleaned_data.get("produto")
            quantidade = cleaned_data.get("quantidade")

            if produto is None and quantidade is None:
                continue

            if produto is None or quantidade is None:
                continue

            if quantidade <= 0:
                raise ValidationError(
                    "A quantidade deve ser maior que zero."
                )

            if produto.id in produtos:
                raise ValidationError(
                    "O mesmo produto não pode aparecer duas vezes."
                )

            produtos.append(produto.id)

            if produto.secretaria_id != self.instance.secretaria_id:
                raise ValidationError(
                    f"O produto {produto.nome} não pertence à secretaria informada."
                )

            if (
                self.tipo_movimentacao == "saida"
                and quantidade > produto.quantidade_atual
            ):
                raise ValidationError(
                    f"Estoque insuficiente para {produto.nome}. "
                    f"Disponível: {produto.quantidade_atual}."
                )

        if not produtos:
            raise ValidationError("Adicione pelo menos um produto.")


class EntradaItemFormSet(MovimentacaoItemFormSet):
    tipo_movimentacao = "entrada"


class SaidaItemFormSet(MovimentacaoItemFormSet):
    tipo_movimentacao = "saida"


class EntradaItemInline(admin.TabularInline):
    model = EntradaItem
    formset = EntradaItemFormSet
    extra = 1
    can_delete = False

    def get_extra(self, request, obj=None, **kwargs):
        return 0 if obj else 1

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ["produto", "quantidade"]

        return []

    def has_add_permission(self, request, obj):
        return obj is None


class SaidaItemInline(admin.TabularInline):
    model = SaidaItem
    formset = SaidaItemFormSet
    extra = 1
    can_delete = False

    def get_extra(self, request, obj=None, **kwargs):
        return 0 if obj else 1

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ["produto", "quantidade"]

        return []

    def has_add_permission(self, request, obj):
        return obj is None


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = [
        "nome",
        "secretaria",
        "cadastrado_por",
        "unidade_medida",
        "quantidade_atual",
        "estoque_minimo",
        "estoque_baixo",
        "ativo",
    ]
    list_filter = ["ativo", "secretaria"]
    search_fields = ["nome", "descricao", "secretaria__nome", "cadastrado_por__username"]
    readonly_fields = ["quantidade_atual", "criado_em", "atualizado_em"]


@admin.register(Entrada)
class EntradaAdmin(admin.ModelAdmin):
    form = EntradaAdminForm
    list_display = ["id", "secretaria", "registrado_por", "data"]
    list_filter = ["secretaria", "data"]
    search_fields = ["observacao", "registrado_por__username"]
    readonly_fields = ["data", "criado_em", "atualizado_em"]
    inlines = [EntradaItemInline]

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return [
                "secretaria",
                "registrado_por",
                "observacao",
                "data",
                "criado_em",
                "atualizado_em",
            ]

        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        return False

    def save_formset(self, request, form, formset, change):
        if change or formset.model is not EntradaItem:
            return super().save_formset(request, form, formset, change)

        itens = formset.save(commit=False)

        with transaction.atomic():
            for item in itens:
                produto = Produto.objects.select_for_update().get(
                    id=item.produto_id
                )

                item.entrada = form.instance
                item.produto = produto
                item.save()

                produto.quantidade_atual += item.quantidade
                produto.save(
                    update_fields=[
                        "quantidade_atual",
                        "atualizado_em",
                    ]
                )


@admin.register(Saida)
class SaidaAdmin(admin.ModelAdmin):
    form = SaidaAdminForm
    list_display = [
        "id",
        "secretaria",
        "coordenador",
        "monitor",
        "liberado_por",
        "data",
    ]
    list_filter = ["secretaria", "coordenador", "monitor", "data"]
    search_fields = [
        "observacao",
        "coordenador__nome",
        "monitor__nome",
        "liberado_por__username",
    ]
    readonly_fields = ["data", "criado_em", "atualizado_em"]
    inlines = [SaidaItemInline]

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return [
                "secretaria",
                "coordenador",
                "monitor",
                "liberado_por",
                "observacao",
                "data",
                "criado_em",
                "atualizado_em",
            ]

        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        return False

    def save_formset(self, request, form, formset, change):
        if change or formset.model is not SaidaItem:
            return super().save_formset(request, form, formset, change)

        itens = formset.save(commit=False)

        with transaction.atomic():
            produtos_bloqueados = {}

            for item in itens:
                produto = Produto.objects.select_for_update().get(
                    id=item.produto_id
                )
                produtos_bloqueados[produto.id] = produto

                if item.quantidade > produto.quantidade_atual:
                    raise ValidationError(
                        f"Estoque insuficiente para {produto.nome}. "
                        f"Disponível: {produto.quantidade_atual}."
                    )

            for item in itens:
                produto = produtos_bloqueados[item.produto_id]

                item.saida = form.instance
                item.produto = produto
                item.save()

                produto.quantidade_atual -= item.quantidade
                produto.save(
                    update_fields=[
                        "quantidade_atual",
                        "atualizado_em",
                    ]
                )
