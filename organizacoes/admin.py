from django.contrib import admin

from .models import Coordenador, Monitor, Secretaria, Setor


@admin.register(Secretaria)
class SecretariaAdmin(admin.ModelAdmin):
    list_display = ["nome", "sigla", "ativa", "criado_em"]
    list_filter = ["ativa"]
    search_fields = ["nome", "sigla"]
    readonly_fields = ["criado_em", "atualizado_em"]


@admin.register(Setor)
class SetorAdmin(admin.ModelAdmin):
    list_display = ["nome", "codigo", "ativo"]
    list_filter = ["ativo"]
    search_fields = ["nome", "codigo"]
    readonly_fields = ["criado_em", "atualizado_em"]


@admin.register(Coordenador)
class CoordenadorAdmin(admin.ModelAdmin):
    list_display = ["nome", "secretaria", "setor", "telefone", "ativo"]
    list_filter = ["ativo", "secretaria", "setor"]
    search_fields = ["nome", "setor__nome", "telefone", "secretaria__nome"]
    readonly_fields = ["criado_em", "atualizado_em"]


@admin.register(Monitor)
class MonitorAdmin(admin.ModelAdmin):
    list_display = ["nome", "secretaria", "setor", "telefone", "ativo"]
    list_filter = ["ativo", "secretaria", "setor"]
    search_fields = ["nome", "setor__nome", "telefone", "secretaria__nome"]
    readonly_fields = ["criado_em", "atualizado_em"]
