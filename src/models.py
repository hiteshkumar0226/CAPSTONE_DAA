"""Data models and loaders for parcels and the delivery graph."""

import csv
import json
from dataclasses import dataclass


@dataclass
class Parcel:
    parcel_id: str
    destination: str      # node id in the delivery graph
    weight: int           # kg (integer so the DP table has integer columns)
    priority: int         # 1 (low) .. 5 (critical)
    deadline: int         # hours from dispatch time

    def score(self):
        """Value used by the knapsack step.

        Higher priority and tighter deadlines give a bigger score, so the DP
        prefers urgent and important parcels when space is limited.
        """
        urgency_bonus = 0
        if self.deadline <= 4:
            urgency_bonus = 10
        elif self.deadline <= 8:
            urgency_bonus = 5
        return self.priority * 10 + urgency_bonus


def load_parcels(path):
    """Read parcels from a CSV file with columns:
    parcel_id, destination, weight, priority, deadline
    """
    parcels = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            parcels.append(Parcel(
                parcel_id=row["parcel_id"].strip(),
                destination=row["destination"].strip(),
                weight=int(row["weight"]),
                priority=int(row["priority"]),
                deadline=int(row["deadline"]),
            ))
    return parcels


def load_graph_json(path):
    """Read the delivery graph from JSON.

    Format:
    {
      "depot": "D",
      "vehicle_capacity": 20,
      "nodes": ["D", "C1", ...],
      "edges": [["D", "C1", 4], ...]      # undirected, weight = km
    }
    """
    with open(path) as f:
        return json.load(f)
