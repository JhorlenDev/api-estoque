import hashlib
import io
import os
from pathlib import Path
import tempfile
import warnings

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import APIException, ValidationError


class StorageUnavailable(APIException):
    status_code = 503
    default_detail = 'Armazenamento indisponível; mantenha a cópia local e tente novamente.'


def storage_root():
    configured = getattr(settings, 'PHOTOS_PRIVATE_ROOT', '')
    if not configured:
        raise StorageUnavailable()
    root = Path(configured).resolve()
    if not Path(configured).is_absolute():
        raise StorageUnavailable()
    return root


def private_path(key):
    root = storage_root()
    path = (root / key).resolve()
    if not path.is_relative_to(root) or path == root:
        raise StorageUnavailable()
    return path


def durable_write(key, content):
    path = private_path(key)
    root = storage_root()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    parent = root
    for part in path.relative_to(root).parts[:-1]:
        child = parent / part
        child.mkdir(exist_ok=True, mode=0o700)
        directory_fd = os.open(parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        parent = child
    # A deterministic key and atomic rename make retry safe after a DB rollback.
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def prepare_image(upload, expected_hash):
    maximum = getattr(settings, 'PHOTOS_MAX_BYTES', 10 * 1024 * 1024)
    if upload.size > maximum:
        raise ValidationError('Arquivo excede o limite de tamanho.')
    content = upload.read(maximum + 1)
    if not content or len(content) > maximum:
        raise ValidationError('Arquivo vazio ou grande demais.')
    digest = hashlib.sha256(content).hexdigest()
    if digest != expected_hash:
        raise ValidationError('SHA-256 não corresponde ao arquivo.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as source:
                if source.format not in ('JPEG', 'PNG', 'WEBP') or getattr(source, 'n_frames', 1) != 1:
                    raise ValidationError('Use JPEG, PNG ou WebP estático.')
                width, height = source.size
                if width * height > getattr(settings, 'PHOTOS_MAX_PIXELS', 24_000_000):
                    raise ValidationError('Dimensões da imagem excedem o limite.')
                mime = Image.MIME[source.format]
                source.verify()
            with Image.open(io.BytesIO(content)) as source:
                thumbnail = ImageOps.exif_transpose(source).convert('RGB')
                thumbnail.thumbnail((384, 384))
                output = io.BytesIO()
                thumbnail.save(output, format='JPEG', quality=80)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValidationError('Imagem inválida ou não suportada.') from exc
    return dict(content=content, thumbnail=output.getvalue(), sha256=digest,
                mime=mime, tamanho=len(content), largura=width, altura=height)


def persist_image(gallery_id, photo_id, prepared):
    base = f'{gallery_id}/{photo_id}/{prepared["sha256"]}'
    original, thumbnail = base + '.image', base + '.thumb.jpg'
    durable_write(original, prepared['content'])
    durable_write(thumbnail, prepared['thumbnail'])
    return original, thumbnail
