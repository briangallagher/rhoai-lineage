"""
MLflow adapter for OpenLineage.

Uses MLflow's native tracking store plugin system to automatically
emit OpenLineage events when MLflow operations are performed.

Usage:
    # Option 1: Programmatic
    import rhoai_lineage
    rhoai_lineage.init(url="http://marquez:5000", tools=["mlflow"])

    # Option 2: Environment variables
    # MLFLOW_TRACKING_URI=openlineage+postgresql://user:pass@localhost/mlflow
    # OPENLINEAGE_URL=http://marquez:5000
"""

from rhoai_lineage.adapters.base import ToolAdapter


class MLflowAdapter(ToolAdapter):
    """
    MLflow adapter using tracking store wrapper.

    The tracking store is primarily activated via the URI scheme
    (openlineage+postgresql://...) and Python entry points, not by
    calling install_hooks().
    """

    def get_tool_name(self) -> str:
        return "mlflow"

    def install_hooks(self) -> None:
        try:
            import mlflow  # noqa: F401

            self._installed = True
        except ImportError as e:
            raise ImportError("MLflow is not installed. Install it with: pip install mlflow") from e

    def uninstall_hooks(self) -> None:
        self._installed = False


from rhoai_lineage.mlflow.tracking_store import OpenLineageTrackingStore  # noqa: E402

__all__ = [
    "MLflowAdapter",
    "OpenLineageTrackingStore",
]
