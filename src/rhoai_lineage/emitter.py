"""
Core OpenLineage event emitter.

Handles construction and HTTP transmission of OpenLineage events.
Tool-agnostic -- adapters use this to emit events.

Non-blocking: emission failures log warnings but don't raise exceptions,
ensuring lineage issues never break ML training.
"""

import uuid
import warnings
from datetime import datetime, timezone
from typing import Any, Optional

import requests

from rhoai_lineage.config import OpenLineageConfig

RUN_EVENT_SCHEMA = "https://openlineage.io/spec/2-0-0/OpenLineage.json#/definitions/RunEvent"
DATASET_EVENT_SCHEMA = (
    "https://openlineage.io/spec/2-0-0/OpenLineage.json#/definitions/DatasetEvent"
)


class OpenLineageEmitter:
    """Core emitter for OpenLineage events."""

    def __init__(self, config: Optional[OpenLineageConfig] = None):
        self.config = config or OpenLineageConfig.from_env()

    @property
    def is_enabled(self) -> bool:
        return self.config.is_valid()

    # -- RunEvent methods --

    def emit_run_event(
        self,
        event_type: str,
        run_id: str,
        job_name: str,
        job_namespace: Optional[str] = None,
        inputs: Optional[list[dict[str, Any]]] = None,
        outputs: Optional[list[dict[str, Any]]] = None,
        run_facets: Optional[dict[str, Any]] = None,
        job_facets: Optional[dict[str, Any]] = None,
    ) -> bool:
        if not self.is_enabled:
            return False

        event = self._build_run_event(
            event_type=event_type,
            run_id=run_id,
            job_name=job_name,
            job_namespace=job_namespace or self.config.namespace,
            inputs=inputs or [],
            outputs=outputs or [],
            run_facets=run_facets or {},
            job_facets=job_facets or {},
        )

        return self._send_event(event)

    def emit_start(
        self,
        run_id: str,
        job_name: str,
        job_namespace: Optional[str] = None,
        inputs: Optional[list[dict[str, Any]]] = None,
        outputs: Optional[list[dict[str, Any]]] = None,
        run_facets: Optional[dict[str, Any]] = None,
        job_facets: Optional[dict[str, Any]] = None,
    ) -> bool:
        if not self.config.emit_on_start:
            return False

        return self.emit_run_event(
            event_type="START",
            run_id=run_id,
            job_name=job_name,
            job_namespace=job_namespace,
            inputs=inputs,
            outputs=outputs,
            run_facets=run_facets,
            job_facets=job_facets,
        )

    def emit_complete(
        self,
        run_id: str,
        job_name: str,
        job_namespace: Optional[str] = None,
        inputs: Optional[list[dict[str, Any]]] = None,
        outputs: Optional[list[dict[str, Any]]] = None,
        run_facets: Optional[dict[str, Any]] = None,
        job_facets: Optional[dict[str, Any]] = None,
    ) -> bool:
        if not self.config.emit_on_end:
            return False

        return self.emit_run_event(
            event_type="COMPLETE",
            run_id=run_id,
            job_name=job_name,
            job_namespace=job_namespace,
            inputs=inputs,
            outputs=outputs,
            run_facets=run_facets,
            job_facets=job_facets,
        )

    def emit_fail(
        self,
        run_id: str,
        job_name: str,
        error_message: str,
        stack_trace: Optional[str] = None,
        job_namespace: Optional[str] = None,
        inputs: Optional[list[dict[str, Any]]] = None,
        outputs: Optional[list[dict[str, Any]]] = None,
        run_facets: Optional[dict[str, Any]] = None,
        job_facets: Optional[dict[str, Any]] = None,
    ) -> bool:
        if not self.config.emit_on_end:
            return False

        from rhoai_lineage.core.facets import create_error_facet

        facets = run_facets.copy() if run_facets else {}
        facets["errorMessage"] = create_error_facet(
            message=error_message,
            stack_trace=stack_trace,
            producer=self.config.producer,
        )

        return self.emit_run_event(
            event_type="FAIL",
            run_id=run_id,
            job_name=job_name,
            job_namespace=job_namespace,
            inputs=inputs,
            outputs=outputs,
            run_facets=facets,
            job_facets=job_facets,
        )

    # -- DatasetEvent methods --

    def emit_dataset_event(
        self,
        event_type: str,
        dataset_name: str,
        dataset_namespace: str,
        facets: Optional[dict[str, Any]] = None,
    ) -> bool:
        if not self.is_enabled:
            return False

        event = self._build_dataset_event(
            event_type=event_type,
            name=dataset_name,
            namespace=dataset_namespace,
            facets=facets or {},
        )

        return self._send_event(event)

    def emit_create_dataset(
        self,
        name: str,
        namespace: str,
        schema_fields: Optional[list[dict[str, str]]] = None,
        description: Optional[str] = None,
        facets: Optional[dict[str, Any]] = None,
    ) -> bool:
        from rhoai_lineage.core.facets import (
            create_documentation_facet,
            create_schema_facet,
        )

        dataset_facets = facets.copy() if facets else {}

        if schema_fields:
            dataset_facets["schema"] = create_schema_facet(
                schema_fields, producer=self.config.producer
            )

        if description:
            dataset_facets["documentation"] = create_documentation_facet(
                description, producer=self.config.producer
            )

        return self.emit_dataset_event(
            event_type="CREATE",
            dataset_name=name,
            dataset_namespace=namespace,
            facets=dataset_facets,
        )

    # -- Event building --

    def _build_run_event(
        self,
        event_type: str,
        run_id: str,
        job_name: str,
        job_namespace: str,
        inputs: list[dict[str, Any]],
        outputs: list[dict[str, Any]],
        run_facets: dict[str, Any],
        job_facets: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "eventType": event_type,
            "eventTime": datetime.now(timezone.utc).isoformat(),
            "producer": self.config.producer,
            "schemaURL": RUN_EVENT_SCHEMA,
            "job": {
                "namespace": job_namespace,
                "name": job_name,
                "facets": job_facets,
            },
            "run": {
                "runId": run_id,
                "facets": run_facets,
            },
            "inputs": inputs,
            "outputs": outputs,
        }

    def _build_dataset_event(
        self,
        event_type: str,
        name: str,
        namespace: str,
        facets: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "eventType": event_type,
            "eventTime": datetime.now(timezone.utc).isoformat(),
            "producer": self.config.producer,
            "schemaURL": DATASET_EVENT_SCHEMA,
            "dataset": {
                "namespace": namespace,
                "name": name,
                "facets": facets,
            },
        }

    # -- HTTP transport --

    def _send_event(self, event: dict[str, Any]) -> bool:
        try:
            headers = {"Content-Type": "application/json"}

            if self.config.api_key:
                headers["Authorization"] = f"Bearer {self.config.api_key}"

            response = requests.post(
                self.config.lineage_url,
                json=event,
                headers=headers,
                timeout=self.config.timeout_seconds,
            )

            if response.status_code in (200, 201):
                return True
            else:
                warnings.warn(
                    f"OpenLineage event rejected: HTTP {response.status_code} - {response.text}",
                    stacklevel=2,
                )
                return False

        except requests.exceptions.Timeout:
            warnings.warn(
                f"OpenLineage event timed out ({self.config.timeout_seconds}s)",
                stacklevel=2,
            )
            return False

        except requests.exceptions.ConnectionError:
            warnings.warn(
                f"OpenLineage backend not reachable at {self.config.lineage_url}",
                stacklevel=2,
            )
            return False

        except Exception as e:
            warnings.warn(
                f"Failed to send OpenLineage event: {e}",
                stacklevel=2,
            )
            return False


def generate_run_id() -> str:
    return str(uuid.uuid4())
