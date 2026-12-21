# Validação da primeira etapa — 08/10/2026

## Atualização de autenticação — 19/10/2026

- Resultado final: **68 testes passaram** (28 legados e 40 de fotografias,
  incluindo 11 testes específicos de JWT/autorização). Tempo da suíte final:
  17,804 segundos. `check` sem problemas e `makemigrations --check --dry-run`
  sem alterações. Nenhuma migração foi criada ou aplicada nesta atualização.
- Novas verificações cobrem `aud` em lista, distinção entre `aud` e `azp`, role
  exclusiva do cliente configurado, recusa de namespace incorreto/configuração
  incompleta e ausência de token/claims nas respostas de erro.
- Um teste usa `PyJWKClient` real para interpretar um documento JWKS sintético e
  verificar RSA, simulando somente o transporte HTTP. Isso não equivale a validar
  um token emitido pelo Keycloak real. Nenhum token real foi obtido/utilizado.
- Discovery e JWKS do Tefé Cidadão retornaram **HTTP 403** na consulta pública.
  `check_photo_auth --network` terminou com erro esperado de integração pendente,
  identificando audiência, URI JWKS e origem da role ainda sem configuração.
- Auditoria em banco em memória confirmou consultas legadas anônimas e com
  Bearer inválido (200), além de PATCH anônimo de secretaria de usuário sintético
  (200). A proposta de correção, ainda não aplicada, está em `KEYCLOAK.md`.
- Comparação SHA-256 antes/depois: **zero alterações** nos fontes do Flutter e
  do backend original. Nenhum deploy, acesso autenticado real ou alteração de
  banco de produção. Backup privado anterior às edições em
  `/home/jhorlendev/sigest-recovery/keycloak-20261019/before-auth.tar.gz`.

Arquivos desta atualização, somente na cópia de desenvolvimento:

- Modificados: `fotografias/authentication.py`, `fotografias/permissions.py`,
  `fotografias/tests.py`, `config/photo_dev_settings.py`, `README-fotografias.md`
  e este relatório.
- Criados: `fotografias/management/commands/check_photo_auth.py`,
  `keycloak.env.example` e `KEYCLOAK.md`.

**Prontidão:** validação implementada e testada com fixtures; integração real
ainda pendente de configuração, acesso ao JWKS, provisionamento de identidade e
teste autorizado com access token real. Não declarar a API pronta para o app.

---

Fuso dos registros: America/Manaus.

## Resultados

| Verificação | Resultado |
| --- | --- |
| Flutter original: `flutter test --no-pub` | 3 testes passaram. |
| Flutter original: `flutter analyze --no-pub` | Nenhum problema. |
| Flutter original: `flutter build web --no-pub` | Passou; build local, não publicado. |
| Backend original, banco substituído por memória | 28 testes passaram; Django 6.1/DRF 3.18.0. |
| Cópia de desenvolvimento: `manage.py test --settings=config.photo_dev_settings --noinput` | 63 testes passaram em 51,924 s (28 legados + 35 novos). |
| `makemigrations --check --dry-run --settings=config.photo_dev_settings` | Sem alterações pendentes. |
| Migrações `fotografias.0001` e `0002` | Aplicadas somente ao banco isolado de desenvolvimento. |
| `pip check` no ambiente isolado | Nenhuma dependência quebrada. |
| Comparação de fontes com o backup SHA-256/byte a byte | Nenhuma alteração nos arquivos originais ou nos arquivos legados da cópia. |

## Arquivos adicionados na cópia de desenvolvimento

- `fotografias/{apps,models,authentication,permissions,serializers,services,stock,storage,views,urls,tests}.py`
- `fotografias/migrations/0001_initial.py`
- `fotografias/migrations/0002_identidadefotografias_secretaria.py`
- `fotografias/management/commands/audit_photo_storage.py`
- `fotografias/management/commands/bind_photo_identity.py`
- Arquivos `__init__.py` dos novos pacotes.
- `config/photo_dev_settings.py`, `config/photo_dev_urls.py`
- `requirements-photographs.txt`, `.gitignore`, `README-fotografias.md`, `VALIDACAO.md`
- Ambiente `.venv` e estado `.photo-dev`, locais e fora de controle de versão.

No projeto Flutter foram adicionados apenas os documentos
`docs/fotografias-verificacao-inicial.md` e `docs/fotografias-infraestrutura.md`.
Testes/build atualizaram saídas geradas normais; nenhum fonte Flutter mudou.

## Evidências de segurança e compatibilidade

- Banco dos testes e imagens de teste são descartáveis; não foi copiado o banco
  original e não foi criado registro de negócio no banco isolado fora dos testes.
- Todos os tokens são fixtures com chaves RSA efêmeras; nenhuma credencial real
  foi usada. Nos testes de JWT, apenas a obtenção da chave JWKS é simulada;
  assinatura, claims e autorização passam pelo autenticador real implementado.
- Testes recusam assinatura/issuer/audiência inválidos, expiração, iat/nbf futuros,
  ID token, algoritmo inesperado, ausência de claims, usuário desconhecido/inativo,
  papel ausente e secretaria divergente. Configuração/JWKS indisponível bloqueia.
- Acesso ao arquivo/miniatura exige autorização igual à dos metadados.
- Alterar a secretaria por endpoints legados não transfere acesso às fotos.
- Migração sobre registros sintéticos antigos preserva ID e saldo.
- Contrato GET de produto não muda após adicionar fotos. DELETE legado permitido
  continua retornando 204 sem apagar os arquivos da galeria; a origem é preservada.
- Concorrência e replay não duplicam fotos/operações. SQLite ocupado retorna 503
  recuperável; versão divergente retorna 409.
- Falha de thumbnail, arquivo ausente ou falha do banco não confirma persistência
  indevida. Retry recupera. Remoções são lógicas; os arquivos são conservados.
- Núcleo testado com seis imagens numa galeria de limite 12, sem vínculo de estoque,
  para demonstrar que o limite cinco pertence ao adaptador e não ao módulo genérico.

## Pendências reais

- A configuração aponta para esta máquina, mas não havia processo na porta 8000;
  a identificação histórica de uma instância implantada não foi verificada.
- Confirmar audiência e localização do papel no Keycloak e provisionar identidades
  de desenvolvimento. Sem isso, as rotas novas não liberam acesso operacional.
- Validar integração com Keycloak real, volume persistente, backup/retenção,
  limites de requisição e política CORS do ambiente que vier a ser usado.
- Autenticação legada continua inalterada: as views locais antigas aceitam consulta
  anônima e Bearer inválido. A correção global exige etapa própria.
- Android/dispositivo real, captura, fila offline e telas ainda não foram alterados
  nem validados; esta etapa entrega somente infraestrutura de backend.
- Idempotência de movimentações está documentada, sem modificar POSTs nem ativar
  sincronização automática de saldo.

Nenhum deploy foi realizado. Backup privado do código/configuração original:
`/home/jhorlendev/sigest-recovery/20261008-102649` (não inclui banco de dados).
