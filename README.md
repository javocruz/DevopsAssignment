# Edgebook

IF THE UI LOOKS WEIRD! REMEMBER TO HARD RELOAD!! cmd + shift + R

A paper-trading desk for prediction markets. Edgebook pulls markets, asks Jev (TypeSafe AI) for its own probability on each one, places paper bets where Jev disagrees with the crowd, and scores whether Jev was actually better than the market once markets resolve.

**Pipeline:** fetch markets -> gather news -> ask Jev -> decide bets -> settle bets -> score Jev

## Quick start

From a clean clone, start Docker Desktop. On Apple Silicon, enable Rosetta for the SQL Server image.

```bash
cp .env.example .env
docker compose up --build
```

Use three distinct local passwords in the copied file before the first boot. Intel listens on port 8001 and Book on 8002. Check `/health` on each. Port 8080 serves the static UI. It reads both service URLs from `ui/config.js`. The default sources use fixtures and the stub forecaster.

SQL Server keeps both databases in the named volume `sql-data`. Use `docker compose down` to stop the stack and keep the rows.

To run just Intel and its database, use `docker compose up --build intel`. To exercise Book's routes with Intel available, use `docker compose up --build intel book`. Book can serve `/portfolio` with only its own database.

## Azure setup for Assignment 2

GitHub Actions publishes the [Edgebook dashboard](https://jcruzieu2024ui.z28.web.core.windows.net/) to Azure Storage after both services pass their health checks.

On November 26, Azure CLI listed the enabled Azure for Students subscription, the resource group, the SQL server and the two application databases in France Central. Both databases had a one-vCore serverless SKU, the free limit enabled, and AutoPause on exhaustion. TCP port 1433 was reachable from the development machine. ADR 7 records the earlier encrypted driver check.

The subscription policy allows France Central. All five providers below were registered. The regional Container Apps quota reported one managed environment allowed and zero used. GitHub listed zero repository Actions variables and zero repository Actions secrets. These are the read-only inventory commands used for those checks:

```bash
az account show --query '{subscription:name,state:state}'
az resource list -g rg-jcruz-ieu2024 --query '[].{name:name,type:type,location:location}'
az policy assignment list --query "[?contains(displayName,'region')].parameters"
az sql db list -g rg-jcruz-ieu2024 -s jcruz-ieu2024-sql \
    --query '[].{name:name,sku:sku.name,free:useFreeLimit,onExhaustion:freeLimitExhaustionBehavior}'
az rest --method get --url "https://management.azure.com/subscriptions/$(az account show --query id -o tsv)/providers/Microsoft.App/locations/francecentral/usages?api-version=2024-03-01"
gh secret list --json name
gh variable list --json name
```

### Initial setup for Javi to run

Use Bash or Azure Cloud Shell. These are the remaining setup commands. Use the existing SQL server and databases. Run from the repository root for the GitHub steps. Keep the same Bash session for the variables below.

```bash
set -euo pipefail
prefix=jcruz-ieu2024
group=rg-$prefix
region=francecentral
storage=jcruzieu2024ui
repo=javocruz/DevopsAssignment
scope=$(az group show -n "$group" --query id -o tsv)

for provider in Microsoft.App Microsoft.OperationalInsights Microsoft.Sql Microsoft.Storage Microsoft.ManagedIdentity; do
    az provider register -n "$provider" --wait
done
az extension add -n containerapp --upgrade
az storage account create -g "$group" -n "$storage" -l "$region" --sku Standard_LRS --kind StorageV2 -o none
az storage blob service-properties update --account-name "$storage" --static-website --index-document index.html -o none
az storage account show -g "$group" -n "$storage" --query primaryEndpoints.web -o tsv
az containerapp env create -g "$group" -n "$prefix-env" -l "$region" --logs-destination none -o none
for svc in intel book; do
    az containerapp create -g "$group" -n "$prefix-$svc" --environment "$prefix-env" \
        --image mcr.microsoft.com/k8se/quickstart:latest --ingress external --target-port 8000 \
        --min-replicas 0 --max-replicas 1 --cpu 0.25 --memory 0.5Gi -o none
done
```

Port 8000 is the Edgebook image port. Check the deployed service's health after the pipeline replaces the placeholder. The application supplies the browser CORS policy.

### SQL users and encrypted login check

From an allowed client IP, connect directly to each application database as its SQL administrator. Use the existing contained users if already provisioned. In the Bash session, the following creates missing users, grants the three database roles and checks each service password before storing it in GitHub. Use an ODBC-based `sqlcmd` with encryption enabled, such as the one under `/opt/mssql-tools18/bin` in the SQL Server container. The administrative password is entered locally at a hidden prompt.

```bash
host="$prefix-sql.database.windows.net"
admin=$(az sql server show -g "$group" -n "$prefix-sql" --query administratorLogin -o tsv)
read -rsp 'SQL administrator password: ' SQLCMDPASSWORD; echo
export SQLCMDPASSWORD
for svc in intel book; do
    database="$prefix-$svc-db"
    read -rsp "$svc service password (existing, or new for first setup): " pw; echo
    hex=$(printf '%s' "$pw" | iconv -f UTF-8 -t UTF-16LE | od -An -v -tx1 | tr -d ' \n')
    sqlcmd -S "$host" -d "$database" -U "$admin" -N -b <<SQL
IF USER_ID(N'$svc') IS NULL
BEGIN
    DECLARE @p NVARCHAR(MAX) = CONVERT(NVARCHAR(MAX), 0x$hex);
    IF DATALENGTH(@p) > 256 THROW 50000, 'Password too long', 1;
    DECLARE @cmd NVARCHAR(MAX) = N'CREATE USER [$svc] WITH PASSWORD = ' + QUOTENAME(@p, '''');
    EXEC (@cmd);
END;
ALTER ROLE db_ddladmin ADD MEMBER [$svc];
ALTER ROLE db_datareader ADD MEMBER [$svc];
ALTER ROLE db_datawriter ADD MEMBER [$svc];
SQL
    SQLCMDPASSWORD="$pw" sqlcmd -S "$host" -d "$database" -U "$svc" -N -b \
        -Q "SELECT DB_NAME() AS database_name, USER_NAME() AS service_user"
    secret_name=$(printf '%s_DB_PASSWORD' "$svc" | tr '[:lower:]' '[:upper:]')
    printf '%s' "$pw" | gh secret set "$secret_name" --repo "$repo"
done
unset SQLCMDPASSWORD pw hex
# Run after the last direct local SQL check:
az sql server firewall-rule delete -g "$group" -s "$prefix-sql" -n AllowHome
```

### GitHub identity and permissions

```bash
az identity create -g "$group" -n "$prefix-github" -l "$region" -o none
principal=$(az identity show -g "$group" -n "$prefix-github" --query principalId -o tsv)
client=$(az identity show -g "$group" -n "$prefix-github" --query clientId -o tsv)
az role assignment create --assignee-object-id "$principal" --assignee-principal-type ServicePrincipal \
    --role Contributor --scope "$scope" -o none
storage_id=$(az storage account show -g "$group" -n "$storage" --query id -o tsv)
az role assignment create --assignee-object-id "$principal" --assignee-principal-type ServicePrincipal \
    --role 'Storage Blob Data Contributor' --scope "$storage_id" -o none

owner_id=$(gh api "repos/$repo" --jq .owner.id)
repo_id=$(gh api "repos/$repo" --jq .id)
for form in names ids; do
    subject="repo:${repo}:ref:refs/heads/main"
    if [[ $form == ids ]]; then
        subject="repo:${repo%/*}@$owner_id/${repo#*/}@$repo_id:ref:refs/heads/main"
    fi
    az identity federated-credential create -g "$group" --identity-name "$prefix-github" \
        -n "github-main-$form" --issuer https://token.actions.githubusercontent.com \
        --subject "$subject" --audiences api://AzureADTokenExchange -o none
done
printf '%s' "$client" | gh secret set AZURE_CLIENT_ID --repo "$repo"
az account show --query tenantId -o tsv | gh secret set AZURE_TENANT_ID --repo "$repo"
az account show --query id -o tsv | gh secret set AZURE_SUBSCRIPTION_ID --repo "$repo"
gh secret set ADMIN_TOKEN --repo "$repo"
gh variable set PREFIX --body "$prefix" --repo "$repo"
gh variable set RESOURCE_GROUP --body "$group" --repo "$repo"
gh variable set UI_STORAGE --body "$storage" --repo "$repo"
for professor in amartini@faculty.ie.edu bserra@faculty.ie.edu; do
    az role assignment create --assignee "$professor" --role Reader --scope "$scope" -o none
done
```

### Deployment and verification

On a push to `main`, [`cd.yml`](.github/workflows/cd.yml) calls CI first. After CI passes, [`azure-release.yml`](.github/workflows/azure-release.yml) publishes both Linux amd64 images to GHCR with the commit SHA and signs into Azure using the repository's federated identity. [`deploy-azure.sh`](scripts/deploy-azure.sh) updates both Container Apps with the new images and secret references, checks that `/health` reports the same SHA on both APIs, then uploads the static UI and its generated `ui/config.js`.

The [migration 001 deployment](https://github.com/javocruz/DevopsAssignment/actions/runs/46317440734) produced four settled fixture bets. After the [migration 002 deployment](https://github.com/javocruz/DevopsAssignment/actions/runs/46318480970), all four kept the same IDs, market and estimate references, results, P&L, and settlement times. Book's `/portfolio` returned `strategy: edge_v1` on all four, and the startup log confirmed `002_add_bet_strategy.sql` ran. See the [Assignment 2 report](docs/Edgebook%20Assignment%202%20Report.pdf) and [migration evidence](docs/evidence/).

## Configuration

Each service reads its own environment variables. `system.yaml` lists every one with its default, and marks secrets with `secret: true`. Secrets have no default and never go in the repo. Locally they come from `.env` (gitignored). On Azure they come from GitHub secrets and Container Apps secret references.

| Service | Variables |
|---|---|
| Both | `PORT`, `DATABASE_URL` (no password), `DB_PASSWORD`, `LOG_LEVEL`, `ADMIN_TOKEN`, `CORS_ORIGINS`, `GIT_SHA` |
| Intel | `MARKET_SOURCE`, `POLYMARKET_LIMIT`, `NEWS_SOURCE`, `THENEWSAPI_TOKEN`, `NEWS_ARTICLES`, `NEWS_MAX_CALLS_PER_RUN`, `DECIDER`, `TYPESAFE_API_KEY`, `TYPESAFE_BASE_URL`, `JEV_MODEL`, `HTTP_TIMEOUT`, `ESTIMATE_BATCH_LIMIT` |
| Book | `INTEL_URL`, `INTEL_TIMEOUT_S`, `EDGE_THRESHOLD`, `MIN_CONFIDENCE`, `MIN_INFO`, `BASE_STAKE`, `MAX_STAKE` |

An empty `ADMIN_TOKEN` leaves POST routes open. With `DECIDER=stub`, `MARKET_SOURCE=fixture` and `NEWS_SOURCE=fixture` (the defaults) nothing calls an outside service.

## Tests and coverage

Tests need a local SQL Server. Start the database container, then run each service on its own:

```bash
docker compose up -d db
export TEST_DATABASE_URL="mssql://sa:<MSSQL_SA_PASSWORD>@localhost:1433/master"
python -m pytest services/intel/tests --cov=intel --cov-fail-under=70
python -m pytest services/book/tests --cov=book --cov-fail-under=70
```

Integration tests create and drop disposable databases in a local SQL Server. CI uses a throwaway SQL Server container, lints and builds both services, and validates `system.yaml` and the two OpenAPI documents. The coverage gate is 70% per service.

The verified `85f319f` deployment ran 56 Intel tests at 92.72% coverage and 35 Book tests at 93.37%. The CD run includes the CI jobs for the same SHA. [Verified run](https://github.com/javocruz/DevopsAssignment/actions/runs/46318480970) · [Run history](https://github.com/javocruz/DevopsAssignment/actions/workflows/cd.yml)

## Structure

- `services/intel/`: markets, price snapshots, news, estimates, `GET /resolutions`. Own database and migrations.
- `services/book/`: paper bets, settlement, scoring. Own database and migrations. `intel_client.py` is the only code that calls Intel, and `intel_cache` holds the last good answer.
- `ui/`: static site served from Azure Storage. It reads both service URLs from `ui/config.js`. Charts are Chart.js 4.5.1 in `ui/vendor/`.
- `db/`: local SQL Server bootstrap. `docker-compose.yml`: db, intel, book, ui for local runs.
- `.github/workflows/`: `ci.yml` (tests), `cd.yml` (on `main`: CI, then release), `azure-release.yml` (build, push, deploy).
- `scripts/`: `deploy-azure.sh` and `export_openapi.py`. `system.yaml` and each service's `openapi.yaml` describe the system.

Diagrams: [architecture](docs/diagrams/architecture.md) and [database schema](docs/diagrams/db-schema.md).

## Project docs

Graded docs stay at the project root. The spec is numbered, so read it in order.

- `README.md`: how to run the app
- `ADR.md`: the architecture decisions, written on the day each one is made
- `AI_USAGE.md`: one entry per AI interaction. The last field of each entry is written by hand
- `AGENTS.md`: instructions for coding agents. `CLAUDE.md` points here
- `docs/context/01-project.md`: pitch, users, scope
- `docs/context/02-assignment-rules.md`: hard constraints
- `docs/context/03-architecture.md`: files, env vars, routes
- `docs/context/04-data-model.md`: tables (now T-SQL, see 08)
- `docs/context/05-logic-spec.md`: strategy, settlement, scoring, Jev questions
- `docs/context/06-commit-plan.md`: what each commit contains
- `docs/context/07-learning-guide.md`: explain-back questions
