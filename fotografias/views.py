from django.db import IntegrityError, OperationalError
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, NotFound
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import KeycloakPhotographyAuthentication
from .models import Fotografia
from .permissions import StockPhotographyPermission
from .services import snapshot
from .stock import authorized_owner, find_gallery, mutate_for_stock, upload_for_stock
from .serializers import GalleryMutationSerializer, UploadSerializer
from .storage import StorageUnavailable, prepare_image, private_path


class RetryLater(APIException):
    status_code = 503
    default_detail = 'Operação concorrente; repita com o mesmo UUID.'


class PhotographyView(APIView):
    authentication_classes = [KeycloakPhotographyAuthentication]
    permission_classes = [IsAuthenticated, StockPhotographyPermission]

    def owner(self, request, tipo, pk):
        return authorized_owner(request, tipo, pk)

    def handle_exception(self, exc):
        if isinstance(exc, (OperationalError, IntegrityError)):
            exc = RetryLater()
        elif isinstance(exc, OSError):
            exc = StorageUnavailable()
        return super().handle_exception(exc)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        if response.status_code == 503:
            response['Retry-After'] = '5'
        return response


class GalleryView(PhotographyView):
    parser_classes = [JSONParser]

    def get(self, request, tipo, pk):
        owner, field = self.owner(request, tipo, pk)
        return Response(snapshot(find_gallery(field, owner)))

    def patch(self, request, tipo, pk):
        owner, field = self.owner(request, tipo, pk)
        serializer = GalleryMutationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(mutate_for_stock(field, owner, serializer.validated_data, request.user))


class UploadView(PhotographyView):
    parser_classes = [MultiPartParser]

    def put(self, request, tipo, pk, photo_id):
        owner, field = self.owner(request, tipo, pk)
        serializer = UploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        prepared = prepare_image(data['arquivo'], data['sha256'])
        result, created = upload_for_stock(field, owner, photo_id, prepared, request.user)
        return Response(result, status=201 if created else 200)


class FileView(PhotographyView):
    def get(self, request, tipo, pk, photo_id, thumbnail=False):
        owner, field = self.owner(request, tipo, pk)
        gallery = find_gallery(field, owner)
        if gallery is None:
            raise NotFound()
        photo = get_object_or_404(Fotografia, pk=photo_id, galeria=gallery, removida_em__isnull=True)
        path = private_path(photo.miniatura if thumbnail else photo.arquivo)
        return FileResponse(path.open('rb'), content_type='image/jpeg' if thumbnail else photo.mime)
