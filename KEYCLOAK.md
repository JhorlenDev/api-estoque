# Autenticação do SIGEST — verificação em 19/10/2026

Esta etapa modifica somente `/home/jhorlendev/api-estoque-fotografias-dev`.
Não há deploy, alteração de Flutter, configuração administrativa do Keycloak ou
escrita em banco de produção. O diagnóstico do legado usa dados sintéticos em
SQLite em memória. Não foram lidos ou armazenados tokens reais.

## O que foi confirmado e o que não foi

| Item | Evidência e estado |
| --- | --- |
| Issuer configurado no aplicativo | `https://sso.tefe.am.gov.br/realms/prefeitura`, em `lib/services/auth_service.dart`. Não foi validado remotamente pelo discovery. |
| Client ID do aplicativo | `app-mobile`. Identifica o cliente que obtém o token, não determina a audiência da API. |
| Redirect URI do aplicativo | `com.bolsatefe.app://oauthredirect`. |
| Scopes solicitados | `openid profile email roles`. Solicitar `roles` não comprova o mapper efetivo. |
| Papel exigido no Flutter | `USER-ESTOQUE-SEMMALP`. |
| Audiência da API (`aud`) | Não consta no código Flutter nem nos arquivos do backend examinados. Continua sem valor configurado. |
| Origem efetiva da role | Não confirmada; o Flutter agrega diversas origens sem distingui-las. |
| Discovery e JWKS reais | GETs HTTPS em 19/10/2026 retornaram HTTP 403. A causa não foi inferida: pode envolver servidor ou infraestrutura intermediária. |
| Algoritmo de tokens reais | Não confirmado; backend aceita somente RS256. Necessário conferir a política do realm/chaves. |
| Identidades reais locais | Não provisionadas nem testadas. |

URLs consultadas, sem credenciais e sem imprimir corpos das respostas:

- `https://sso.tefe.am.gov.br/realms/prefeitura/.well-known/openid-configuration`
- `https://sso.tefe.am.gov.br/realms/prefeitura/protocol/openid-connect/certs`

A segunda URL é o caminho convencional documentado do Keycloak; não foi tomada
como `jwks_uri` confirmado porque o discovery e as chaves estavam inacessíveis.
Não foi desativada verificação TLS nem tentado contornar o HTTP 403.

## Como o Flutter encontra a role

`JwtUtils.extractRoles` lê `realm_access.roles` e percorre todos os clientes de
`resource_access`, juntando as respectivas listas `roles`. No login,
`AuthService.login` reúne esse resultado tanto do access token quanto do ID token
e procura o nome `USER-ESTOQUE-SEMMALP`. Isso elimina a informação da origem.

Na retomada da sessão, o aplicativo prefere a lista `cachedRoles`; só na ausência
desse cache extrai roles do access token. A renovação de token não atualiza essa
lista de roles. Portanto, o aplicativo pode permitir a entrada na interface com
uma role antiga ou presente apenas no ID token. O backend deve verificar o
access token recebido em cada chamada, independentemente dessa decisão da UI.

Não há configuração `audience` no pedido de login e o utilitário Flutter não
valida `aud`. O backend não pode adotar `app-mobile`, `account` ou outro valor
como audiência apenas porque são identificadores comuns do Keycloak.

## Configuração implementada

O arquivo `keycloak.env.example` é um modelo sem segredos. Não é carregado
automaticamente. As variáveis precisam ser exportadas no processo que executar
`config.photo_dev_settings`.

| Configuração | Valor/ação exigida |
| --- | --- |
| `PHOTOS_JWT_ISSUER` | Padrão igual ao Flutter; confirmar igualdade exata com o issuer do discovery. |
| `PHOTOS_JWT_AUDIENCE` | Preencher com a audiência destinada à API, confirmada administrativamente e emitida em `aud` do access token. |
| `PHOTOS_JWT_JWKS_URI` | Preencher com o `jwks_uri` do discovery verificado. HTTPS, mesmo host do issuer, sem credenciais/query/fragmento na URL. |
| `PHOTOS_JWT_AUTHORIZED_PARTY` | Política local fixada em `app-mobile`, de acordo com o client ID do Flutter. Exige `azp=app-mobile`; ainda falta confirmar isso num token real. Não substitui `aud`. |
| `PHOTOS_ROLE_SOURCE` | Preencher com `realm` OU `client`, após identificar a origem efetiva da role no access token. |
| `PHOTOS_ROLE_CLIENT` | Para origem `client`, preencher com a chave exata em `resource_access`. Não presumir que seja `app-mobile`. |

As três configurações ainda vazias são audiência, JWKS URI e origem da role.
Se a origem for `client`, também falta o identificador desse cliente.
Configuração incompleta bloqueia o acesso; não há fallback para aceitar tudo.

O autenticador valida assinatura RSA RS256, issuer, audiência (inclusive `aud`
em lista), expiração, iat, nbf quando presente, sub, azp e `typ=Bearer`. Rejeita
ID tokens e não usa `jku`, `x5u` ou issuer informados pelo token para selecionar
o servidor de chaves. O cache JWKS não dispensa conferir a assinatura a cada
requisição. Variáveis locais do autenticador são marcadas sensíveis para os
relatórios de erro Django; respostas não ecoam token ou claims.

Em seguida exige identidade issuer/sub previamente provisionada, usuário ativo,
secretaria aprovada e acesso ao registro. A autorização lê somente a origem da
role configurada, sem juntar roles de clientes arbitrários.

## O que pedir ao administrador do Keycloak

Não é necessário fornecer senha, token completo ou client secret.

1. Valor da audiência **da API** que deve estar no access token recebido pelo
   cliente `app-mobile`; confirmar o mapper/client scope que emite esse valor.
2. Se necessário, configurar Audience mapper/client scope aplicável ao login
   atual de `app-mobile`. Se o scope for opcional e o Flutter não o solicitar,
   ele não resolverá a integração atual sem uma etapa adicional. Planejar a
   alteração administrativa em ambiente autorizado, sem alterar produção aqui.
3. Localização exata de `USER-ESTOQUE-SEMMALP`: realm ou client role e qual client.
   Garantir que o mapper inclua a role no **access token**, não apenas no ID token.
4. Discovery acessível a partir do backend e `jwks_uri` confirmado, com chave de
   assinatura RS256 compatível; resolver o HTTP 403 com a equipe responsável.
5. Para um usuário de desenvolvimento autorizado, confirmar o vínculo
   issuer/sub → usuário local → secretaria. Fazer o provisionamento local por
   canal administrativo, sem registrar tokens ou dados pessoais no relatório.

Após configurar, rodar:

```bash
.venv/bin/python -B manage.py check_photo_auth --network --settings=config.photo_dev_settings
```

Esse comando apenas consulta metadados públicos, imprime nomes de configurações
pendentes/status e nunca recebe token. Ele não libera acesso nem considera uma
configuração preenchida como prova de funcionamento ponta a ponta.

O teste final com token real exige login autorizado no Tefé Cidadão e requisição
de leitura à API de desenvolvimento, com o access token somente em memória/no
cabeçalho Authorization. Não colocar o token em argumentos de shell, histórico,
URLs, chat, arquivos de validação ou logs. Esse teste **não foi executado**.

## Investigação e proposta para o legado — ainda não aplicada

A configuração efetiva da cópia legada é `SessionAuthentication` e
`BasicAuthentication` com `AllowAny`. Não há autenticação Bearer nas views.
Filtros como `?secretaria=` são filtros funcionais, não autorização por usuário.

Auditoria isolada em memória, sobre o código legado inalterado:

- GET de produtos, entradas, saídas e usuários: 200 sem credencial e com Bearer
  sintético inválido.
- PATCH anônimo de secretaria de um usuário sintético: 200 e mudança persistida
  somente no banco em memória. O serializer também permite editar `perfil`,
  `is_active` e senha; isso requer revisão específica de autorização.

Proposta compatível, em etapa separada:

1. Confirmar audiência, role e vínculos antes de exigir autenticação nas rotas
   que o app já usa. O Flutter já envia Bearer, mas isso não prova que seus tokens
   contenham todas as claims necessárias.
2. Na cópia de desenvolvimento, extrair a verificação criptográfica comum e
   aplicar autenticação/permissões explicitamente às views da API; preservar o
   login de sessão do Django Admin em seu próprio escopo. Não aplicar a role de
   estoque indiscriminadamente a futuros módulos.
3. Restringir querysets pela secretaria aprovada do usuário, inclusive relatórios
   e consultas por ID. Parâmetros de filtro nunca podem ampliar esse escopo.
4. Validar os IDs de usuário responsável contra a identidade autenticada.
   Preservar nomes de campos/respostas para o Flutter; rejeitar personificação.
   Eventual delegação administrativa precisa de regra explícita.
5. Separar leitura de usuários das operações administrativas de alteração de
   secretaria, perfil, estado e senha. Não inventar uma role administrativa:
   identificar a política existente e restringir esses writes antes da ativação.
6. Verificar a política dos cadastros compartilhados, como setores, que não têm
   necessariamente secretaria no modelo. Não aplicar um filtro inexistente.
7. Criar testes de 401/403/404, isolamento e personificação, mantendo testes de
   payloads/saldos com identidades de teste autenticadas. Só depois planejar
   ativação e recuperação com o responsável. Não manter fallback anônimo.

Nada dessa proposta alterou os endpoints legados nesta etapa. A segurança global
da API antiga continua sendo uma pendência; a autenticação nova protege as rotas
de fotografias, não corrige automaticamente as demais rotas.

## Referências

O discovery e o endpoint de certificados são descritos na
[documentação oficial de endpoints Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).
A audiência depende dos mappers/client scopes, conforme o
[guia administrativo Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_audience).
A verificação de claims/assinatura usa [PyJWT](https://pyjwt.readthedocs.io/en/stable/usage.html).
