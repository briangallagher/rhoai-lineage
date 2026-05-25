"""
URI parsing and normalization utilities.

URI Format:
    openlineage+<backend>://<backend-connection>?param=value
"""

import os
from dataclasses import dataclass
from typing import Optional
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse


@dataclass
class ParsedTrackingURI:
    backend_uri: str
    backend_scheme: str
    openlineage_url: Optional[str]
    openlineage_namespace: Optional[str]
    original_uri: str


def parse_tracking_uri(uri: str) -> ParsedTrackingURI:
    """Parse an OpenLineage tracking URI into its components."""
    original = uri

    if not uri.startswith("openlineage+"):
        parsed = urlparse(uri)
        return ParsedTrackingURI(
            backend_uri=uri,
            backend_scheme=parsed.scheme,
            openlineage_url=os.getenv("OPENLINEAGE_URL"),
            openlineage_namespace=os.getenv("OPENLINEAGE_NAMESPACE", "default"),
            original_uri=original,
        )

    backend_uri = uri[len("openlineage+"):]

    parsed = urlparse(backend_uri)
    query_params = parse_qs(parsed.query)

    ol_url = query_params.pop("openlineage_url", [None])[0]
    ol_namespace = query_params.pop("openlineage_namespace", [None])[0]

    remaining_query = urlencode(query_params, doseq=True) if query_params else ""
    clean_backend = urlunparse(
        (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            remaining_query,
            parsed.fragment,
        )
    )

    if not ol_url:
        ol_url = os.getenv("OPENLINEAGE_URL")
    if not ol_namespace:
        ol_namespace = os.getenv("OPENLINEAGE_NAMESPACE", "default")

    return ParsedTrackingURI(
        backend_uri=clean_backend,
        backend_scheme=parsed.scheme,
        openlineage_url=ol_url,
        openlineage_namespace=ol_namespace,
        original_uri=original,
    )


def normalize_dataset_uri(uri: str) -> tuple:
    """Normalize a dataset URI to (namespace, name) tuple."""
    if uri.startswith("/"):
        return ("file", uri.lstrip("/"))

    try:
        parsed = urlparse(uri)
        scheme = parsed.scheme or "file"

        if parsed.netloc:
            name = f"{parsed.netloc}{parsed.path}".strip("/")
        else:
            name = parsed.path.strip("/")

        return (scheme, name or "unknown")

    except Exception:
        return ("unknown", uri)


def is_openlineage_uri(uri: str) -> bool:
    return uri.startswith("openlineage+")
