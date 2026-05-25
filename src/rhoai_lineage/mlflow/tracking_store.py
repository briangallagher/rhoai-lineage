"""
OpenLineage Tracking Store Wrapper for MLflow.

Wraps a real MLflow tracking store and intercepts all tracking operations
to emit OpenLineage events while delegating to the real store.

URI Format:
    openlineage+<backend>://<connection-string>?openlineage_url=<url>

Examples:
    openlineage+postgresql://user:pass@localhost:5432/mlflow
    openlineage+http://mlflow-server:5000
"""

import os
import threading
import warnings
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from rhoai_lineage.mlflow.facets import (
    create_mlflow_dataset_facet,
    create_mlflow_run_facet,
    filter_system_tags,
)
from rhoai_lineage.config import OpenLineageConfig
from rhoai_lineage.emitter import OpenLineageEmitter
from rhoai_lineage.utils.naming import build_mlflow_job_name
from rhoai_lineage.utils.uri import parse_tracking_uri

if TYPE_CHECKING:
    pass


@dataclass
class RunState:
    """Accumulated state for a single MLflow run."""

    experiment_id: str
    experiment_name: str = ""
    run_name: str = ""
    job_name: str = ""
    params: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    tags: dict[str, str] = field(default_factory=dict)
    inputs: list[dict[str, Any]] = field(default_factory=list)
    outputs: list[dict[str, Any]] = field(default_factory=list)


class OpenLineageTrackingStore:
    """
    MLflow Tracking Store that emits OpenLineage events.

    Wraps a real MLflow tracking store (PostgreSQL, REST, file, etc.)
    and intercepts operations to emit lineage while delegating actual storage.
    """

    def __init__(self, store_uri: str, artifact_uri: str = None):
        parsed = parse_tracking_uri(store_uri)

        self._store_uri = store_uri
        self._backend_uri = parsed.backend_uri
        self._artifact_uri = artifact_uri

        self._delegate = self._create_delegate_store(parsed.backend_uri, artifact_uri)

        config = OpenLineageConfig(
            url=parsed.openlineage_url,
            namespace=parsed.openlineage_namespace or "mlflow",
        )
        self._emitter = OpenLineageEmitter(config)
        self._namespace = config.namespace

        self._run_states: dict[str, RunState] = {}
        self._lock = threading.Lock()

    def _create_delegate_store(self, backend_uri: str, artifact_uri: str):
        from urllib.parse import urlparse

        parsed = urlparse(backend_uri)
        scheme = parsed.scheme.lower()

        if scheme in ("http", "https"):
            from mlflow.store.tracking.rest_store import RestStore
            from mlflow.tracking._tracking_service.utils import get_default_host_creds

            def get_creds():
                return get_default_host_creds(backend_uri)

            return RestStore(get_creds)

        elif scheme in ("postgresql", "mysql", "sqlite", "mssql"):
            from mlflow.store.tracking.sqlalchemy_store import SqlAlchemyStore

            return SqlAlchemyStore(backend_uri, artifact_uri)

        elif scheme == "file" or not scheme:
            from mlflow.store.tracking.file_store import FileStore

            path = parsed.path if parsed.path else backend_uri
            return FileStore(path, artifact_uri)

        else:
            from mlflow.tracking._tracking_service.utils import _get_store

            return _get_store(backend_uri, artifact_uri)

    # -- Parent Run Facet --

    @staticmethod
    def _build_parent_run_facet() -> dict[str, Any]:
        run_id = (
            os.environ.get("OPENLINEAGE_PARENT_RUN_ID")
            or os.environ.get("KFP_RUN_ID", "")
        )
        job_name = (
            os.environ.get("OPENLINEAGE_PARENT_JOB_NAME")
            or os.environ.get("KFP_PIPELINE_NAME", "")
        )
        if not run_id:
            return {}
        return {
            "parent": {
                "_producer": "https://github.com/rhoai-lineage/mlflow-adapter",
                "_schemaURL": "https://openlineage.io/spec/facets/1-0-0/ParentRunFacet.json",
                "run": {"runId": run_id},
                "job": {
                    "namespace": os.environ.get("OPENLINEAGE_NAMESPACE", "default"),
                    "name": job_name or "unknown-pipeline",
                },
            }
        }

    # -- Run Lifecycle --

    def create_run(
        self,
        experiment_id: str,
        user_id: str,
        start_time: int,
        tags: list,
        run_name: str,
    ):
        run = self._delegate.create_run(
            experiment_id=experiment_id,
            user_id=user_id,
            start_time=start_time,
            tags=tags,
            run_name=run_name,
        )

        run_id = run.info.run_id

        try:
            experiment = self._delegate.get_experiment(experiment_id)
            experiment_name = experiment.name if experiment else ""
        except Exception:
            experiment_name = ""

        job_name = build_mlflow_job_name(
            experiment_id=experiment_id,
            run_name=run_name,
            run_id=run_id,
            experiment_name=experiment_name,
        )

        with self._lock:
            self._run_states[run_id] = RunState(
                experiment_id=experiment_id,
                experiment_name=experiment_name,
                run_name=run_name or "",
                job_name=job_name,
            )

        self._emitter.emit_start(
            run_id=run_id,
            job_name=job_name,
            job_namespace=self._namespace,
            run_facets=self._build_parent_run_facet(),
        )

        return run

    def update_run_info(
        self,
        run_id: str,
        run_status,
        end_time: int,
        run_name: str,
    ):
        result = self._delegate.update_run_info(
            run_id=run_id,
            run_status=run_status,
            end_time=end_time,
            run_name=run_name,
        )

        with self._lock:
            state = self._run_states.get(run_id)

        if state:
            try:
                from mlflow.entities import RunStatus

                is_finished = run_status == RunStatus.FINISHED
                is_failed = run_status == RunStatus.FAILED
            except ImportError:
                is_finished = "FINISHED" in str(run_status)
                is_failed = "FAILED" in str(run_status)

            if is_finished:
                run_facets = {
                    "mlflow_run": create_mlflow_run_facet(
                        run_id=run_id,
                        experiment_id=state.experiment_id,
                        experiment_name=state.experiment_name,
                        run_name=state.run_name,
                        params=state.params,
                        metrics=state.metrics,
                        tags=filter_system_tags(state.tags),
                    ),
                }
                run_facets.update(self._build_parent_run_facet())

                self._emitter.emit_complete(
                    run_id=run_id,
                    job_name=state.job_name,
                    job_namespace=self._namespace,
                    inputs=state.inputs,
                    outputs=state.outputs,
                    run_facets=run_facets,
                )

            elif is_failed:
                error_msg = state.tags.get("mlflow.note.content", "Run failed")
                self._emitter.emit_fail(
                    run_id=run_id,
                    job_name=state.job_name,
                    job_namespace=self._namespace,
                    error_message=error_msg,
                    inputs=state.inputs,
                    outputs=state.outputs,
                    run_facets=self._build_parent_run_facet(),
                )

            with self._lock:
                self._run_states.pop(run_id, None)

        return result

    # -- Param/Metric/Tag accumulation --

    def log_param(self, run_id: str, param):
        self._delegate.log_param(run_id, param)

        with self._lock:
            if run_id in self._run_states:
                self._run_states[run_id].params[param.key] = param.value

    def log_params(self, run_id: str, params: list):
        if hasattr(self._delegate, "log_params"):
            self._delegate.log_params(run_id, params)
        else:
            for param in params:
                self._delegate.log_param(run_id, param)

        with self._lock:
            if run_id in self._run_states:
                for param in params:
                    self._run_states[run_id].params[param.key] = param.value

    def log_metric(self, run_id: str, metric):
        self._delegate.log_metric(run_id, metric)

        with self._lock:
            if run_id in self._run_states:
                self._run_states[run_id].metrics[metric.key] = metric.value

    def log_metrics(self, run_id: str, metrics: list):
        if hasattr(self._delegate, "log_metrics"):
            self._delegate.log_metrics(run_id, metrics)
        else:
            for metric in metrics:
                self._delegate.log_metric(run_id, metric)

        with self._lock:
            if run_id in self._run_states:
                for metric in metrics:
                    self._run_states[run_id].metrics[metric.key] = metric.value

    def set_tag(self, run_id: str, tag):
        self._delegate.set_tag(run_id, tag)

        with self._lock:
            if run_id in self._run_states:
                self._run_states[run_id].tags[tag.key] = tag.value

        if tag.key == "mlflow.log-model.history":
            self._handle_model_history_tag(run_id, tag.value)

    def set_tags(self, run_id: str, tags: list):
        if hasattr(self._delegate, "set_tags"):
            self._delegate.set_tags(run_id, tags)
        else:
            for tag in tags:
                self._delegate.set_tag(run_id, tag)

        with self._lock:
            if run_id in self._run_states:
                for tag in tags:
                    self._run_states[run_id].tags[tag.key] = tag.value

                    if tag.key == "mlflow.log-model.history":
                        self._handle_model_history_tag(run_id, tag.value)

    # -- Model Output Tracking --

    def _handle_model_history_tag(self, run_id: str, tag_value: str):
        import json

        try:
            models = json.loads(tag_value)
            if not isinstance(models, list):
                return

            for model_info in models:
                artifact_path = model_info.get("artifact_path", "model")
                flavors = model_info.get("flavors", {})
                signature = model_info.get("signature", {})

                model_name = f"model.{artifact_path}"

                model_facets = {
                    "mlflow_model": {
                        "_producer": "https://github.com/rhoai-lineage/mlflow-adapter",
                        "_schemaURL": "https://openlineage.io/spec/facets/1-0-0/MLflowModelFacet.json",
                        "artifact_path": artifact_path,
                        "flavors": list(flavors.keys()),
                        "run_id": model_info.get("run_id", run_id),
                        "utc_time_created": model_info.get("utc_time_created", ""),
                    }
                }

                if signature:
                    inputs_schema = signature.get("inputs")
                    outputs_schema = signature.get("outputs")
                    if inputs_schema or outputs_schema:
                        model_facets["mlflow_model"]["signature"] = {
                            "inputs": inputs_schema,
                            "outputs": outputs_schema,
                        }

                self._emitter.emit_dataset_event(
                    event_type="CREATE",
                    dataset_name=model_name,
                    dataset_namespace=self._namespace,
                    facets=model_facets,
                )

                output_dataset = {
                    "namespace": self._namespace,
                    "name": model_name,
                    "facets": model_facets,
                }

                with self._lock:
                    if run_id in self._run_states:
                        self._run_states[run_id].outputs.append(output_dataset)

        except json.JSONDecodeError:
            warnings.warn(
                f"Failed to parse mlflow.log-model.history tag: {tag_value[:100]}", stacklevel=2
            )
        except Exception as e:
            warnings.warn(f"Failed to process model history tag: {e}", stacklevel=2)

    # -- Dataset/Input methods --

    def log_input(self, run_id: str, dataset=None, context: str = None, tags=None, model=None):
        datasets = [dataset] if dataset else None
        models = [model] if model else None
        self.log_inputs(run_id, datasets=datasets, models=models)

    def log_inputs(self, run_id: str, datasets: list = None, models: list = None):
        if hasattr(self._delegate, "log_inputs"):
            self._delegate.log_inputs(run_id, datasets=datasets, models=models)

        if datasets:
            for dataset in datasets:
                try:
                    from rhoai_lineage.mlflow.utils import (
                        extract_dataset_info,
                        parse_ol_identity,
                    )
                    from rhoai_lineage.core.facets import create_schema_facet

                    info = extract_dataset_info(dataset.dataset)
                    source_uri = info.get("source", "")

                    if source_uri:
                        ol_namespace, ol_name = parse_ol_identity(source_uri)
                    else:
                        ol_namespace = self._namespace
                        ol_name = info.get("name", "unknown")

                    dataset_facets = {
                        "mlflow_dataset": create_mlflow_dataset_facet(
                            name=info.get("name", "unknown"),
                            source=source_uri,
                            source_type=info.get("source_type", ""),
                            digest=info.get("digest", ""),
                            context=getattr(dataset, "context", "training"),
                        ),
                    }

                    if info.get("schema"):
                        dataset_facets["schema"] = create_schema_facet(info["schema"])

                    self._emitter.emit_dataset_event(
                        event_type="CREATE",
                        dataset_name=ol_name,
                        dataset_namespace=ol_namespace,
                        facets=dataset_facets,
                    )

                    input_dataset = {
                        "namespace": ol_namespace,
                        "name": ol_name,
                        "facets": dataset_facets,
                    }

                    with self._lock:
                        if run_id in self._run_states:
                            self._run_states[run_id].inputs.append(input_dataset)

                except Exception as e:
                    warnings.warn(f"Failed to process input dataset: {e}", stacklevel=2)

        with self._lock:
            if run_id in self._run_states and models:
                for model in models:
                    try:
                        output_model = {
                            "namespace": self._namespace,
                            "name": f"model.{getattr(model, 'name', 'unknown')}",
                            "facets": {},
                        }
                        self._run_states[run_id].outputs.append(output_model)
                    except Exception as e:
                        warnings.warn(f"Failed to extract model info: {e}", stacklevel=2)

    def log_outputs(self, run_id: str, models: list):
        result = None
        if hasattr(self._delegate, "log_outputs"):
            result = self._delegate.log_outputs(run_id, models)

        if models:
            for output in models:
                try:
                    model_name = f"model.{getattr(output, 'artifact_path', 'model')}"

                    model_facets = {
                        "mlflow_model": {
                            "_producer": "https://github.com/rhoai-lineage/mlflow-adapter",
                            "_schemaURL": "https://openlineage.io/spec/facets/1-0-0/MLflowModelFacet.json",
                            "artifact_path": getattr(output, "artifact_path", ""),
                            "flavors": list(getattr(output, "flavors", {}).keys())
                            if hasattr(output, "flavors")
                            else [],
                            "run_id": run_id,
                        }
                    }

                    self._emitter.emit_dataset_event(
                        event_type="CREATE",
                        dataset_name=model_name,
                        dataset_namespace=self._namespace,
                        facets=model_facets,
                    )

                    output_dataset = {
                        "namespace": self._namespace,
                        "name": model_name,
                        "facets": model_facets,
                    }

                    with self._lock:
                        if run_id in self._run_states:
                            self._run_states[run_id].outputs.append(output_dataset)

                except Exception as e:
                    warnings.warn(f"Failed to process model output: {e}", stacklevel=2)

        return result

    # -- Delegation (pure pass-through) --

    def get_experiment(self, experiment_id: str):
        return self._delegate.get_experiment(experiment_id)

    def get_experiment_by_name(self, name: str):
        return self._delegate.get_experiment_by_name(name)

    def create_experiment(self, name: str, artifact_location: str = None, tags: list = None):
        return self._delegate.create_experiment(name, artifact_location, tags)

    def delete_experiment(self, experiment_id: str):
        return self._delegate.delete_experiment(experiment_id)

    def restore_experiment(self, experiment_id: str):
        return self._delegate.restore_experiment(experiment_id)

    def rename_experiment(self, experiment_id: str, new_name: str):
        return self._delegate.rename_experiment(experiment_id, new_name)

    def get_run(self, run_id: str):
        return self._delegate.get_run(run_id)

    def delete_run(self, run_id: str):
        return self._delegate.delete_run(run_id)

    def restore_run(self, run_id: str):
        return self._delegate.restore_run(run_id)

    def search_runs(self, *args, **kwargs):
        return self._delegate.search_runs(*args, **kwargs)

    def search_experiments(self, *args, **kwargs):
        return self._delegate.search_experiments(*args, **kwargs)

    def list_run_infos(self, *args, **kwargs):
        return self._delegate.list_run_infos(*args, **kwargs)

    def log_batch(self, run_id: str, metrics: list = None, params: list = None, tags: list = None):
        self._delegate.log_batch(run_id, metrics=metrics, params=params, tags=tags)

        with self._lock:
            if run_id in self._run_states:
                if params:
                    for param in params:
                        self._run_states[run_id].params[param.key] = param.value
                if metrics:
                    for metric in metrics:
                        self._run_states[run_id].metrics[metric.key] = metric.value
                if tags:
                    for tag in tags:
                        self._run_states[run_id].tags[tag.key] = tag.value

                        if tag.key == "mlflow.log-model.history":
                            self._handle_model_history_tag(run_id, tag.value)

    def __getattr__(self, name: str):
        return getattr(self._delegate, name)
