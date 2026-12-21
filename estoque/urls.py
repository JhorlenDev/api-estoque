from rest_framework.routers import DefaultRouter

from .views import CategoriaViewSet, EntradaViewSet, ProdutoViewSet, SaidaViewSet


router = DefaultRouter()

router.register(
    "produtos",
    ProdutoViewSet,
    basename="produto",
)
router.register(
    "categorias",
    CategoriaViewSet,
    basename="categoria",
)

router.register(
    "entradas",
    EntradaViewSet,
    basename="entrada",
)

router.register(
    "saidas",
    SaidaViewSet,
    basename="saida",
)

urlpatterns = router.urls
