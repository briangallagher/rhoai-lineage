"""
Job naming utilities for consistent naming across tools.

Hierarchical naming pattern: {tool}/{context}/{name}
"""

import re
from typing import Optional


def build_job_name(
    tool: str,
    name: str,
    context: Optional[str] = None,
) -> str:
    tool = sanitize_name(tool)
    name = sanitize_name(name)

    if context:
        context = sanitize_name(context)
        return f"{tool}/{context}/{name}"
    else:
        return f"{tool}/{name}"


def build_mlflow_job_name(
    experiment_id: str,
    run_name: Optional[str] = None,
    run_id: Optional[str] = None,
    experiment_name: Optional[str] = None,
) -> str:
    label = experiment_name or f"experiment-{experiment_id}"
    return f"mlflow-{sanitize_name(label)}"


def sanitize_name(name: str) -> str:
    result = name.lower()
    result = result.replace(" ", "-").replace("_", "-")
    result = re.sub(r"[^a-z0-9\-.]", "", result)
    result = re.sub(r"-+", "-", result)
    result = result.strip("-")
    return result or "unnamed"


def extract_namespace_from_uri(uri: str) -> str:
    from urllib.parse import urlparse

    try:
        parsed = urlparse(uri)
        return parsed.scheme or "unknown"
    except Exception:
        return "unknown"
