"""Core OpenLineage config and emitter."""

from rhoai_lineage.config import OpenLineageConfig
from rhoai_lineage.emitter import OpenLineageEmitter, generate_run_id

__all__ = [
    "OpenLineageConfig",
    "OpenLineageEmitter",
    "generate_run_id",
]
