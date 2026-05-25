# rhoai-lineage

OpenLineage lineage library for RHOAI pipelines. Provides consistent lineage emission across KFP components, MLflow experiments, and manual SDK usage — all wired to a Marquez backend.

Seeded from the [Waterford ET team's lineage-demo-pipeline](https://github.com/rh-waterford-et/lineage-demo-pipeline), re-namespaced and restructured as a single installable package.

## Install

```bash
# Core (config, emitter, naming, SDK)
pip install git+https://github.com/bgallagher-rh/rhoai-lineage.git

# With MLflow tracking store adapter
pip install "rhoai-lineage[mlflow] @ git+https://github.com/bgallagher-rh/rhoai-lineage.git"

# With KFP context manager
pip install "rhoai-lineage[kfp] @ git+https://github.com/bgallagher-rh/rhoai-lineage.git"

# Everything
pip install "rhoai-lineage[all] @ git+https://github.com/bgallagher-rh/rhoai-lineage.git"
```

For local development:

```bash
git clone https://github.com/bgallagher-rh/rhoai-lineage.git
cd rhoai-lineage
pip install -e ".[all,dev]"
```

## Package structure

```
src/rhoai_lineage/
├── __init__.py          # Package init, version, init()/shutdown() API
├── config.py            # Env-based config (OPENLINEAGE_URL, OPENLINEAGE_NAMESPACE, etc.)
├── emitter.py           # HTTP transport to Marquez
├── naming.py            # DEC-014 dataset URI conventions + normalisation
├── kfp/
│   ├── lineage.py       # kfp_lineage context manager for KFP components
│   └── facets.py        # Parent run facet helpers for KFP
├── mlflow/
│   ├── tracking_store.py   # MLflow tracking store plugin (openlineage+<backend>://)
│   ├── facets.py           # MLflow-specific facet builders
│   ├── dataset_source.py   # URIDatasetSource for mlflow.data
│   └── utils.py            # MLflow → OpenLineage conversion utilities
├── sdk/
│   └── client.py        # OLClient, Dataset, emit_job(), track() (manual emission)
├── adapters/
│   └── base.py          # ToolAdapter ABC
├── core/
│   └── facets.py        # Standard OpenLineage facet builders
└── utils/
    ├── naming.py        # Job naming conventions (tool/context/name)
    └── uri.py           # URI parsing and normalisation
```

## Quick usage

### Naming helpers (DEC-014)

```python
from rhoai_lineage.naming import s3_dataset, milvus_dataset, normalise_namespace

ns, name = s3_dataset("rag-chunks", "chunks/v1")
# ('s3://minio:9000', 'rag-chunks/chunks/v1')

ns, name = milvus_dataset("embeddings", namespace_prefix="rag-ns")
# ('milvus://milvus.rag-ns.svc:19530', 'embeddings')

normalise_namespace("postgresql://host:5432")
# 'postgres://host:5432'
```

### KFP context manager

Inside a `@dsl.component` function body:

```python
from rhoai_lineage.kfp import kfp_lineage

with kfp_lineage("feature_eng", inputs=[ds_in], outputs=[ds_out], url="http://marquez") as run:
    df = pd.read_parquet(ds_in.path)
    # ... transform ...
    df.to_parquet(ds_out.path)
    run.add_output({"namespace": "extra", "name": "side_table"})
```

### MLflow tracking store

Set environment variables and MLflow automatically emits lineage:

```bash
export MLFLOW_TRACKING_URI="openlineage+postgresql://user:pass@localhost/mlflow"
export OPENLINEAGE_URL="http://marquez:5000"
```

```python
import mlflow

with mlflow.start_run():
    mlflow.log_param("lr", 0.01)
    mlflow.log_metric("accuracy", 0.95)
    # Lineage events emitted automatically to Marquez
```

### Manual SDK

```python
from rhoai_lineage.sdk.client import OLClient, Dataset

client = OLClient(url="http://marquez:5000", namespace="my-pipeline")

input_ds = Dataset(source="s3://minio:9000", name="raw-data/customers.csv")
output_ds = Dataset(source="postgres://pg:5432", name="warehouse.features")

# Fire-and-forget
client.emit_job("etl-job", inputs=[input_ds], outputs=[output_ds])

# Or with lifecycle tracking
with client.track("training-job", inputs=[input_ds]) as run:
    # ... do work ...
    run.add_output(output_ds)
```

### Configuration

All modules read from environment variables:

| Variable | Description | Default |
|---|---|---|
| `OPENLINEAGE_URL` | Marquez/OpenLineage backend URL | *(required for emission)* |
| `OPENLINEAGE_NAMESPACE` | Default job namespace | `default` |
| `OPENLINEAGE_API_KEY` | API key for authenticated backends | |
| `OPENLINEAGE_ENABLED` | Master switch (`true`/`false`) | `true` |
| `OPENLINEAGE_EMIT_ON_START` | Emit START events | `true` |
| `OPENLINEAGE_EMIT_ON_END` | Emit COMPLETE/FAIL events | `true` |

## Attribution

This package is derived from the [Waterford ET team's lineage-demo-pipeline](https://github.com/rh-waterford-et/lineage-demo-pipeline), specifically:

- `openlineage-oai` — KFP adapter, MLflow tracking store, config, emitter, facets
- `openlineage-sdk` — Manual emission client (`OLClient`, `Dataset`)

Re-namespaced from `openlineage_oai` / `openlineage_sdk` to `rhoai_lineage` and merged into a single package with optional extras.
