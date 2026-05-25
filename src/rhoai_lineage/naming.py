"""OpenLineage dataset naming conventions for RHOAI.

Enforces consistent namespace:name patterns so the Marquez graph
connects correctly across components. Never construct dataset strings
by hand -- use these helpers.

Based on DEC-014 from data-strategy-poc v1, plus normalisation fixes
from the Waterford ET team's lessons learned.
"""


def s3_dataset(
    bucket: str,
    path: str,
    host: str = "minio",
    port: int = 9000,
) -> tuple[str, str]:
    """S3/MinIO dataset identity.

    Returns:
        (namespace, name) tuple for an S3/MinIO dataset.
    """
    namespace = f"s3://{host}:{port}"
    name = f"{bucket}/{path}"
    return namespace, name


def milvus_dataset(
    collection: str,
    host: str = "milvus",
    port: int = 19530,
    namespace_prefix: str = "",
) -> tuple[str, str]:
    """Milvus collection dataset identity.

    Returns:
        (namespace, name) tuple for a Milvus collection.
    """
    if namespace_prefix:
        ns = f"milvus://{host}.{namespace_prefix}.svc:{port}"
    else:
        ns = f"milvus://{host}:{port}"
    return ns, collection


def feast_dataset(
    feature_view: str,
    host: str = "feast",
    port: int = 6566,
    project: str = "",
) -> tuple[str, str]:
    """Feast feature view dataset identity.

    Returns:
        (namespace, name) tuple for a Feast feature view.
    """
    namespace = f"feast://{host}:{port}"
    name = f"{project}/{feature_view}" if project else feature_view
    return namespace, name


def mlflow_dataset(
    model_name: str,
    host: str = "mlflow",
    port: int = 5000,
    stage: str = "",
) -> tuple[str, str]:
    """MLflow model registry dataset identity.

    Returns:
        (namespace, name) tuple for an MLflow registered model.
    """
    namespace = f"mlflow://{host}:{port}"
    name = f"{model_name}@{stage}" if stage else model_name
    return namespace, name


def postgres_dataset(
    table: str,
    database: str = "",
    host: str = "localhost",
    port: int = 5432,
) -> tuple[str, str]:
    """PostgreSQL table dataset identity.

    Uses ``postgres://`` (not ``postgresql://``) per Marquez convention.

    Returns:
        (namespace, name) tuple for a PostgreSQL table.
    """
    namespace = f"postgres://{host}:{port}"
    name = f"{database}.{table}" if database else table
    return namespace, name


def normalise_namespace(uri: str) -> str:
    """Normalise dataset namespace URIs.

    Fixes common inconsistencies that break Marquez graph linking:
    - postgresql:// -> postgres:// (Marquez convention)
    - s3a:// -> s3:// (Spark vs standard)
    """
    if uri.startswith("postgresql://"):
        uri = "postgres://" + uri[len("postgresql://"):]
    if uri.startswith("s3a://"):
        uri = "s3://" + uri[len("s3a://"):]
    return uri
