from rest_framework.test import APITestCase

from .models import Coordenador, Monitor, Secretaria, Setor


class OrganizacoesAPITests(APITestCase):
    def setUp(self):
        self.secretaria = Secretaria.objects.create(
            nome="Secretaria Municipal de Meio Ambiente",
            sigla="SEMMA",
        )
        self.setor = Setor.objects.create(
            codigo="SETOR API",
            nome="Setor API",
        )

    def test_lista_setores(self):
        response = self.client.get("/api/setores/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            any(setor["nome"] == "Setor API" for setor in response.data)
        )

    def test_cadastra_coordenador_com_setor(self):
        response = self.client.post(
            "/api/coordenadores/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Maria Silva",
                "setor": self.setor.id,
                "telefone": "92999990000",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["setor"], self.setor.id)
        self.assertEqual(response.data["setor_nome"], "Setor API")
        self.assertTrue(
            Coordenador.objects.filter(nome="Maria Silva", setor=self.setor).exists()
        )

    def test_cadastra_monitor_com_setor(self):
        response = self.client.post(
            "/api/monitores/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Ana Lima",
                "setor": self.setor.id,
                "telefone": "92999990001",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["setor"], self.setor.id)
        self.assertEqual(response.data["setor_nome"], "Setor API")
        self.assertTrue(
            Monitor.objects.filter(nome="Ana Lima", setor=self.setor).exists()
        )

    def test_setor_bloqueia_nome_repetido_normalizado_e_permite_proprio(self):
        duplicate = self.client.post(
            "/api/setores/",
            {"codigo": "OUTRO", "nome": "  setor   api  "},
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)

        updated = self.client.patch(
            f"/api/setores/{self.setor.id}/",
            {"nome": "  SETOR   ÁPI  "},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)

    def test_coordenador_bloqueia_nome_repetido_por_secretaria(self):
        first = self.client.post(
            "/api/coordenadores/",
            {
                "secretaria": self.secretaria.id,
                "nome": "João da Silva",
                "setor": self.setor.id,
            },
            format="json",
        )
        self.assertEqual(first.status_code, 201)

        duplicate = self.client.post(
            "/api/coordenadores/",
            {
                "secretaria": self.secretaria.id,
                "nome": "  joao   da silva ",
                "setor": self.setor.id,
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)

        updated = self.client.patch(
            f"/api/coordenadores/{first.data['id']}/",
            {"nome": " JOÃO   DA SILVA "},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)

    def test_monitor_bloqueia_nome_repetido_por_secretaria(self):
        first = self.client.post(
            "/api/monitores/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Ana de Souza",
                "setor": self.setor.id,
            },
            format="json",
        )
        self.assertEqual(first.status_code, 201)

        duplicate = self.client.post(
            "/api/monitores/",
            {
                "secretaria": self.secretaria.id,
                "nome": "  ANA   DE SOUZA ",
                "setor": self.setor.id,
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)
