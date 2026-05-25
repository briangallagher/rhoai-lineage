"""
OpenLineage lineage library for RHOAI pipelines.

For Kubeflow components, import ``kfp_lineage`` from ``rhoai_lineage.kfp``
inside the ``@dsl.component`` body. For MLflow, use the tracking-store entry points
(see ``pyproject.toml``) and optional ``rhoai_lineage.init(tools=["mlflow"])``.
"""

import warnings
from typing import Optional

from rhoai_lineage.adapters.base import ToolAdapter
from rhoai_lineage.config import OpenLineageConfig
from rhoai_lineage.emitter import OpenLineageEmitter

__version__ = "0.1.0"

_emitter: Optional[OpenLineageEmitter] = None
_adapters: dict = {}
_initialized: bool = False

AVAILABLE_TOOLS = ["mlflow"]


def init(
    url: str = None,
    namespace: str = "default",
    registry_url: str = None,
    tools: list[str] = None,
    silent: bool = False,
) -> None:
    """
    Initialize OpenLineage for specified tools.

    Args:
        url: Marquez/OpenLineage backend URL. If not provided, reads from
             OPENLINEAGE_URL environment variable.
        namespace: Default namespace for jobs. Defaults to "default".
        registry_url: Optional Dataset Registry URL for canonical dataset IDs.
        tools: List of tools to instrument (e.g., ["mlflow", "ray"]).
               If None, attempts to initialize all available adapters.
        silent: If True, suppress status messages.

    Example:
        >>> import rhoai_lineage
        >>> rhoai_lineage.init(url="http://marquez:5000", tools=["mlflow"])
        ✓ OpenLineage enabled for mlflow
    """
    global _emitter, _adapters, _initialized

    if url:
        config = OpenLineageConfig(
            url=url,
            namespace=namespace,
            registry_url=registry_url,
        )
    else:
        config = OpenLineageConfig.from_env()
        if namespace != "default":
            config = config.merge_with(namespace=namespace)
        if registry_url:
            config = config.merge_with(registry_url=registry_url)

    if not config.url:
        warnings.warn(
            "OpenLineage URL not configured. Set OPENLINEAGE_URL or pass url parameter.",
            stacklevel=2,
        )

    _emitter = OpenLineageEmitter(config)

    tools_to_init = tools if tools else AVAILABLE_TOOLS

    for tool in tools_to_init:
        try:
            adapter = _load_adapter(tool, _emitter, config.namespace)
            adapter.install_hooks()
            _adapters[tool] = adapter
            if not silent:
                print(f"✓ OpenLineage enabled for {tool}")
        except ImportError:
            if not silent:
                print(f"⚠ {tool} not installed, skipping")
        except Exception as e:
            if not silent:
                print(f"⚠ Failed to initialize {tool}: {e}")

    _initialized = True


def shutdown() -> None:
    """Disable OpenLineage and restore original tool behavior."""
    global _adapters, _initialized

    for tool, adapter in list(_adapters.items()):
        try:
            adapter.uninstall_hooks()
            print(f"✓ OpenLineage disabled for {tool}")
        except Exception as e:
            print(f"⚠ Failed to disable {tool}: {e}")

    _adapters = {}
    _initialized = False


def get_emitter() -> Optional[OpenLineageEmitter]:
    """Get the core OpenLineage emitter for advanced usage."""
    return _emitter


def get_adapter(tool: str) -> Optional[ToolAdapter]:
    """Get a specific tool adapter."""
    return _adapters.get(tool)


def is_initialized() -> bool:
    """Check if rhoai_lineage has been initialized."""
    return _initialized


def _load_adapter(tool: str, emitter: OpenLineageEmitter, namespace: str) -> ToolAdapter:
    if tool == "mlflow":
        from rhoai_lineage.mlflow import MLflowAdapter

        return MLflowAdapter(emitter, namespace)
    else:
        raise ValueError(f"Unknown tool: {tool}. Available: {AVAILABLE_TOOLS}")


__all__ = [
    "__version__",
    "init",
    "shutdown",
    "get_emitter",
    "get_adapter",
    "is_initialized",
    "AVAILABLE_TOOLS",
]
