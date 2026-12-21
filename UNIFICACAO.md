# API unificada do SIGEST

O projeto principal é `/home/jhorlendev/api-estoque`. Estoque e fotografias usam o mesmo projeto, configuração padrão, servidor e banco. Não é necessário executar o backend de fotografias separado.

Integrados: aplicativo `fotografias/` com testes e migrações 0001 e 0002; rota `/api/fotografias/` em `config/urls.py`; configurações privadas em `config/photo_settings.py`, importadas por `config/settings.py`; dependências em `requirements.txt`. Rotas e regras do estoque foram preservadas.

O banco `db.sqlite3` original NÃO foi migrado ou modificado nesta consolidação. As duas migrações de fotografias estão prontas, mas precisam ser aplicadas em uma etapa autorizada antes do uso das fotografias neste banco. Não foi iniciado servidor, realizado deploy ou habilitada a sincronização no Flutter.

A autenticação das fotos continua bloqueada até confirmar `PHOTOS_JWT_AUDIENCE`, `PHOTOS_JWT_JWKS_URI`, `PHOTOS_ROLE_SOURCE` e, se necessário, `PHOTOS_ROLE_CLIENT`. Consulte KEYCLOAK.md. A ausência de autorização nos endpoints legados não foi corrigida nesta consolidação, para preservar o contrato existente.

Armazenamento privado: `.private-photos/`, sem rota pública de mídia. Testes usam `config.test_settings`, banco em memória e armazenamento temporário.

Comandos de verificação, a partir desta pasta:

```sh
venv/bin/python manage.py check
venv/bin/python manage.py makemigrations --check --dry-run --settings=config.test_settings
venv/bin/python manage.py test --settings=config.test_settings --noinput
```

Backup privado dos dois projetos antes da integração: `/home/jhorlendev/sigest-recovery/api-unificacao-20261203-224900/`. A pasta criada com o nome incorreto `api-estoquei` foi movida para esse backup como `api-estoquei-copia-interrompida`. O projeto `api-estoque-fotografias-dev` permanece apenas como referência histórica; os documentos copiados que mencionam essa pasta descrevem a etapa anterior de desenvolvimento.
