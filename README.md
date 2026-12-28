# Migraine Medication Data Pipeline

An end-to-end data engineering project on the medicines authorised in Spain for
migraine: extraction and cleaning, exploratory analysis, transformation,
loading into MySQL, orchestration and visualisation.

## Why this project

- More than 5 million people in Spain suffer from migraine
- Only about 17% use the right medication for their attacks

(Source: Spanish Society of Neurology)

The treatments exist, but what you need to compare them (formats, prices, how
they're taken and safety information) is scattered across public sources. This
project brings it all together in one validated dataset you can query.

This project could be useful to pharmacies and pharmaceutical laboratories too:
they need the same comparison, of what is on the market, at what price and how it
is presented.

## Tableau dashboards

Two Tableau dashboards read the MySQL views. One shows the full dataset and can be
filtered, for example to generics only; the other shows a single medicine, and
the selector changes which one. The selector also carries the map, which places
the laboratories and highlights the medicine you pick.

![The map](imgs/tableau-map.png)

*The selector: pick a medicine, see where its laboratory is on the map and open
its dashboard or the full-dataset one.*

<img src="imgs/tableau-full-dataset.png" width="75%" alt="Full-dataset dashboard">

*The full-dataset dashboard, filterable by form or generic status: generic versus
brand, medicines per pharmaceutical form, K-Means groups and the average density
of the technical sheet.*

<img src="imgs/tableau-medicine.png" width="75%" alt="Medicine dashboard">

*The medicine dashboard, with the selector to change medicine: its data next to
its price rank within its form, information density, components, VAT and saving
rate.*

## The pipeline

![Pipeline](imgs/pipeline-diagram.png)

*From a public medicines source to a queryable dataset, and the money questions
it can answer.*

### 1. Source and extraction: AEMPS CIMA

CIMA (AEMPS) publishes the catalogue and the technical sheets; the API and the
scraping bring them in, cut down to the useful fields and joined with the
Ministry prices.

### 2. EDA

Exploratory notebooks profile the extracted data before any model:
distributions, dates, routes of administration.

### 3. AI: the clustering step

K-Means groups the medicines into 5 clusters from their encoded features.

### 4. Database: transformation and loading

Cleaned and validated rows go into MySQL, with the insert rolled back if the
counts do not match.

### 5. Analysis and visualisation

KPI views in MySQL, the Tableau dashboards and the cluster plots.

### 6. Money impact

Price and VAT, ranking by pharmaceutical form, and the generic-versus-brand
saving rate.

The whole pipeline can run in Docker, with a cron job that starts it once a day,
although Docker is not required. Every step is written to `logs/run.log`.

## How to run

### Requirements

- Docker Desktop (or Docker Engine) with Docker Compose.
- To run the project outside Docker: Python 3.14 and [uv](https://docs.astral.sh/uv/).

### Configuration

From the repository root, create a `.env` file (it is listed in `.gitignore`)
with the MySQL credentials:

```dotenv
SQL_USER=root
SQL_PASSWORD=pick-a-password
```

Compose uses `SQL_PASSWORD` to initialise the root password of the MySQL
container. The application connects to the `db` service and to the
`MUIAAp_2026` database, so `SQL_USER` has to be `root` with the current setup.

### Start everything with Docker

```bash
docker compose up --build -d
```

Compose builds the application image, starts MySQL, waits for its health check
and then starts the application container, which launches cron. The pipeline
runs once a day at midnight.

Use `--build` the first time, or after changing dependencies or source files.

### Useful commands

```bash
# Service status
docker compose ps

# Follow the container logs
docker compose logs -f

# Follow the pipeline log (also written to the host)
tail -f logs/run.log

# Stop the containers; MySQL data is kept
docker compose down
```

MySQL data persists in the `mysql_data` volume and is reachable from the host at
`127.0.0.1:3307`. The `data/`, `images/`, `models/` and `logs/` directories are
shared between the container and the host, so generated files can be inspected
from the project.

### Run the pipeline manually

With the services up, run the whole flow inside the container:

```bash
docker compose exec app uv run --no-sync python src/proyecto_ingenieria_dato/LosCaballas_migraña.py
```

The scheduled run may happen at the same time; check `logs/run.log` first. Each
run appends rows to the table instead of replacing them, so the table grows by
one copy of the catalogue per run.

### Run a single stage

```bash
# Extraction
docker compose exec app uv run --no-sync python -m proyecto_ingenieria_dato.extract.orquestador

# Transformation
docker compose exec app uv run --no-sync python -m proyecto_ingenieria_dato.transform.orquestador

# Loading into MySQL and KPI views
docker compose exec app uv run --no-sync python -m proyecto_ingenieria_dato.load.orquestador
```

Each stage depends on the files written by the previous one. To run only the
transformation or the loading, make sure its input already exists in `data/`
and that MySQL is running.

### Local development and notebooks

```bash
uv sync
```

The notebooks are in `Notebooks/` and open from VS Code with the virtual
environment created by uv. For the full pipeline, Docker is recommended: the
database configuration points to the Compose service name `db`.

## Technical details

### Libraries

| Library | Used for |
| --- | --- |
| `requests` | Calls to the CIMA API, the technical sheets and the Ministry CSV |
| `beautifulsoup4` | Parsing the HTML technical sheets |
| `pandas`, `numpy` | Tabular processing through every stage |
| `pydantic` | Row-level validation contract for the transformed dataset |
| `scikit-learn` | One-hot encoding, K-Means, PCA, silhouette score |
| `matplotlib`, `seaborn` | Plots written to `images/` |
| `joblib` | Saving the fitted model |
| `mysql.connector` | Loading into MySQL and running the KPI queries |
| `dotenv` | Reading the database credentials from `.env` |

## Project structure

```
.
├── Notebooks/                  EDA, user-story notebooks and plots
├── imgs/                       Pipeline diagram and Tableau screenshots
├── src/proyecto_ingenieria_dato/
│   ├── LosCaballas_migraña.py  Pipeline entry point
│   ├── extract/                API extraction, scraping and enrichment
│   ├── transform/              Cleaning, validation contract and clustering
│   └── load/                   MySQL loading, KPI SQL and runner
├── cron_pipeline               Daily cron definition for the container
├── dump_env.sh                 Exports the environment for cron, then starts it
├── docker-compose.yml          Application and MySQL services
├── Dockerfile                  Python 3.14 image with uv and cron
└── pyproject.toml              Dependencies, managed with uv
```
