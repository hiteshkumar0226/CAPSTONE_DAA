"""Create the sample datasets in data/ (run once: python tools/make_sample_data.py)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.datagen import write_dataset  # noqa: E402

DATA = os.path.join(ROOT, "data")
os.makedirs(DATA, exist_ok=True)
#            name      parcels nodes capacity seed
SETS = [("small",   10,   9,   20,  35),
        ("medium",  60,   30,  80,  11),
        ("large",   500,  150, 400, 23)]
for name, n_parcels, n_nodes, cap, seed in SETS:
    write_dataset(os.path.join(DATA, name), n_parcels, n_nodes, cap, seed)
    print(f"wrote data/{name}_parcels.csv and data/{name}_graph.json")
