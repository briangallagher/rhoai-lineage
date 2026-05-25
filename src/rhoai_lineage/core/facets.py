"""
OpenLineage facets for enriching events with metadata.

Standard Facets (from OpenLineage spec):
- SchemaDatasetFacet
- DocumentationDatasetFacet
- DocumentationJobFacet
- ErrorMessageRunFacet
- JobTypeJobFacet

Custom Facets:
- Defined in adapter-specific facets.py modules
"""

from typing import Any, Optional

SCHEMA_BASE = "https://openlineage.io/spec/facets/1-0-0"
OPENLINEAGE_SPEC = "https://openlineage.io/spec/2-0-0/OpenLineage.json"

DEFAULT_PRODUCER = "https://github.com/rhoai-lineage"


def create_schema_facet(
    fields: list[dict[str, str]],
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    return {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/SchemaDatasetFacet.json",
        "fields": fields,
    }


def create_documentation_facet(
    description: str,
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    return {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/DocumentationDatasetFacet.json",
        "description": description,
    }


def create_job_documentation_facet(
    description: str,
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    return {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/DocumentationJobFacet.json",
        "description": description,
    }


def create_job_type_facet(
    job_type: str,
    integration: str = "OPENLINEAGE_ML",
    processing_type: str = "BATCH",
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    return {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/JobTypeJobFacet.json",
        "jobType": job_type,
        "integration": integration,
        "processingType": processing_type,
    }


def create_source_code_location_facet(
    url: str,
    path: str = "",
    repo_type: str = "git",
    version: str = "",
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    facet = {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/SourceCodeLocationJobFacet.json",
        "type": repo_type,
        "url": url,
    }
    if path:
        facet["path"] = path
    if version:
        facet["version"] = version
    return facet


def create_error_facet(
    message: str,
    stack_trace: Optional[str] = None,
    programming_language: str = "python",
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    facet = {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/ErrorMessageRunFacet.json",
        "message": message,
        "programmingLanguage": programming_language,
    }
    if stack_trace:
        facet["stackTrace"] = stack_trace
    return facet


def create_external_query_facet(
    source: str,
    query: str,
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    return {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/ExternalQueryRunFacet.json",
        "externalQueryId": "",
        "source": source,
        "query": query,
    }


def create_parent_run_facet(
    run_id: str,
    job_name: str,
    job_namespace: str,
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    return {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/ParentRunFacet.json",
        "run": {
            "runId": run_id,
        },
        "job": {
            "namespace": job_namespace,
            "name": job_name,
        },
    }


def create_nominal_time_facet(
    nominal_start_time: str,
    nominal_end_time: Optional[str] = None,
    producer: str = DEFAULT_PRODUCER,
) -> dict[str, Any]:
    facet = {
        "_producer": producer,
        "_schemaURL": f"{SCHEMA_BASE}/NominalTimeRunFacet.json",
        "nominalStartTime": nominal_start_time,
    }
    if nominal_end_time:
        facet["nominalEndTime"] = nominal_end_time
    return facet


def build_input_dataset(
    namespace: str,
    name: str,
    facets: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    return {
        "namespace": namespace,
        "name": name,
        "facets": facets or {},
    }


def build_output_dataset(
    namespace: str,
    name: str,
    facets: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    return {
        "namespace": namespace,
        "name": name,
        "facets": facets or {},
    }
