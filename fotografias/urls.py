from django.urls import path
from .views import FileView, GalleryView, UploadView

app_name = 'fotografias'
urlpatterns = [
    path('estoque/<str:tipo>/<int:pk>/', GalleryView.as_view(), name='galeria'),
    path('estoque/<str:tipo>/<int:pk>/<uuid:photo_id>/', UploadView.as_view(), name='upload'),
    path('estoque/<str:tipo>/<int:pk>/<uuid:photo_id>/arquivo/', FileView.as_view(), name='arquivo'),
    path('estoque/<str:tipo>/<int:pk>/<uuid:photo_id>/miniatura/', FileView.as_view(), {'thumbnail': True}, name='miniatura'),
]
