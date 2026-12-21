from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from estoque.relatorios import (
    EntradasRelatorioView,
    EntregasDestinatarioRelatorioView,
    EstoqueAtualRelatorioView,
    EstoqueBaixoRelatorioView,
    ExtratoProdutoRelatorioView,
    ResumoRelatorioView,
    SaidasRelatorioView,
)
from estoque.views import (
    CategoriaViewSet,
    EntradaViewSet,
    ProdutoViewSet,
    SaidaViewSet,
)
from organizacoes.views import (
    CoordenadorViewSet,
    MonitorViewSet,
    SecretariaViewSet,
    SetorViewSet,
)
from usuarios.views import UsuarioViewSet


router = DefaultRouter()
router.register("secretarias", SecretariaViewSet, basename="secretaria")
router.register("setores", SetorViewSet, basename="setor")
router.register("coordenadores", CoordenadorViewSet, basename="coordenador")
router.register("monitores", MonitorViewSet, basename="monitor")
router.register("usuarios", UsuarioViewSet, basename="usuario")
router.register("categorias", CategoriaViewSet, basename="categoria")
router.register("produtos", ProdutoViewSet, basename="produto")
router.register("entradas", EntradaViewSet, basename="entrada")
router.register("saidas", SaidaViewSet, basename="saida")


urlpatterns = [
    path("api/fotografias/", include("fotografias.urls")),
    path("admin/", admin.site.urls),
    path("api/relatorios/resumo/", ResumoRelatorioView.as_view()),
    path("api/relatorios/estoque-atual/", EstoqueAtualRelatorioView.as_view()),
    path("api/relatorios/estoque-baixo/", EstoqueBaixoRelatorioView.as_view()),
    path("api/relatorios/entradas/", EntradasRelatorioView.as_view()),
    path("api/relatorios/saidas/", SaidasRelatorioView.as_view()),
    path("api/relatorios/extrato-produto/", ExtratoProdutoRelatorioView.as_view()),
    path(
        "api/relatorios/entregas-destinatario/",
        EntregasDestinatarioRelatorioView.as_view(),
    ),
    path("api/", include(router.urls)),
]
