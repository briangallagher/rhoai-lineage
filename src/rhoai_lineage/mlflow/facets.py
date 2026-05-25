"""
MLflow-specific OpenLineage facets.

Custom facets for MLflow metadata that extends standard OpenLineage facets:
- MLflowRunFacet: MLflow run metadata
- MLflowDatasetFacet: MLflow dataset input metadata
- MLflowModelFacet: MLflow model output metadata
"""

from typing import Any, Optional

from rhoai_lineage.core.facets import SCHEMA_BASE

MLFLOW_PRODUCER = "https://github.com/rhoai-lineage/mlflow-adapter"


def create_mlflow_run_facet(
    run_id: str,
    experiment_id: str,
    experiment_name: str = "",
    run_name: str = "",
    user_id: str = "",
    lifecycle_stage: str = "active",
    params: Optional[dict[str, str]] = None,
    metrics: Optional[dict[str, float]] = None,
    tags: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """Create an MLflowRunFacet for run metadata."""
    return {
        "_producer": MLFLOW_PRODUCER,
        "_schemaURL": f"{SCHEMA_BASE}/MLflowRunFacet.json",
        "runId": run_id,
        "experimentId": experiment_id,
        "experimentName": experiment_name,
        "runName": run_name,
        "userId": user_id,
        "lifecycleStage": lifecycle_stage,
        "params": params or {},
        "metrics": metrics or {},
        "tags": tags or {},
    }


def create_mlflow_dataset_facet(
    name: str,
    source: str,
    source_type: str = "unknown",
    digest: str = "",
    context: str = "training",
    profile: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Create an MLflowDatasetFacet for input dataset metadata."""
    return {
        "_producer": MLFLOW_PRODUCER,
        "_schemaURL": f"{SCHEMA_BASE}/MLflowDatasetFacet.json",
        "name": name,
        "source": source,
        "sourceType": source_type,
        "digest": digest,
        "context": context,
        "profile": profile or {},
    }


def create_mlflow_model_facet(
    artifact_path: str,
    run_id: str,
    flavors: Optional[list[str]] = None,
    model_uuid: str = "",
    signature_inputs: str = "",
    signature_outputs: str = "",
    registered_model_name: Optional[str] = None,
    registered_model_version: Optional[str] = None,
) -> dict[str, Any]:
    """Create an MLflowModelFacet for model output metadata."""
    facet = {
        "_producer": MLFLOW_PRODUCER,
        "_schemaURL": f"{SCHEMA_BASE}/MLflowModelFacet.json",
        "artifactPath": artifact_path,
        "runId": run_id,
        "flavors": flavors or [],
        "modelUuid": model_uuid,
    }

    if signature_inputs:
        facet["signatureInputs"] = signature_inputs
    if signature_outputs:
        facet["signatureOutputs"] = signature_outputs
    if registered_model_name:
        facet["registeredModelName"] = registered_model_name
    if registered_model_version:
        facet["registeredModelVersion"] = registered_model_version

    return facet


def filter_system_tags(tags: dict[str, str]) -> dict[str, str]:
    """Filter out MLflow system tags (mlflow.*) from user tags."""
    if not tags:
        return {}

    return {key: value for key, value in tags.items() if not key.startswith("mlflow.")}
