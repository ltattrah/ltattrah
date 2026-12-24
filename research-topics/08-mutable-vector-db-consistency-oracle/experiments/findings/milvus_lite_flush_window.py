"""Deterministic check of the cause behind milvus_lite_flush_visibility.py.

Uses milvus-lite's engine class directly, with no threads. Collection._trigger_flush replaces the MemTable
with an empty one and only later adds the flushed segment to the segment cache. This script searches at the
start of execute_flush, i.e. exactly inside that window, by wrapping the function. Nothing else is altered.
"""
import inspect
import tempfile
from importlib.metadata import version

import milvus_lite.engine.collection as ec
from milvus_lite.schema.types import CollectionSchema, DataType, FieldSchema

schema = CollectionSchema(fields=[
    FieldSchema(name="id", dtype=DataType.INT64, is_primary=True),
    FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=2),
    FieldSchema(name="n", dtype=DataType.INT64),
])
kw = {"name": "repro", "data_dir": tempfile.mkdtemp(prefix="milvus-window-"), "schema": schema}
col = ec.Collection(**{k: v for k, v in kw.items() if k in inspect.signature(ec.Collection.__init__).parameters})


def look(label):
    hits = col.search([[0.0, 0.0]], top_k=3, metric_type="L2", output_fields=["n"])[0]
    print(f"{label:34s}", [(h["id"], h["entity"]["n"]) for h in hits])


col.insert([{"id": 1, "vector": [0.0, 0.0], "n": 1}, {"id": 2, "vector": [0.1, 0.0], "n": 1}])
col.flush()
col.upsert([{"id": 1, "vector": [0.0, 0.0], "n": 2}])  # overwrite
col.delete([2])
col.insert([{"id": 3, "vector": [0.2, 0.0], "n": 1}])
print(f"milvus-lite {version('milvus-lite')}; every line should read [(1, 2), (3, 1)]")
look("before flush")
real = ec.execute_flush


def wrapped(*a, **k):
    look("during flush, memtable swapped")
    return real(*a, **k)


ec.execute_flush = wrapped
col.flush()
look("after flush")
