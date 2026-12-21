from decimal import Decimal

from rest_framework.test import APITestCase

from organizacoes.models import Coordenador, Monitor, Secretaria, Setor
from usuarios.models import Usuario

from .models import Produto


class EstoqueAPITests(APITestCase):
    def setUp(self):
        self.secretaria = Secretaria.objects.create(
            nome="Secretaria de Educacao",
            sigla="SEMED",
        )
        self.setor = Setor.objects.create(
            codigo="SETOR TESTE",
            nome="Setor de Teste",
        )
        self.coordenador = Coordenador.objects.create(
            secretaria=self.secretaria,
            nome="Maria Silva",
            setor=self.setor,
        )
        self.monitor = Monitor.objects.create(
            secretaria=self.secretaria,
            nome="Ana Lima",
            setor=self.setor,
        )
        self.outra_secretaria = Secretaria.objects.create(
            nome="Secretaria de Saude",
            sigla="SEMSA",
        )
        self.outro_coordenador = Coordenador.objects.create(
            secretaria=self.outra_secretaria,
            nome="Joao Souza",
        )
        self.outro_monitor = Monitor.objects.create(
            secretaria=self.outra_secretaria,
            nome="Carlos Souza",
        )
        self.usuario = Usuario.objects.create_user(
            username="estoquista",
            password="senha123",
            secretaria=self.secretaria,
        )
        self.outro_usuario = Usuario.objects.create_user(
            username="estoquista-saude",
            password="senha123",
            secretaria=self.outra_secretaria,
        )
        self.produto = Produto.objects.create(
            secretaria=self.secretaria,
            nome="Papel A4",
            descricao="Resma com 500 folhas",
            unidade_medida="UN",
            estoque_minimo=Decimal("5.00"),
        )
        self.outro_produto = Produto.objects.create(
            secretaria=self.secretaria,
            nome="Caneta",
            unidade_medida="UN",
            estoque_minimo=Decimal("2.00"),
        )
        self.produto_outra_secretaria = Produto.objects.create(
            secretaria=self.outra_secretaria,
            nome="Seringa",
            unidade_medida="UN",
        )

    def test_api_raiz_lista_todos_os_recursos(self):
        response = self.client.get("/api/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.data.keys()),
            {
                "secretarias",
                "setores",
                "coordenadores",
                "monitores",
                "usuarios",
                "categorias",
                "produtos",
                "entradas",
                "saidas",
            },
        )

    def test_lista_produtos_com_campos_calculados(self):
        response = self.client.get("/api/produtos/")

        self.assertEqual(response.status_code, 200)
        produto = next(
            item for item in response.data if item["id"] == self.produto.id
        )
        self.assertEqual(produto["nome"], "Papel A4")
        self.assertEqual(produto["descricao"], "Resma com 500 folhas")
        self.assertEqual(produto["ativo"], True)
        self.assertEqual(produto["estoque_baixo"], True)
        self.assertIn("criado_em", produto)
        self.assertIn("atualizado_em", produto)

    def test_filtra_produtos_por_estoque_baixo(self):
        self.outro_produto.quantidade_atual = Decimal("10.00")
        self.outro_produto.save(update_fields=["quantidade_atual"])

        baixo = self.client.get(
            f"/api/produtos/?secretaria={self.secretaria.id}&estoque_baixo=true"
        )
        normal = self.client.get(
            f"/api/produtos/?secretaria={self.secretaria.id}&estoque_baixo=false"
        )

        self.assertEqual([produto["nome"] for produto in baixo.data], ["Papel A4"])
        self.assertEqual([produto["nome"] for produto in normal.data], ["Caneta"])

    def test_produto_novo_inicia_com_saldo_zero(self):
        response = self.client.post(
            "/api/produtos/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Borracha",
                "unidade_medida": "UN",
                "estoque_minimo": "3.00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        produto = Produto.objects.get(id=response.data["id"])
        self.assertEqual(produto.quantidade_atual, Decimal("0.00"))

    def test_categoria_pode_ser_criada_e_listada_sem_duplicidade(self):
        created = self.client.post(
            "/api/categorias/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Material de Limpeza",
                "icone": "cleaning_services",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201)

        duplicate = self.client.post(
            "/api/categorias/",
            {
                "secretaria": self.secretaria.id,
                "nome": "  material   de limpeza ",
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)

        listed = self.client.get(
            f"/api/categorias/?secretaria={self.secretaria.id}&ativo=true"
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data), 1)

    def test_categoria_ignora_acentos_e_permite_editar_o_proprio_nome(self):
        created = self.client.post(
            "/api/categorias/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Água Mineral",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        categoria_id = created.data["id"]

        duplicate = self.client.post(
            "/api/categorias/",
            {
                "secretaria": self.secretaria.id,
                "nome": "  agua   mineral  ",
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)

        updated = self.client.patch(
            f"/api/categorias/{categoria_id}/",
            {"nome": "  ÁGUA   MINERAL  "},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["nome_normalizado"], "agua mineral")

    def test_produto_reutiliza_nome_canonico_da_categoria(self):
        self.client.post(
            "/api/categorias/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Água Mineral",
            },
            format="json",
        )

        response = self.client.post(
            "/api/produtos/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Garrafa",
                "categoria": " agua   mineral ",
                "unidade_medida": "UN",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["categoria"], "Água Mineral")

    def test_produto_nao_duplica_ignorando_caixa_acentos_e_espacos(self):
        first = self.client.post(
            "/api/produtos/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Água Mineral",
                "unidade_medida": "UN",
                "estoque_minimo": "1.00",
            },
            format="json",
        )
        self.assertEqual(first.status_code, 201)

        duplicate = self.client.post(
            "/api/produtos/",
            {
                "secretaria": self.secretaria.id,
                "nome": "  agua   mineral  ",
                "unidade_medida": "UN",
                "estoque_minimo": "1.00",
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(
            duplicate.data["nome"]["code"],
            "duplicate_product",
        )
        self.assertEqual(Produto.objects.filter(secretaria=self.secretaria).filter(
            nome_normalizado="agua mineral"
        ).count(), 1)

    def test_edicao_permite_o_proprio_nome_normalizado(self):
        response = self.client.patch(
            f"/api/produtos/{self.produto.id}/",
            {"nome": "  PÁPEL   a4 "},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.nome_normalizado, "papel a4")

    def test_edicao_bloqueia_nome_de_outro_produto(self):
        response = self.client.patch(
            f"/api/produtos/{self.produto.id}/",
            {"nome": "  CANÊTA  "},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["nome"]["code"], "duplicate_product")

    def test_produto_inativo_tambem_bloqueia_novo_cadastro(self):
        Produto.objects.create(
            secretaria=self.secretaria,
            nome="Material arquivado",
            unidade_medida="UN",
            ativo=False,
        )

        response = self.client.post(
            "/api/produtos/",
            {
                "secretaria": self.secretaria.id,
                "nome": " MATERIAL   ARQUIVADO ",
                "unidade_medida": "UN",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["nome"]["produto_ativo"]), "False")

    def test_produto_nao_aceita_saldo_manual(self):
        response = self.client.post(
            "/api/produtos/",
            {
                "secretaria": self.secretaria.id,
                "nome": "Borracha",
                "unidade_medida": "UN",
                "quantidade_atual": "99.00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Produto.objects.filter(nome="Borracha").exists())

    def test_entrada_atualiza_quantidade_do_produto(self):
        response = self.client.post(
            "/api/entradas/",
            {
                "secretaria": self.secretaria.id,
                "registrado_por": self.usuario.id,
                "observacao": "Compra inicial",
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("10.00"))

    def test_entrada_com_varios_produtos_atualiza_todos(self):
        response = self.client.post(
            "/api/entradas/",
            {
                "secretaria": self.secretaria.id,
                "registrado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "50.00",
                    },
                    {
                        "produto": self.outro_produto.id,
                        "quantidade": "20.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.produto.refresh_from_db()
        self.outro_produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("50.00"))
        self.assertEqual(self.outro_produto.quantidade_atual, Decimal("20.00"))

    def test_entrada_nao_permite_quantidade_negativa(self):
        response = self.client.post(
            "/api/entradas/",
            {
                "secretaria": self.secretaria.id,
                "registrado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "-1.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("0.00"))

    def test_saida_desconta_quantidade_do_produto(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.coordenador.id,
                "liberado_por": self.usuario.id,
                "observacao": "Entrega ao setor",
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["setor"], self.setor.id)
        self.assertEqual(response.data["setor_nome"], self.setor.nome)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("40.00"))

    def test_saida_para_monitor_desconta_quantidade_do_produto(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "monitor": self.monitor.id,
                "liberado_por": self.usuario.id,
                "observacao": "Entrega ao monitor",
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["setor"], self.setor.id)
        self.assertEqual(response.data["setor_nome"], self.setor.nome)
        self.assertEqual(response.data["monitor"], self.monitor.id)
        self.assertIsNone(response.data["coordenador"])
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("40.00"))

    def test_saida_rejeita_coordenador_e_monitor_juntos(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.coordenador.id,
                "monitor": self.monitor.id,
                "liberado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("50.00"))

    def test_saida_rejeita_sem_coordenador_e_sem_monitor(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "liberado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("50.00"))

    def test_saida_nao_permite_quantidade_maior_que_estoque(self):
        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.coordenador.id,
                "liberado_por": self.usuario.id,
                "observacao": "Entrega ao setor",
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "1.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("0.00"))

    def test_saida_com_item_invalido_nao_movimenta_nenhum_produto(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.outro_produto.quantidade_atual = Decimal("5.00")
        self.produto.save(update_fields=["quantidade_atual"])
        self.outro_produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.coordenador.id,
                "liberado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                    {
                        "produto": self.outro_produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.outro_produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("50.00"))
        self.assertEqual(self.outro_produto.quantidade_atual, Decimal("5.00"))

    def test_produto_de_outra_secretaria_e_rejeitado(self):
        response = self.client.post(
            "/api/entradas/",
            {
                "secretaria": self.secretaria.id,
                "registrado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto_outra_secretaria.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto_outra_secretaria.refresh_from_db()
        self.assertEqual(
            self.produto_outra_secretaria.quantidade_atual,
            Decimal("0.00"),
        )

    def test_coordenador_de_outra_secretaria_e_rejeitado(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.outro_coordenador.id,
                "liberado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("50.00"))

    def test_monitor_de_outra_secretaria_e_rejeitado(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "monitor": self.outro_monitor.id,
                "liberado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("50.00"))

    def test_usuario_liberador_de_outra_secretaria_e_rejeitado(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.coordenador.id,
                "liberado_por": self.outro_usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("50.00"))

    def test_produto_repetido_na_entrada_e_rejeitado(self):
        response = self.client.post(
            "/api/entradas/",
            {
                "secretaria": self.secretaria.id,
                "registrado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                    {
                        "produto": self.produto.id,
                        "quantidade": "5.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("0.00"))

    def test_produto_repetido_na_saida_e_rejeitado(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.coordenador.id,
                "liberado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                    {
                        "produto": self.produto.id,
                        "quantidade": "5.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_atual, Decimal("50.00"))

    def test_nao_edita_ou_exclui_entrada_e_saida(self):
        entrada_response = self.client.post(
            "/api/entradas/",
            {
                "secretaria": self.secretaria.id,
                "registrado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "50.00",
                    },
                ],
            },
            format="json",
        )
        saida_response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.coordenador.id,
                "liberado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(entrada_response.status_code, 201)
        self.assertEqual(saida_response.status_code, 201)

        entrada_url = f"/api/entradas/{entrada_response.data['id']}/"
        saida_url = f"/api/saidas/{saida_response.data['id']}/"

        self.assertEqual(
            self.client.patch(entrada_url, {"observacao": "Alterada"}).status_code,
            405,
        )
        self.assertEqual(self.client.delete(entrada_url).status_code, 405)
        self.assertEqual(
            self.client.patch(saida_url, {"observacao": "Alterada"}).status_code,
            405,
        )
        self.assertEqual(self.client.delete(saida_url).status_code, 405)

    def test_relatorio_estoque_atual(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response = self.client.get(
            f"/api/relatorios/estoque-atual/?secretaria={self.secretaria.id}"
        )

        self.assertEqual(response.status_code, 200)
        produto = next(
            item for item in response.data if item["produto"] == self.produto.id
        )
        self.assertEqual(produto["produto_nome"], "Papel A4")
        self.assertEqual(produto["quantidade_atual"], "50.00")

    def test_relatorio_estoque_baixo(self):
        self.produto.quantidade_atual = Decimal("1.00")
        self.outro_produto.quantidade_atual = Decimal("10.00")
        self.produto.save(update_fields=["quantidade_atual"])
        self.outro_produto.save(update_fields=["quantidade_atual"])

        response = self.client.get(
            f"/api/relatorios/estoque-baixo/?secretaria={self.secretaria.id}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [produto["produto_nome"] for produto in response.data],
            ["Papel A4"],
        )

    def test_relatorios_entradas_saidas_e_extrato_produto(self):
        entrada_response = self.client.post(
            "/api/entradas/",
            {
                "secretaria": self.secretaria.id,
                "registrado_por": self.usuario.id,
                "observacao": "Entrada para relatorio",
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "50.00",
                    },
                ],
            },
            format="json",
        )
        saida_response = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "monitor": self.monitor.id,
                "liberado_por": self.usuario.id,
                "observacao": "Saida para relatorio",
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(entrada_response.status_code, 201)
        self.assertEqual(saida_response.status_code, 201)

        entradas = self.client.get(
            f"/api/relatorios/entradas/?produto={self.produto.id}"
        )
        saidas = self.client.get(
            f"/api/relatorios/saidas/?produto={self.produto.id}"
        )
        extrato = self.client.get(
            f"/api/relatorios/extrato-produto/?produto={self.produto.id}"
        )

        self.assertEqual(entradas.status_code, 200)
        self.assertEqual(saidas.status_code, 200)
        self.assertEqual(extrato.status_code, 200)
        self.assertEqual(entradas.data[0]["quantidade"], "50.00")
        self.assertEqual(saidas.data[0]["destinatario_tipo"], "monitor")
        self.assertEqual(saidas.data[0]["quantidade"], "10.00")
        self.assertEqual(extrato.data["quantidade_atual"], "40.00")
        self.assertEqual(
            [movimento["saldo"] for movimento in extrato.data["movimentos"]],
            ["50.00", "40.00"],
        )

    def test_relatorio_entregas_por_destinatario(self):
        self.produto.quantidade_atual = Decimal("50.00")
        self.produto.save(update_fields=["quantidade_atual"])

        response_saida = self.client.post(
            "/api/saidas/",
            {
                "secretaria": self.secretaria.id,
                "coordenador": self.coordenador.id,
                "liberado_por": self.usuario.id,
                "itens": [
                    {
                        "produto": self.produto.id,
                        "quantidade": "10.00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response_saida.status_code, 201)

        response = self.client.get(
            "/api/relatorios/entregas-destinatario/"
            f"?coordenador={self.coordenador.id}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["destinatario_tipo"], "coordenador")
        self.assertEqual(response.data[0]["destinatario"], self.coordenador.id)
        self.assertEqual(response.data[0]["produto"], self.produto.id)
        self.assertEqual(response.data[0]["quantidade_total"], "10.00")
