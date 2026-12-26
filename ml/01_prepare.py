"""Verify the raw IEEE-CIS train CSVs and stream them to compact Parquet (low RAM)."""
import sys
from pathlib import Path
import pyarrow as pa, pyarrow.csv as pc, pyarrow.parquet as pq, pyarrow.compute as c

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "ieee-fraud-detection", ROOT / "data_processed"
OUT.mkdir(exist_ok=True)
INTS = {"TransactionID", "isFraud", "TransactionDT"}

def convert(name):
    src, dst = RAW / f"{name}.csv", OUT / f"{name}.parquet"
    r = pc.open_csv(src, read_options=pc.ReadOptions(block_size=16 << 20),
                    convert_options=pc.ConvertOptions(strings_can_be_null=True, column_types=types(src)))
    w, n, bad = None, 0, 0
    for b in r:
        t = pa.Table.from_batches([b])
        w = w or pq.ParquetWriter(dst, t.schema, compression="zstd")
        w.write_table(t); n += len(t)
    w.close()
    print(name, "rows", n, "cols", len(t.schema), "MB", round(dst.stat().st_size / 1e6, 1))
    return dst

def types(src):
    cols = open(src, encoding="utf-8").readline().strip().split(",")
    text = {"ProductCD", "card4", "card6", "P_emaildomain", "R_emaildomain", "DeviceType", "DeviceInfo",
            *[f"M{i}" for i in range(1, 10)],
            *[f"id_{i}" for i in (12, 15, 16, 23, 27, 28, 29, 30, 31, 33, 34, 35, 36, 37, 38)]}
    return {k: pa.int32() if k in INTS else pa.string() if k in text else pa.float32() for k in cols}

t = convert("train_transaction"); i = convert("train_identity")
a = pq.read_table(t, columns=["TransactionID", "isFraud", "TransactionDT", "TransactionAmt"])
b = pq.read_table(i, columns=["TransactionID"])
print("duplicate IDs:", len(a) - c.count_distinct(a["TransactionID"]).as_py(), len(b) - c.count_distinct(b["TransactionID"]).as_py())
f = c.sum(a["isFraud"]).as_py()
print(f"fraud {f} of {len(a)} = {100*f/len(a):.3f}%  labels {c.unique(a['isFraud']).to_pylist()}")
print("time sorted:", a["TransactionDT"].to_pandas().is_monotonic_increasing, "days", c.max(a["TransactionDT"]).as_py()/86400)
print("amount", c.min_max(a["TransactionAmt"]).as_py())
print("identity ids missing from transactions:", c.sum(c.invert(c.is_in(b["TransactionID"], a["TransactionID"].combine_chunks()))).as_py())
