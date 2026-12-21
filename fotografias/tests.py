import hashlib
import io
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import uuid
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, connections
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings
import jwt
from PIL import Image
from rest_framework.test import APITestCase, APIClient

from estoque.models import Entrada, EntradaItem, Produto, Saida, SaidaItem
from organizacoes.models import Secretaria, Coordenador
from usuarios.models import Usuario
from .models import Fotografia, Galeria, IdentidadeFotografias, OperacaoGaleria, VinculoEstoque
from .storage import private_path

ROLE = {'realm_access': {'roles': ['USER-ESTOQUE-SEMMALP']}}
ISSUER = 'https://issuer.example/realms/test'
AUDIENCE = 'test-stock-api'


def image_bytes(color='green'):
    out = io.BytesIO()
    Image.new('RGB', (48, 32), color).save(out, format='PNG')
    return out.getvalue()


class PhotoFixture:
    def setup_photos(self):
        self.directory = tempfile.TemporaryDirectory(prefix='sigest-photos-test-')
        self.addCleanup(self.directory.cleanup)
        config = override_settings(PHOTOS_PRIVATE_ROOT=self.directory.name, PHOTOS_ROLE_SOURCE='realm')
        config.enable()
        self.addCleanup(config.disable)
        self.secretaria = Secretaria.objects.create(nome='Secretaria sintética', sigla='TESTE')
        self.other_secretaria = Secretaria.objects.create(nome='Outra secretaria sintética')
        self.user = Usuario.objects.create(username='photo-test', secretaria=self.secretaria)
        self.other = Usuario.objects.create(username='other-test', secretaria=self.other_secretaria)
        self.product = Produto.objects.create(secretaria=self.secretaria, nome='Produto sintético', unidade_medida='UN', quantidade_atual=10)
        self.entry = Entrada.objects.create(secretaria=self.secretaria, registrado_por=self.user)
        self.coordinator = Coordenador.objects.create(secretaria=self.secretaria, nome='Coordenador sintético')
        self.exit = Saida.objects.create(secretaria=self.secretaria, liberado_por=self.user, coordenador=self.coordinator)
        self.url = f'/api/fotografias/estoque/produtos/{self.product.id}/'
        self.client.force_authenticate(user=self.user, token=ROLE)

    def upload(self, photo_id=None, content=None, url=None, digest=None):
        photo_id = photo_id or uuid.uuid4()
        content = content if content is not None else image_bytes()
        response = self.client.put(
            f'{url or self.url}{photo_id}/',
            {'arquivo': SimpleUploadedFile('untrusted-name.png', content, content_type='image/png'),
             'sha256': digest or hashlib.sha256(content).hexdigest()}, format='multipart')
        return photo_id, response

    def change(self, photos, version=0, operation=None, url=None, principal='auto', discard=None):
        payload = {'operacao': str(operation or uuid.uuid4()), 'versao': version,
                   'fotografias': [str(p) for p in photos],
                   'principal': str(photos[0]) if principal == 'auto' and photos else (None if principal == 'auto' else principal),
                   'descartar': [str(p) for p in (discard or [])]}
        return self.client.patch(url or self.url, payload, format='json')


class PhotographyTests(PhotoFixture, APITestCase):
    def setUp(self):
        self.setup_photos()

    def test_old_record_has_empty_gallery_without_writes(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['fotografias'], [])
        self.assertEqual(response.data['versao'], 0)
        self.assertEqual(Galeria.objects.count(), 0)

    def test_upload_attach_and_authenticated_download(self):
        photo_id, response = self.upload()
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data['persistida'])
        self.assertEqual(response.data['estado'], 'preparada')
        self.assertEqual(self.change([photo_id]).status_code, 200)
        photo = Fotografia.objects.get(pk=photo_id)
        self.assertEqual(private_path(photo.arquivo).read_bytes(), image_bytes())
        self.assertEqual(private_path(photo.arquivo).stat().st_mode & 0o777, 0o600)
        for suffix, mime in [('arquivo', 'image/png'), ('miniatura', 'image/jpeg')]:
            response = self.client.get(f'{self.url}{photo_id}/{suffix}/')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response['Content-Type'], mime)
            self.assertEqual(response['Cache-Control'], 'private, no-store')
            self.assertGreater(len(b''.join(response.streaming_content)), 0)
            response.close()
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantidade_atual, 10)

    def test_uuid_retry_does_not_duplicate(self):
        photo_id, _ = self.upload()
        _, response = self.upload(photo_id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Fotografia.objects.count(), 1)
        self.assertEqual(len(list(Path(self.directory.name).rglob('*.image'))), 1)

    def test_uuid_different_content_conflicts(self):
        photo_id, _ = self.upload()
        _, response = self.upload(photo_id, image_bytes('red'))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(private_path(Fotografia.objects.get(pk=photo_id).arquivo).read_bytes(), image_bytes())

    def test_uuid_cannot_be_rebound(self):
        photo_id, _ = self.upload()
        url = f'/api/fotografias/estoque/entradas/{self.entry.id}/'
        _, response = self.upload(photo_id, url=url)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(VinculoEstoque.objects.count(), 1)

    def test_mutation_retry_returns_original_result(self):
        photo_id, _ = self.upload()
        op = uuid.uuid4()
        first = self.change([photo_id], operation=op)
        retry = self.change([photo_id], operation=op)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data, retry.data)
        self.assertEqual(OperacaoGaleria.objects.count(), 1)
        self.assertEqual(self.change([], operation=op).status_code, 409)

    def test_stale_version_is_rejected(self):
        photo_id, _ = self.upload()
        self.assertEqual(self.change([photo_id]).status_code, 200)
        self.assertEqual(self.change([], version=0).status_code, 409)
        self.assertTrue(Fotografia.objects.get(pk=photo_id).ativa)

    def test_legacy_product_contract_and_delete_remain_compatible(self):
        legacy_url = f'/api/produtos/{self.product.id}/'
        before = self.client.get(legacy_url).data
        photo_id, _ = self.upload()
        self.change([photo_id])
        self.assertEqual(self.client.get(legacy_url).data, before)
        old_id = self.product.id
        self.assertEqual(self.client.delete(legacy_url).status_code, 204)
        gallery = Galeria.objects.get()
        self.assertEqual(gallery.referencia['registro_id'], old_id)
        self.assertEqual(gallery.referencia['tipo'], 'produto')
        self.assertTrue(private_path(Fotografia.objects.get(pk=photo_id).arquivo).exists())
        self.assertEqual(self.client.get(f'{self.url}{photo_id}/arquivo/').status_code, 404)

    def test_limit_and_replacement_when_full(self):
        photos = [self.upload()[0] for _ in range(6)]
        self.assertEqual(self.change(photos).status_code, 400)
        self.assertEqual(self.change(photos[:5]).status_code, 200)
        result = self.change(photos[1:], version=1)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.data['fotografias']), 5)
        old = Fotografia.objects.get(pk=photos[0])
        self.assertIsNotNone(old.removida_em)
        self.assertTrue(private_path(old.arquivo).exists())
        self.assertEqual(result.data['principal'], str(photos[1]))

    def test_removal_tombstone_blocks_reactivation_and_late_retry(self):
        photo_id, _ = self.upload()
        self.change([photo_id])
        op = uuid.uuid4()
        first = self.change([], version=1, operation=op)
        retry = self.change([], version=1, operation=op)
        self.assertEqual(first.data, retry.data)
        self.assertEqual(self.change([photo_id], version=2).status_code, 400)
        _, retry_upload = self.upload(photo_id)
        self.assertEqual(retry_upload.data['estado'], 'removida')
        self.assertEqual(self.client.get(f'{self.url}{photo_id}/arquivo/').status_code, 404)

    def test_staging_limit_and_explicit_discard(self):
        photos = [self.upload()[0] for _ in range(10)]
        self.assertEqual(self.upload()[1].status_code, 409)
        self.assertEqual(self.change([], discard=photos).status_code, 200)
        self.assertEqual(self.upload()[1].status_code, 201)

    def test_main_photo_and_duplicate_validation(self):
        photo_id, _ = self.upload()
        self.assertEqual(self.change([photo_id], principal=None).status_code, 400)
        self.assertEqual(self.change([photo_id, photo_id]).status_code, 400)
        self.assertEqual(self.change([photo_id], principal=str(uuid.uuid4())).status_code, 400)
        self.assertEqual(self.change([photo_id], discard=[photo_id]).status_code, 400)

    def test_movements_keep_independent_photos_including_batch(self):
        second = Produto.objects.create(secretaria=self.secretaria, nome='Outro produto', unidade_medida='UN')
        EntradaItem.objects.create(entrada=self.entry, produto=self.product, quantidade=1)
        EntradaItem.objects.create(entrada=self.entry, produto=second, quantidade=2)
        SaidaItem.objects.create(saida=self.exit, produto=self.product, quantidade=1)
        SaidaItem.objects.create(saida=self.exit, produto=second, quantidade=1)
        product_photo, _ = self.upload()
        self.change([product_photo])
        expected = []
        for tipo, owner in [('entradas', self.entry), ('saidas', self.exit)]:
            url = f'/api/fotografias/estoque/{tipo}/{owner.id}/'
            photo, _ = self.upload(url=url)
            self.assertEqual(self.change([photo], url=url, principal=None).status_code, 200)
            expected.append((url, photo))
            self.assertEqual(self.change([product_photo], url=url, version=1, principal=None).status_code, 400)
        replacement, _ = self.upload()
        self.change([replacement], version=1)
        self.product.ativo = False
        self.product.save()
        for url, photo in expected:
            self.assertEqual(self.client.get(url).data['fotografias'][0]['id'], str(photo))
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantidade_atual, 10)

    def test_private_access_and_secretaria_isolation(self):
        photo_id, _ = self.upload()
        urls = [self.url, f'{self.url}{photo_id}/arquivo/', f'{self.url}{photo_id}/miniatura/']
        self.client.force_authenticate(user=None, token=None)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_authenticate(user=self.other, token=ROLE)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.upload()[1].status_code, 404)
        self.assertEqual(self.change([]).status_code, 404)
        self.client.force_authenticate(user=self.user, token={})
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_authenticate(user=self.user, token={'resource_access': {'unrelated': {'roles': ROLE['realm_access']['roles']}}})
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_inactive_secretaria_and_unknown_type_denied(self):
        self.assertEqual(self.client.get(self.url.replace('produtos', 'usuarios')).status_code, 404)
        self.secretaria.ativa = False
        self.secretaria.save()
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_legacy_product_secretaria_change_does_not_transfer_photos(self):
        photo_id, _ = self.upload()
        self.change([photo_id])
        self.product.secretaria = self.other_secretaria
        self.product.save()
        self.client.force_authenticate(user=self.other, token=ROLE)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.get(f'{self.url}{photo_id}/arquivo/').status_code, 404)

    def test_invalid_image_hash_and_size_are_rejected(self):
        self.assertEqual(self.upload(content=b'not an image')[1].status_code, 400)
        self.assertEqual(self.upload(digest='0' * 64)[1].status_code, 400)
        with override_settings(PHOTOS_MAX_BYTES=4):
            self.assertEqual(self.upload()[1].status_code, 400)
        with override_settings(PHOTOS_MAX_PIXELS=4):
            self.assertEqual(self.upload()[1].status_code, 400)
        self.assertEqual(Fotografia.objects.count(), 0)

    def test_storage_failure_returns_retryable_without_metadata(self):
        with patch('fotografias.storage.durable_write', side_effect=OSError('test disk failure')):
            response = self.upload()[1]
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response['Retry-After'], '5')
        self.assertEqual(Fotografia.objects.count(), 0)
        self.assertEqual(Galeria.objects.count(), 0)

    def test_database_failure_after_file_write_recovers_on_retry(self):
        photo_id = uuid.uuid4()
        from django.db import OperationalError
        with patch('fotografias.services.Fotografia.objects.create', side_effect=OperationalError('simulated failure')):
            self.assertEqual(self.upload(photo_id)[1].status_code, 503)
        self.assertEqual(Fotografia.objects.count(), 0)
        self.assertEqual(self.upload(photo_id)[1].status_code, 201)
        self.assertEqual(Fotografia.objects.count(), 1)

    def test_missing_file_cannot_be_activated_and_retry_repairs(self):
        photo_id, _ = self.upload()
        photo = Fotografia.objects.get(pk=photo_id)
        private_path(photo.arquivo).unlink()
        self.assertEqual(self.change([photo_id]).status_code, 409)
        self.assertEqual(self.client.get(f'{self.url}{photo_id}/arquivo/').status_code, 503)
        self.assertEqual(self.upload(photo_id)[1].status_code, 200)
        self.assertEqual(self.change([photo_id]).status_code, 200)

    def test_path_traversal_blocked(self):
        from .storage import StorageUnavailable
        with self.assertRaises(StorageUnavailable):
            private_path('../../etc/passwd')

    def test_gallery_core_is_reusable_without_stock_owner(self):
        from .services import upload_photo, mutate_gallery
        from .storage import prepare_image
        gallery = Galeria.objects.create(limite=12)
        self.assertEqual(gallery.limite, 12)
        self.assertFalse(VinculoEstoque.objects.filter(galeria=gallery).exists())
        content = image_bytes()
        prepared = prepare_image(SimpleUploadedFile('test.png', content), hashlib.sha256(content).hexdigest())
        ids = [uuid.uuid4() for _ in range(6)]
        for photo_id in ids:
            upload_photo(gallery, photo_id, prepared, self.user)
        result = mutate_gallery(gallery, dict(operacao=uuid.uuid4(), versao=0, fotografias=ids, principal=None), self.user)
        self.assertEqual(len(result['fotografias']), 6)

    def test_partial_file_write_keeps_original_and_retry_recovers(self):
        from .storage import durable_write
        calls = []

        def fail_thumbnail(key, data):
            calls.append(key)
            if key.endswith('.thumb.jpg'):
                raise OSError('interrupted thumbnail')
            durable_write(key, data)

        photo_id = uuid.uuid4()
        with patch('fotografias.storage.durable_write', side_effect=fail_thumbnail):
            self.assertEqual(self.upload(photo_id)[1].status_code, 503)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(list(Path(self.directory.name).rglob('*.image'))), 1)
        self.assertEqual(Fotografia.objects.count(), 0)
        self.assertEqual(self.upload(photo_id)[1].status_code, 201)

    def test_mutation_failure_rolls_back_removal(self):
        from django.db import OperationalError
        photo_id, _ = self.upload()
        self.change([photo_id])
        with patch('fotografias.services.OperacaoGaleria.objects.create', side_effect=OperationalError('lost db')):
            self.assertEqual(self.change([], version=1).status_code, 503)
        photo = Fotografia.objects.get(pk=photo_id)
        self.assertTrue(photo.ativa)
        self.assertIsNone(photo.removida_em)
        self.assertEqual(Galeria.objects.get().versao, 1)
        self.assertTrue(private_path(photo.arquivo).exists())

    def test_audit_reports_orphans_missing_and_corrupt_without_deleting(self):
        import json
        from django.core.management import call_command
        photo_id, _ = self.upload()
        photo = Fotografia.objects.get(pk=photo_id)
        private_path(photo.miniatura).unlink()
        private_path(photo.arquivo).write_bytes(b'corruption fixture')
        orphan = Path(self.directory.name) / 'orphan.fixture'
        orphan.write_bytes(b'orphan fixture')
        out = io.StringIO()
        call_command('audit_photo_storage', stdout=out)
        report = json.loads(out.getvalue())
        self.assertEqual(report['ausentes'], [photo.miniatura])
        self.assertEqual(report['corrompidos'], [photo.arquivo])
        self.assertEqual(report['orfaos'], ['orphan.fixture'])
        self.assertTrue(orphan.exists())

    def test_identity_binding_cannot_silently_change_owner(self):
        from django.core.management import call_command, CommandError
        with override_settings(PHOTOS_JWT_ISSUER=ISSUER):
            call_command('bind_photo_identity', subject='new-subject', username=self.user.username, stdout=io.StringIO())
            call_command('bind_photo_identity', subject='new-subject', username=self.user.username, stdout=io.StringIO())
            with self.assertRaises(CommandError):
                call_command('bind_photo_identity', subject='new-subject', username=self.other.username, stdout=io.StringIO())
        self.assertEqual(IdentidadeFotografias.objects.get().usuario_id, self.user.id)


@override_settings(PHOTOS_JWT_ISSUER=ISSUER, PHOTOS_JWT_AUDIENCE=AUDIENCE,
                   PHOTOS_JWT_JWKS_URI=ISSUER + '/protocol/openid-connect/certs',
                   PHOTOS_JWT_AUTHORIZED_PARTY='app-mobile')
class JWTTests(PhotoFixture, APITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.wrong_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.setup_photos()
        self.client.force_authenticate(user=None)
        IdentidadeFotografias.objects.create(issuer=ISSUER, subject='test-subject', usuario=self.user, secretaria=self.secretaria)
        mocked = patch('fotografias.authentication.jwks_client')
        self.jwks_patch = mocked
        self.jwks = mocked.start()
        self.addCleanup(mocked.stop)
        self.jwks.return_value.get_signing_key_from_jwt.return_value = SimpleNamespace(key=self.key.public_key())

    def token(self, changes=None, key=None, remove=None):
        now = int(time.time())
        claims = dict(iss=ISSUER, sub='test-subject', aud=AUDIENCE, azp='app-mobile', iat=now, exp=now + 300, typ='Bearer', **ROLE)
        claims.update(changes or {})
        if remove:
            claims.pop(remove)
        return jwt.encode(claims, key or self.key, algorithm='RS256', headers={'kid': 'test-key'})

    def request_token(self, token):
        return self.client.get(self.url, HTTP_AUTHORIZATION=f'Bearer {token}')

    def test_valid_signed_token(self):
        self.assertEqual(self.request_token(self.token()).status_code, 200)
        self.jwks.assert_called_with(
            ISSUER + '/protocol/openid-connect/certs',
        )

    def test_signature_issuer_audience_expiry_and_type(self):
        cases = [{'iss': 'https://attacker.example'}, {'aud': 'another-api'}, {'exp': int(time.time()) - 1},
                 {'nbf': int(time.time()) + 300}, {'iat': int(time.time()) + 300}, {'typ': 'ID'}, {'sub': 'unknown'}]
        for claims in cases:
            with self.subTest(claims=claims):
                self.assertEqual(self.request_token(self.token(claims)).status_code, 401)
        self.assertEqual(self.request_token(self.token(key=self.wrong_key)).status_code, 401)
        self.assertEqual(self.request_token('garbage').status_code, 401)
        for claim in ['exp', 'iat', 'iss', 'aud', 'sub', 'azp']:
            self.assertEqual(self.request_token(self.token(remove=claim)).status_code, 401)

    def test_algorithm_confusion_is_rejected(self):
        token = jwt.encode({'sub': 'test'}, 'x' * 40, algorithm='HS256', headers={'kid': 'test-key'})
        self.assertEqual(self.request_token(token).status_code, 401)
        self.jwks.assert_not_called()

    def test_role_and_inactive_user(self):
        self.assertEqual(self.request_token(self.token({'realm_access': {'roles': []}})).status_code, 403)
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.request_token(self.token()).status_code, 401)

    def test_missing_config_or_jwks_outage_fail_closed(self):
        with override_settings(PHOTOS_JWT_AUDIENCE=''):
            self.assertEqual(self.request_token(self.token()).status_code, 503)
        self.jwks.return_value.get_signing_key_from_jwt.side_effect = jwt.PyJWKClientConnectionError('unavailable')
        self.assertEqual(self.request_token(self.token()).status_code, 503)

    def test_legacy_user_secretaria_change_does_not_grant_photo_access(self):
        self.user.secretaria = self.other_secretaria
        self.user.save()
        self.assertEqual(self.request_token(self.token()).status_code, 401)

    def test_audience_and_authorized_party_are_independent(self):
        self.assertEqual(self.request_token(self.token({'aud': ['account', AUDIENCE]})).status_code, 200)
        self.assertEqual(self.request_token(self.token({'aud': 'app-mobile'})).status_code, 401)
        self.assertEqual(self.request_token(self.token({'azp': 'other-client'})).status_code, 401)

    def test_only_configured_client_role_grants_access(self):
        claims = {'realm_access': {'roles': []}, 'resource_access': {'stock-client-fixture': ROLE['realm_access']}}
        with override_settings(PHOTOS_ROLE_SOURCE='client', PHOTOS_ROLE_CLIENT='stock-client-fixture'):
            self.assertEqual(self.request_token(self.token(claims)).status_code, 200)
            self.assertEqual(self.request_token(self.token()).status_code, 403)
            wrong = {'realm_access': {'roles': []}, 'resource_access': {'another-client': ROLE['realm_access']}}
            self.assertEqual(self.request_token(self.token(wrong)).status_code, 403)
        self.assertEqual(self.request_token(self.token(claims)).status_code, 403)

    def test_missing_role_policy_or_jwks_configuration_fails_closed(self):
        for options in [dict(PHOTOS_ROLE_SOURCE=''), dict(PHOTOS_ROLE_SOURCE='client', PHOTOS_ROLE_CLIENT=''),
                        dict(PHOTOS_JWT_JWKS_URI=''), dict(PHOTOS_JWT_JWKS_URI='http://issuer.example/keys'),
                        dict(PHOTOS_JWT_JWKS_URI='https://untrusted.example/keys')]:
            with self.subTest(options=options), override_settings(**options):
                self.assertEqual(self.request_token(self.token()).status_code, 503)

    def test_jwks_selection_and_signature_use_public_key_document(self):
        import json
        self.jwks_patch.stop()
        from .authentication import jwks_client
        jwks_client.cache_clear()
        self.addCleanup(jwks_client.cache_clear)
        public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        public.update(kid='test-key', alg='RS256', use='sig')
        document = json.dumps({'keys': [public]}).encode()
        # Mock transport only. PyJWKClient selection, parsing and RSA verification run.
        with patch('jwt.jwks_client.urllib.request.build_opener') as build:
            fetch = build.return_value.open
            fetch.return_value = io.BytesIO(document)
            self.assertEqual(self.request_token(self.token()).status_code, 200)
            request = fetch.call_args.args[0]
            self.assertEqual(request.full_url, ISSUER + '/protocol/openid-connect/certs')
            headers = {key.lower(): value for key, value in request.header_items()}
            self.assertEqual(headers.get('user-agent'), 'SIGEST-API/1.0')
            self.assertEqual(headers.get('accept'), 'application/json')
        # A cached key still checks the signature of every token.
        self.assertEqual(self.request_token(self.token(key=self.wrong_key)).status_code, 401)

    def test_auth_errors_do_not_echo_token_or_claims(self):
        token = self.token({'sub': 'sensitive-test-marker', 'exp': int(time.time()) - 1})
        response = self.request_token(token)
        self.assertEqual(response.status_code, 401)
        body = response.content.decode()
        self.assertNotIn(token, body)
        self.assertNotIn('sensitive-test-marker', body)


class ConcurrentGalleryTests(PhotoFixture, TransactionTestCase):
    def setUp(self):
        self.client = APIClient()
        self.setup_photos()

    def test_two_versions_cannot_both_commit(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        photos = [self.upload()[0] for _ in range(2)]
        barrier = Barrier(2)
        payloads = [{'operacao': str(uuid.uuid4()), 'versao': 0, 'fotografias': [str(photo)], 'principal': str(photo)} for photo in photos]

        def send(payload):
            client = APIClient()
            client.force_authenticate(user=self.user, token=ROLE)
            try:
                barrier.wait(timeout=5)
                return client.patch(self.url, payload, format='json').status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(send, payloads))
        self.assertTrue(all(code in (200, 409, 503) for code in statuses), statuses)
        # SQLite contention is retryable; retry the exact operations sequentially.
        retried = [self.client.patch(self.url, data, format='json').status_code for data in payloads]
        self.assertEqual(sorted(retried), [200, 409])
        self.assertEqual(Galeria.objects.get().versao, 1)
        self.assertEqual(Fotografia.objects.filter(ativa=True).count(), 1)

    def test_concurrent_upload_same_uuid_has_one_record(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        self.upload()  # Ensure the gallery exists before concurrent retries.
        photo_id = uuid.uuid4()
        barrier = Barrier(2)
        content = image_bytes()

        def send(_):
            client = APIClient()
            client.force_authenticate(user=self.user, token=ROLE)
            try:
                barrier.wait(timeout=5)
                return client.put(f'{self.url}{photo_id}/', {
                    'arquivo': SimpleUploadedFile('test.png', content),
                    'sha256': hashlib.sha256(content).hexdigest()}, format='multipart').status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(send, range(2)))
        self.assertTrue(all(code in (200, 201, 503) for code in statuses), statuses)
        self.assertIn(self.upload(photo_id)[1].status_code, (200, 201))
        self.assertEqual(Fotografia.objects.filter(pk=photo_id).count(), 1)


class PhotoMigrationTests(TransactionTestCase):
    def test_additive_migration_preserves_existing_product(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes('fotografias')
        executor.migrate([('fotografias', None)])
        try:
            secretaria = Secretaria.objects.create(nome='Legacy migration fixture')
            product = Produto.objects.create(secretaria=secretaria, nome='Legacy without photo', unidade_medida='UN', quantidade_atual=17)
            original_id = product.id
            MigrationExecutor(connection).migrate(latest)
            product.refresh_from_db()
            self.assertEqual(product.id, original_id)
            self.assertEqual(product.quantidade_atual, 17)
            self.assertEqual(Galeria.objects.count(), 0)
        finally:
            MigrationExecutor(connection).migrate(latest)
