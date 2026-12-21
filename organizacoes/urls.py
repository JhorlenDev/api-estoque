from rest_framework.routers import DefaultRouter

from .views import (
    CoordenadorViewSet,
    MonitorViewSet,
    SecretariaViewSet,
    SetorViewSet,
)


router = DefaultRouter()

router.register(
    "secretarias",
    SecretariaViewSet,
    basename="secretaria",
)

router.register(
    "setores",
    SetorViewSet,
    basename="setor",
)

router.register(
    "coordenadores",
    CoordenadorViewSet,
    basename="coordenador",
)

router.register(
    "monitores",
    MonitorViewSet,
    basename="monitor",
)

urlpatterns = router.urls
