"""
Base adapter interface for tool-specific OpenLineage integrations.

Each adapter is responsible for:
1. Intercepting tool operations (via hooks, plugins, or patching)
2. Converting tool-specific data to OpenLineage events
3. Managing tool-specific state
"""

from abc import ABC, abstractmethod
from typing import Optional

from rhoai_lineage.emitter import OpenLineageEmitter
from rhoai_lineage.utils.naming import build_job_name


class ToolAdapter(ABC):
    """Abstract base class for tool-specific OpenLineage adapters."""

    def __init__(
        self,
        emitter: OpenLineageEmitter,
        namespace: str = "default",
    ):
        self.emitter = emitter
        self.namespace = namespace
        self._installed = False

    @abstractmethod
    def get_tool_name(self) -> str:
        pass

    @abstractmethod
    def install_hooks(self) -> None:
        pass

    @abstractmethod
    def uninstall_hooks(self) -> None:
        pass

    def build_job_name(
        self,
        name: str,
        context: Optional[str] = None,
    ) -> str:
        return build_job_name(
            tool=self.get_tool_name(),
            name=name,
            context=context,
        )

    @property
    def is_installed(self) -> bool:
        return self._installed

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(tool={self.get_tool_name()}, namespace={self.namespace})"
