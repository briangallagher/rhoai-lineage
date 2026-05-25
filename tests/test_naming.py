"""Tests for rhoai_lineage.naming -- DEC-014 dataset naming conventions."""

from rhoai_lineage.naming import (
    feast_dataset,
    mlflow_dataset,
    milvus_dataset,
    normalise_namespace,
    postgres_dataset,
    s3_dataset,
)


class TestS3Dataset:
    def test_default_minio(self):
        ns, name = s3_dataset("rag-chunks", "chunks/v1")
        assert ns == "s3://minio:9000"
        assert name == "rag-chunks/chunks/v1"

    def test_custom_host_port(self):
        ns, name = s3_dataset("bucket", "data.parquet", host="s3.aws.com", port=443)
        assert ns == "s3://s3.aws.com:443"
        assert name == "bucket/data.parquet"


class TestMilvusDataset:
    def test_default(self):
        ns, name = milvus_dataset("embeddings")
        assert ns == "milvus://milvus:19530"
        assert name == "embeddings"

    def test_with_namespace_prefix(self):
        ns, name = milvus_dataset("embeddings", namespace_prefix="rag-ns")
        assert ns == "milvus://milvus.rag-ns.svc:19530"
        assert name == "embeddings"


class TestFeastDataset:
    def test_default(self):
        ns, name = feast_dataset("customer_features")
        assert ns == "feast://feast:6566"
        assert name == "customer_features"

    def test_with_project(self):
        ns, name = feast_dataset("customer_features", project="churn")
        assert ns == "feast://feast:6566"
        assert name == "churn/customer_features"


class TestMlflowDataset:
    def test_default(self):
        ns, name = mlflow_dataset("churn-model")
        assert ns == "mlflow://mlflow:5000"
        assert name == "churn-model"

    def test_with_stage(self):
        ns, name = mlflow_dataset("churn-model", stage="Production")
        assert ns == "mlflow://mlflow:5000"
        assert name == "churn-model@Production"


class TestPostgresDataset:
    def test_default(self):
        ns, name = postgres_dataset("customers")
        assert ns == "postgres://localhost:5432"
        assert name == "customers"

    def test_with_database(self):
        ns, name = postgres_dataset("customers", database="warehouse", host="pg.svc", port=5432)
        assert ns == "postgres://pg.svc:5432"
        assert name == "warehouse.customers"


class TestNormaliseNamespace:
    def test_postgresql_to_postgres(self):
        assert normalise_namespace("postgresql://host:5432") == "postgres://host:5432"

    def test_s3a_to_s3(self):
        assert normalise_namespace("s3a://bucket/path") == "s3://bucket/path"

    def test_already_normalised(self):
        assert normalise_namespace("postgres://host:5432") == "postgres://host:5432"
        assert normalise_namespace("s3://bucket/path") == "s3://bucket/path"

    def test_unrelated_scheme_unchanged(self):
        assert normalise_namespace("milvus://host:19530") == "milvus://host:19530"
