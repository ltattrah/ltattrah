"""Deterministic check of the cause behind milvus_lite_reinsert_ghost.py, without threads.

execute_search_with_index takes the MemTable rows (to_search_snapshot) and later the MemTable tombstones
(delete_index_snapshot) under two separate lock acquisitions. An insert between them removes the tombstone,
and its new row is not in the rows already taken. This script does that insert exactly there.
"""
import inspect
import tempfile

import milvus_lite.engine.collection as ec
from milvus_lite.schema.types import CollectionSchema, DataType, FieldSchema
from milvus_lite.storage.memtable import MemTable

schema = CollectionSchema(fields=[
    FieldSchema(name="id", dtype=DataType.INT64, is_primary=True),
    FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=2),
    FieldSchema(name="n", dtype=DataType.INT64),
])
kw = {"name": "repro", "data_dir": tempfile.mkdtemp(), "schema": schema}
col = ec.Collection(**{k: v for k, v in kw.items() if k in inspect.signature(ec.Collection.__init__).parameters})
search = lambda: [(h["id"], h["entity"]["n"]) for h in col.search([[0.0, 0.0]], top_k=3, metric_type="L2", output_fields=["n"])[0]]  # noqa: E731

col.insert([{"id": 1, "vector": [0.0, 0.0], "n": 1}])
col.flush()
col.delete([1])
print("after the delete:                ", search(), "(correct: [])")
real = MemTable.delete_index_snapshot


def reinsert_first(self):
    MemTable.delete_index_snapshot = real
    col.insert([{"id": 1, "vector": [0.0, 0.0], "n": 2}])
    return real(self)


MemTable.delete_index_snapshot = reinsert_first
print("re-insert overlapping the search:", search(), "(correct: [] or [(1, 2)])")
print("afterwards:                      ", search(), "(correct: [(1, 2)])")
