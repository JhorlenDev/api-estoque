"""Read-only reconciliation. Never deletes evidence or staged/orphaned files."""
import hashlib
import json
from django.core.management.base import BaseCommand
from fotografias.models import Fotografia
from fotografias.storage import private_path, storage_root


class Command(BaseCommand):
    help = 'Audita arquivos ausentes, corrompidos e órfãos sem modificar dados.'

    def handle(self, *args, **options):
        referenced = set()
        missing, corrupt = [], []
        for photo in Fotografia.objects.iterator():
            for key in (photo.arquivo, photo.miniatura):
                referenced.add(key)
                if not private_path(key).is_file():
                    missing.append(key)
            original = private_path(photo.arquivo)
            if original.is_file() and hashlib.sha256(original.read_bytes()).hexdigest() != photo.sha256:
                corrupt.append(photo.arquivo)
        root = storage_root()
        found = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
        self.stdout.write(json.dumps({'ausentes': sorted(missing), 'corrompidos': sorted(corrupt),
                                      'orfaos': sorted(found - referenced)}, indent=2))
