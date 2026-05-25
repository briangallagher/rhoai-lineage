"""
KFP adapter -- context manager used inside ``@dsl.component`` bodies.
"""

from rhoai_lineage.kfp.lineage import kfp_lineage, kfp_output_with_schema

__all__ = ["kfp_lineage", "kfp_output_with_schema"]
