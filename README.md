# Budgify

A professional, extensible command-line tool for importing, categorizing, and exporting credit-card transactions into a unified monthly ledger or Google Sheets workbook.

## Overview

**Budgify** centralizes financial data across multiple banks and formats. It enables:

- **Seamless imports** from different banks (e.g., Amex, Canadian Tire, TD Visa, Home Trust).
- **Keyword-driven categorization** (restaurants, groceries, fun, fuel, etc.).
- **Flexible exports**:
  - **CSV** by default (one master `Budget<Year>.csv`, sorted oldest→newest).
  - **Google Sheets**: a single yearly workbook with per‑month tabs, an `AllData` tab, and a `Summary` pivot.
- **Plugin-based design** for easy addition of new banks and output formats.

## Architecture

### Loader Interface

`transaction_tracker/loaders/base.py`

```python
class BaseLoader(ABC):
    def load(self, file_path: str, include_payments: bool = False) -> Iterator[Transaction]:
        """
        Parse a statement file and yield Transaction objects.
        By default, payment transactions are excluded.
        """
```

- Implement one loader per bank in `transaction_tracker/loaders/`.
- Existing loaders: `AmexLoader`, `CanadianTireLoader`, new: `TDVisaLoader`, `HomeTrustLoader`.
- Each loader handles parsing, cleaning, payment filtering, and validation.

### Output Interface

`transaction_tracker/outputs/base.py`

```python
class BaseOutput(ABC):
    def append(self, transactions: List[Transaction], **kwargs) -> None:
        """
        Persist a list of Transaction objects according to the output's logic.
        """
```

- **CSVOutput** (`csv`): writes to `data/Budget<Year>.csv`, deduped & sorted.
- **SheetsOutput** (`sheets`): writes to a Google Sheets workbook (yearly), with:
  - Monthly tabs (e.g. "May 2025") containing raw data + live pivot.
  - An `AllData` tab de-duplicating all month-tabs with a `month` column.
  - A `Summary` tab aggregating by month & category.
  - Tabs auto‑reordered: Summary, AllData, Jan→Dec.

## Configuration

Create your own `config.yaml` (ignored by Git) based on `examples/config.example.yaml`.
This file configures loaders, outputs, categories, and Google credentials:

```yaml
bank_loaders:
  amex:       "transaction_tracker.loaders.amex.AmexLoader"
  canadiantire: "transaction_tracker.loaders.canadiantire.CanadianTireLoader"
  tdvisa:     "transaction_tracker.loaders.tdvisa.TDVisaLoader"
  hometrust:  "transaction_tracker.loaders.hometrust.HomeTrustLoader"
  wealthsimple: "transaction_tracker.loaders.wealthsimple.WealthsimpleLoader"

output_modules:
  csv:    "transaction_tracker.outputs.csv_output.CSVOutput"
  sheets: "transaction_tracker.outputs.sheets_output.SheetsOutput"
  excel:  "transaction_tracker.outputs.excel_output.ExcelOutput"

# Optional YAML listing any cash or other manual transactions
manual_transactions_file: manual.yaml

# Optional recurring transactions defined inline
recurring_transactions:
  - description: Rent
    merchant: Landlord
    amount: 1500
    cadence: monthly
    start_date: 2025-01-01
    end_date: 2025-12-01

categories:
  restaurants: [...]
  groceries:   [...]
  fun:         []
  fuel:        []
  # etc.

data_dir:     "./data"   # default local output dir for CSV

google:
  service_account_file: "/path/to/service-account.json"
  sheet_folder_id:      "GOOGLE_DRIVE_FOLDER_ID"  # optional
  owner_email:          "your.email@example.com" # for sharing new sheets

```

`config.yaml` and your personal `manual.yaml` are listed in `.gitignore` so they remain local. Copy the templates from `examples/` and modify them as needed.

## Installation

```bash
git clone https://github.com/yourusername/budgify.git
cd budgify
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
# Or use the task runner:
task install
# Optional: if you use SheetsOutput, also:
pip install gspread google-auth google-api-python-client
```

### Packaging

Build a wheel for distribution using the `task` runner:

```bash
task build
```

Install the cross-platform [`task`](https://taskfile.dev) binary if you don't already have it.
The wheel will be placed in `dist/`. Copy it to another machine and install via:

```bash
pip install dist/budgify-<version>-py3-none-any.whl
```

## Usage

### Docker Compose (auto-sync + web UI)

1) Copy the example config and update paths for Docker:

```bash
cp examples/config.example.yaml config.yaml
```

Update `config.yaml` with at least:

```yaml
output_dir: "/data"
db_path: "/data/budgify.db"
```

2) Create a local statements directory and drop statement files there:

```bash
mkdir -p statements
```

3) Start everything:

```bash
docker-compose up --build
```

The sync service polls the `statements/` folder and re-imports whenever files
change. The web UI runs on `http://127.0.0.1:8000`.

Optional overrides (env vars):

- `STATEMENTS_HOST_DIR` (default `./statements`)
- `CONFIG_PATH` (default `./config.yaml`)
- `OUTPUT_FORMAT` (default `csv`)
- `POLL_SECONDS` (default `10`)
- `BUDGIFY_PASSWORD_KEY` (required when password protection is enabled)

Example:

```bash
STATEMENTS_HOST_DIR=/path/to/statements CONFIG_PATH=/path/to/config.yaml docker-compose up --build
```

Password protection (web UI):

1) Create an encrypted password file:

```bash
python - <<'PY'
from transaction_tracker.web import _encode_password
print(_encode_password("password", "pass"))
PY
```

2) Save the output to `password.txt` (same directory as `docker-compose.yml`).
3) Start the stack with the key:

```bash
BUDGIFY_PASSWORD_KEY="pass" docker-compose up --build
```

The browser will prompt for Basic Auth.

### CSV Export

```bash
# Process all statements in a directory, exclude payments:
budgify --dir ~/Downloads/statements --output csv
# You can optionally specify a different YAML of manual transactions
# budgify --dir ~/Downloads/statements --manual-file my_manual.yaml --output csv
# Save transactions to SQLite as well
# budgify --dir ~/Downloads/statements --output csv --db mydata.db
```

Results:  `data/Budget2025.csv` (for year 2025), deduped and sorted by date.

### Excel Export

```bash
budgify --dir ~/Downloads/statements --output excel
# or combine with a database:
# budgify --dir ~/Downloads/statements --output excel --db mydata.db
```

Generates a local `Budget2025.xlsx` workbook with monthly tabs (sorted from
largest to smallest transaction), an `AllData` tab, a `Summary` sheet that
aggregates totals by month and category without using Excel PivotTables, and a
`Charts` sheet with monthly/category visuals.

### Web Dashboard

```bash
# First store transactions in SQLite
budgify --dir ~/Downloads/statements --output csv --db mydata.db

# Then launch the web UI
budgify-web --db mydata.db --port 8000
```

Open `http://127.0.0.1:8000` to explore interactive dashboards: monthly spend,
category mix, top merchants, and a queryable transaction table driven directly
from the SQLite database.

#### Frontend development

The web dashboard is a Vite React TypeScript app styled with Tailwind CSS and
shadcn-style components. Source files live in `web_src/`; production assets are
built into `transaction_tracker/web_ui/`, which is served by `budgify-web`.

```bash
npm install
npm run lint
npm run typecheck
npm run build
```

Use the shadcn `new-york` style, CSS variables, and the existing zinc/slate
tokens in `web_src/src/index.css`. Keep reusable primitives in
`web_src/src/components/ui/` and dashboard-specific pieces in
`web_src/src/components/dashboard/`.

### Manual Transactions

Any cash purchases or other expenses not present in bank statements can be
listed in a small YAML file. Set `manual_transactions_file` in `config.yaml` or
provide `--manual-file` on the command line. See
`examples/manual.example.yaml` for a template.

Example `manual.yaml`:

```yaml
- date: 2025-05-05
  description: Farmers Market
  merchant: CASH
  amount: 23.50
```

These entries are loaded alongside statement data and deduplicated.

### Recurring Transactions

You can define recurring transactions directly in `config.yaml` under
`recurring_transactions`. Each entry includes the recurring details and either
an `end_date` or a `count` to control how many transactions are generated. If
`end_date` is omitted, it defaults to today.

Example:

```yaml
recurring_transactions:
  - description: Rent
    merchant: Landlord
    amount: 1500
    cadence: monthly   # daily | weekly | monthly
    start_date: 2025-01-01
    end_date: 2025-12-01
  - description: Gym Membership
    merchant: Fitness Club
    amount: 40.00
    cadence: weekly
    start_date: 2025-01-03
    count: 10
```

Recurring entries are expanded into transactions at runtime, merged with manual
and statement transactions, and deduplicated alongside everything else.

### Google Sheets Export

1. Ensure **Sheets API** and **Drive API** are enabled in Google Cloud.
2. Create a **Service Account**, download JSON key, share your Drive folder with it.
3. Add credentials to `config.yaml` under `google:`.

```bash
budgify --dir ~/Downloads/statements --output sheets
```

This will create (or update) a **"Budget 2025"** workbook in your Drive folder, with:

- Monthly tabs ("Jan 2025", ...), each with raw data + pivot.
- An `AllData` tab.
- A `Summary` tab aggregating by month & category.

### AI Report and Assistant

Pass `--ai-report` when running Budgify to send the final list of
transactions to an LLM for analysis.  `transaction_tracker.ai` exposes an
`LLMClient` capable of using multiple providers and composable output layers.
The default `InsightsReport` class is used by the CLI.

The web UI also includes **Ask Budgify**, a conversational finance assistant
backed by the local ledger database. It uses tool calls to answer questions
about transactions, categories, merchants, period comparisons, recurring
charges, top merchants, and unusual spending. The backend exposes:

- `GET /api/assistant/status`
- `POST /api/assistant/query` with JSON body `{"question": "..."}`

Configure the assistant with Cerebras:

```bash
export AI_PROVIDER=cerebras
export AI_API_KEY_FILE=~/api-key
export AI_MODEL=zai-glm-4.7
export AI_BASE_URL=https://api.cerebras.ai/v1
```

`AI_API_KEY` can be used instead of `AI_API_KEY_FILE`. When a key file is used,
Budgify reads it internally, strips surrounding whitespace, and only reports
whether a key is present. It never returns the key from the status endpoint.

Legacy report provider variables are still supported: `HF_API_TOKEN`,
`OPENAI_API_KEY`, `BUDGIFY_LLM_PROVIDER=openai`, and `BUDGIFY_LLM_MODEL`.
These variables can be stored in a `.env` file and loaded with `--env-file
path/to/.env`.

To use a local LLM such as [Ollama](https://github.com/ollama/ollama), set
`BUDGIFY_LLM_PROVIDER=ollama` and optionally `OLLAMA_URL` if your server is not
running on `http://localhost:11434`.

### MCP Server

Budgify exposes a read-only MCP server for Codex and other MCP clients. The
server is optimized for low token use: aggregate tools first, capped raw rows,
compact JSON, cents integers, stable dimension IDs, and no secrets.

```bash
DATABASE_URL=sqlite:///$(pwd)/budgify.db MCP_TRANSPORT=stdio budgify-mcp
```

Environment:

- `MCP_TRANSPORT=stdio|http|sse` (`stdio` default; `http` maps to streamable HTTP)
- `MCP_PORT=8002` for HTTP/SSE
- `MCP_AUTH_TOKEN` reserved for HTTP deployments; do not use secrets in tool args
- `DATABASE_URL=sqlite:////absolute/path/budgify.db` or `BUDGIFY_DB_PATH=/path/db`
- `LOG_LEVEL=info`

Codex MCP config example:

```json
{
  "mcpServers": {
    "budgify": {
      "command": "budgify-mcp",
      "env": {
        "MCP_TRANSPORT": "stdio",
        "DATABASE_URL": "sqlite:////Users/you/path/budgify.db"
      }
    }
  }
}
```

HTTP/SSE examples:

```bash
MCP_TRANSPORT=http MCP_PORT=8002 DATABASE_URL=sqlite:////Users/you/path/budgify.db budgify-mcp
MCP_TRANSPORT=sse MCP_PORT=8002 DATABASE_URL=sqlite:////Users/you/path/budgify.db budgify-mcp
```

Core tools:

- `budgify.health` - server/db readiness.
- `budgify.profile_summary` - date range, counts, currency, no transactions.
- `budgify.spend_summary` - main aggregate by category, merchant, month, week, or account.
- `budgify.find_transactions` - filtered/paged raw rows only when needed.
- `budgify.merchant_summary` - merchant totals and optional tiny sample.
- `budgify.category_summary` - category totals and optional comparison.
- `budgify.compare_periods` - period totals, deltas, top drivers.
- `budgify.top_drivers` - spend-change explanation by category or merchant.
- `budgify.recurring_transactions` - recurring/subscription candidates.
- `budgify.anomalies` - unusual category, merchant, or transaction spend.
- `budgify.search_dimensions` - resolve merchant/category/account names to stable IDs.
- `budgify.query_bundle` - up to 5 safe read subqueries in one roundtrip.
- `budgify.insight_context` - compact context pack for “explain my month” questions.

Resources:

- `budgify://schema`
- `budgify://capabilities`
- `budgify://examples`

Prompts:

- `explain_month`
- `compare_months`
- `find_unusual_spending`
- `merchant_deep_dive`
- `budget_review`

Cost guidance:

- Use `budgify.insight_context` for explanation questions.
- Use `budgify.spend_summary` before merchant/category drilldowns.
- Use `budgify.search_dimensions` to resolve names, then query by IDs.
- Use `budgify.query_bundle` when multiple independent summaries are needed.
- Use `budgify.find_transactions` only for audit/detail checks, with fields and limits.

Legacy tools remain for compatibility:

- `get_categories` – list the canonical Budgify categories.
- `summarize_spend_by_category` – total spending grouped by category.
- `summarize_spend_by_period` – totals grouped by month, quarter, or year.
- `summarize_spend_by_merchant` – totals grouped by merchant.
- `list_unique_merchants` – merchants encountered with their categories.

## Extending

### Add a new bank loader

1. Create a subclass of `BaseLoader` in `transaction_tracker/loaders/YourBank.py`.
2. Implement `load(self, file_path, include_payments=False)` to yield `Transaction`.
3. Register it in `config.yaml` under `bank_loaders`.
4. For Wealthsimple credit card CSVs, Budgify also recognizes raw exports named like `credit-card-statement-transactions-2026-05-01.csv` and normalized files named like `ws-05-2026.csv`. Transaction history exports named `ws-ytd.csv` (or a filename containing `wealthsimple`) use the same importer. The history export uses `transaction_type` and `merchant` instead of `type` and `details`, and its cash-flow amounts are converted to Budgify’s expense-positive convention. Status and other extra columns are ignored.

### Add a new output format

1. Create a subclass of `BaseOutput` in `transaction_tracker/outputs/your_output.py`.
2. Implement `append(self, transactions, **kwargs)`.
3. Register it under `output_modules` in `config.yaml`.

## Contributing

1. Fork the repository.
2. Write your code and tests.
3. Update documentation.
4. Submit a pull request.

## Testing

Budgify's tests require `pytest` and `PyYAML`. Install dependencies from `requirements.txt` and run:

```bash
pip install -r requirements.txt
pytest -q
```

Alternatively use the task runner which installs dependencies first:

```bash
task test
```

Google Sheets APIs are mocked, so the test suite runs offline.

## License

Released under the [MIT License](LICENSE).
