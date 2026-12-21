# Fotografias SIGEST — infraestrutura isolada de desenvolvimento

Implementação em `/home/jhorlendev/api-estoque-fotografias-dev`, baseada no backup
de `/home/jhorlendev/api-estoque`. Não é deploy nem mudança do servidor original.
Não contém cópia dos dados reais. Nenhum formulário ou serviço Flutter foi alterado.

## Ambiente

O ambiente `.venv` é próprio. `baseline.pth` nele referencia, somente para leitura,
as dependências Django 6.1/DRF 3.18.0 do ambiente original. As novas dependências
foram instaladas apenas no `.venv` desta cópia e estão fixadas em
`requirements-photographs.txt`. Para transportar o projeto, instale também as
dependências do backend original; esse arquivo contém apenas as adições.

Usar sempre `--settings=config.photo_dev_settings`. Esse módulo:

- usa exclusivamente `.photo-dev/db.sqlite3` e storage `.photo-dev/private`;
- usa chave de desenvolvimento própria e hosts locais;
- acrescenta o app/URLs de fotografias sem editar os arquivos legados;
- usa banco em memória nos testes;
- não fornece uma audiência JWT presumida.

Comandos a partir desta pasta:

```bash
.venv/bin/python -B manage.py test --settings=config.photo_dev_settings --noinput
.venv/bin/python -B manage.py makemigrations --check --dry-run --settings=config.photo_dev_settings
.venv/bin/python -B manage.py migrate --settings=config.photo_dev_settings --noinput
.venv/bin/python -B manage.py audit_photo_storage --settings=config.photo_dev_settings
```

Para uma sessão manual futura, após configurar a identidade e a audiência:

```bash
.venv/bin/python -B manage.py runserver 127.0.0.1:8001 --settings=config.photo_dev_settings
```

O servidor não foi iniciado nem publicado. A porta 8001 é sugerida para não
substituir o serviço que o Flutter espera na porta 8000.

## Autorização

As rotas novas aceitam exclusivamente access token Bearer RS256 com assinatura
conferida via JWKS do issuer configurado, issuer/audiência/expiração/iat/sub
obrigatórios, verificação de nbf quando presente e `typ=Bearer`.

- `PHOTOS_JWT_ISSUER`: configuração confiável, padrão do realm prefeitura.
- `PHOTOS_JWT_AUDIENCE`: obrigatória, sem padrão. Confirmar o valor da **API**
  no Keycloak; não inferir a partir de `app-mobile`.
- `PHOTOS_JWT_JWKS_URI`: obrigatória, sem padrão; confirmar no discovery.
- `azp=app-mobile`: cliente autorizado pelo backend, distinto da audiência.
- `PHOTOS_ROLE_SOURCE`: obrigatório, `realm` para `realm_access.roles` ou `client`
  para `resource_access[PHOTOS_ROLE_CLIENT].roles`. Neste último caso também é
  obrigatório configurar o identificador exato do cliente. Não há origem padrão.
- `IdentidadeFotografias`: vínculo explicitamente provisionado entre issuer/sub,
  usuário local e secretaria aprovada. Claims de nome/email não criam vínculos.
- Usuário inativo, identidade sem secretaria aprovada ou secretaria do usuário
  divergente da aprovada bloqueiam o acesso.
- Toda leitura/escrita verifica a secretaria do proprietário e a secretaria
  de origem da galeria. Alterar o proprietário por uma API legada não transfere
  acesso às evidências. Transferências legítimas exigirão procedimento explícito.
- Configuração incompleta ou indisponibilidade de JWKS bloqueiam o acesso (503).
- Ausência/token inválido: 401; papel ausente: 403; objeto fora do escopo: 404.
- Arquivos/miniaturas têm a mesma autorização e `Cache-Control: private, no-store`.

Provisionamento manual de identidade em desenvolvimento, somente depois de
conferir o `sub` e a secretaria por fonte administrativa confiável:

```bash
.venv/bin/python -B manage.py bind_photo_identity \
  --subject SUB_CONFERIDO --username USUARIO_LOCAL \
  --settings=config.photo_dev_settings
```

O comando não cria usuários nem reatribui identidades existentes. Não há token
real, identidade real ou audiência real configurada nesta cópia. Nos testes,
JWTs são assinados por RSA com chaves efêmeras e só a obtenção JWKS é simulada.

A verificação de 19/10/2026, instruções exatas para as configurações pendentes,
teste de conectividade sem credenciais e proposta para o legado estão em
`KEYCLOAK.md`. Discovery/JWKS retornaram HTTP 403; a integração com tokens reais
não foi concluída. `keycloak.env.example` contém apenas valores não secretos e
campos vazios, e não é carregado automaticamente.

A API legada permanece com sua configuração de autenticação original, que na
cópia analisada aceita consultas anônimas e Bearer inválido. Corrigir sua política
global exige uma etapa própria de compatibilidade; esta entrega não a altera.

## Contrato implementado

Base: `/api/fotografias/estoque/{tipo}/{id}/`.
`tipo`: `produtos`, `entradas` ou `saidas`; `id`: inteiro legado, preservado.

| Método/caminho relativo à base | Comportamento |
| --- | --- |
| `GET` base | Galeria com versão, limite, principal, fotografias ativas e preparadas. Sem galeria retorna lista vazia e versão zero, sem gravar dados. |
| `PUT {uuid}/` | Multipart com `arquivo` e `sha256`; prepara arquivo durável. Retorna 201 na criação ou 200 no retry idêntico. |
| `PATCH` base | Atualização atômica da lista ativa, principal, ordem e descartes com UUID de operação e versão esperada. |
| `GET {uuid}/arquivo/` | Arquivo original autenticado. |
| `GET {uuid}/miniatura/` | Miniatura JPEG autenticada. |

Exemplo de PATCH (UUIDs ilustrativos):

```json
{
  "operacao": "8dba689c-6ea8-4a13-913e-b987869f90e7",
  "versao": 0,
  "fotografias": ["4fc46ee5-04ef-4b72-bdb4-ec00f6f81ad6"],
  "principal": "4fc46ee5-04ef-4b72-bdb4-ec00f6f81ad6",
  "descartar": []
}
```

`fotografias` é a lista completa desejada, na ordem desejada. Fotos ativas omitidas
são removidas logicamente. `descartar` permite cancelar fotos preparadas.
Produto com fotos exige principal; movimentação pode usar `principal: null`.
Repetir operação idêntica retorna o resultado original, mesmo se a galeria tiver
avançado depois; fazer GET para conhecer o estado mais recente.

- Até cinco fotos ativas no estoque; até dez preparadas por galeria para limitar
  staging e permitir substituição quando a galeria já tem cinco imagens.
- JPEG/PNG/WebP estáticos; até 10 MiB e 24 milhões de pixels; hash verificado.
- Não confiar em nome/MIME fornecido pelo cliente. SVG/GIF/animações não aceitos.
- Principal substituída somente depois de o novo arquivo ter persistido.
- Mesmo UUID com conteúdo/vínculo diferente, versão antiga ou operação divergente:
  409. Validação inválida: 400. Falha de disco/banco ou contenção SQLite: 503,
  `Retry-After: 5`; repetir com os mesmos UUIDs/payloads.
- Foto removida tem tombstone: retry de upload não a reativa e download dá 404.
- Não há exclusão física automática. Isso preserva evidências e exige planejamento
  de retenção/capacidade antes de uso operacional.

## Modelos, migrações e reutilização

- `Galeria`: UUID, versão, limite, principal e referência de origem definida pelo
  servidor. O limite não está fixado em cinco no núcleo; há teste com seis fotos
  numa galeria de limite 12, sem proprietário de estoque.
- `Fotografia`: UUID imutável, arquivo privado, miniatura, hash, metadados, autor,
  ordem, estado ativo/preparado e tombstone.
- `OperacaoGaleria`: UUID, hash canônico, autor e resultado persistido.
- `IdentidadeFotografias`: identidade OIDC e secretaria aprovada.
- `VinculoEstoque`: FK exclusiva para produto, entrada ou saída; exatamente um
  proprietário. Lote usa a galeria da movimentação, não uma galeria por item.

Migrações:

1. `fotografias/0001_initial.py`: estruturas, índice e constraints.
2. `fotografias/0002_identidadefotografias_secretaria.py`: escopo aprovado da
   identidade. Identidades sem esse escopo ficam bloqueadas; não há concessão
   automática por backfill.

Nenhuma migração altera tabelas ou IDs do estoque. Referências de autoria são
protegidas. Exclusão física de um produto permitida pelas regras legadas remove
apenas seu vínculo novo: a galeria e arquivos continuam preservados com a origem
registrada, mas inacessíveis pelas rotas daquele produto removido. Inativação
continua funcionando. As fotos das movimentações permanecem independentes.

Serviços de galeria/storage não dependem de modelos do estoque; `stock.py` contém
as associações e política do domínio. Viveiro pode criar adaptadores de espécie
e lote com limites próprios sobre o mesmo núcleo, sem reutilizar indevidamente
o papel ou autorização de estoque.

## Persistência, reconciliação e limites

Arquivos binários privados, sem Base64. Gravação temporária no próprio diretório
persistente, flush/fsync e rename atômico antes do commit de metadados. Erro de
gravação não produz resposta de persistência confirmada.

Filesystem e banco não compartilham transação. Uma falha depois da escrita pode
deixar arquivo órfão, conservado intencionalmente. Retry recupera a operação;
`audit_photo_storage` identifica ausentes, originais corrompidos e órfãos sem
excluir nada. Se faltar arquivo de foto conhecida, reenviar o mesmo UUID/conteúdo
repara o arquivo. A vinculação de um arquivo ausente é rejeitada.

A fila offline, captura/compressão no aparelho e integração visual são etapas
futuras. A miniatura é gerada agora no servidor; o original recebido não é
recomprimido para preservar o hash confirmado.

Nenhum POST de estoque ganhou retry automático. A idempotência futura de saldo
exige UUID/hash/resultado na mesma transação da entrada/saída e consulta de
resultado após timeout. O plano está na documentação do Flutter.

## Verificação e pendências

Os testes usam exclusivamente banco em memória, storage temporário e fixtures
sintéticas. Cobrem galerias sem foto, upload, leitura, principal, remoção,
substituição, limites, vínculos, lotes, JWT real assinado, isolamento, migração,
concorrência, retries e falhas de disco/banco. Não exercitam o Keycloak real.

Antes de integrar Flutter ou implantar: confirmar audiência/localização do papel,
provisionar identidades conferidas, validar contra Keycloak real em desenvolvimento,
definir volume/backup/retenção e limites de requisição no servidor, além da política
CORS para o ambiente Web real. Nenhum deploy está autorizado por esta entrega.

Referências consultadas: [validação JWT](https://pyjwt.readthedocs.io/en/stable/usage.html),
[autenticação DRF](https://www.django-rest-framework.org/api-guide/authentication/) e
[storage Django](https://docs.djangoproject.com/en/6.0/ref/files/storage/).
