"""Builds the synthetic dataset and its expected answer. No database access.

The same config always gives the same output: times come from dataset_now,
and all random noise comes from one seeded generator.
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

CONFIG_PATH = Path(__file__).with_name("config.json")
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
SOURCE = "datagen"

# (id, layer, type, owner_team)
RESOURCES = [
    ("order-service", "service", "service", "orders"),
    ("payment-service", "service", "service", "payments"),
    ("inventory-service", "service", "service", "inventory"),
    ("order-db", "service", "database", "orders"),
    ("payment-db", "service", "database", "payments"),
    ("inventory-db", "service", "database", "inventory"),
    ("cluster-1", "logical", "k8s_cluster", "platform"),
    ("node-1", "logical", "k8s_node", "platform"),
    ("node-2", "logical", "k8s_node", "platform"),
    ("pod-order-1", "logical", "pod", "orders"),
    ("pod-payment-1", "logical", "pod", "payments"),
    ("pod-inventory-1", "logical", "pod", "inventory"),
    ("vm-1", "logical", "vm", "platform"),
    ("vm-2", "logical", "vm", "platform"),
    ("vm-3", "logical", "vm", "platform"),
    ("host-1", "physical", "host", "platform"),
    ("host-2", "physical", "host", "platform"),
    ("host-3", "physical", "host", "platform"),
    ("rack-1", "physical", "rack", "platform"),
    ("rack-2", "physical", "rack", "platform"),
    ("sw-1", "physical", "switch", "platform"),
    ("sw-2", "physical", "switch", "platform"),
]

# (from_id, to_id, relation_type): from_id depends on, or runs on, to_id.
DEPENDENCIES = [
    ("order-service", "order-db", "depends_on"),
    ("order-service", "payment-service", "depends_on"),
    ("order-service", "inventory-service", "depends_on"),
    ("payment-service", "payment-db", "depends_on"),
    ("inventory-service", "inventory-db", "depends_on"),
    ("order-service", "pod-order-1", "runs_on"),
    ("payment-service", "pod-payment-1", "runs_on"),
    ("inventory-service", "pod-inventory-1", "runs_on"),
    ("order-db", "vm-3", "runs_on"),
    ("payment-db", "vm-3", "runs_on"),
    ("inventory-db", "vm-3", "runs_on"),
    ("pod-order-1", "node-1", "runs_on"),
    ("pod-payment-1", "node-2", "runs_on"),
    ("pod-inventory-1", "node-2", "runs_on"),
    ("node-1", "vm-1", "runs_on"),
    ("node-2", "vm-2", "runs_on"),
    ("node-1", "cluster-1", "depends_on"),
    ("node-2", "cluster-1", "depends_on"),
    ("vm-1", "host-1", "runs_on"),
    ("vm-2", "host-2", "runs_on"),
    ("vm-3", "host-3", "runs_on"),
    ("host-1", "rack-1", "runs_on"),
    ("host-2", "rack-1", "runs_on"),
    ("host-3", "rack-2", "runs_on"),
    ("host-1", "sw-1", "depends_on"),
    ("host-2", "sw-1", "depends_on"),
    ("host-3", "sw-2", "depends_on"),
]

# (id, resource_id, time, change_type, field, old, new), in time order.
CHANGES = [
    ("chg-001", "inventory-service", "08:00", "scale", "replicas", 2, 3),
    ("chg-002", "order-service", "08:30", "config", "log_format", "text", "json"),
    ("chg-003", "host-2", "09:15", "firmware", "firmware_version", "2.1.0", "2.1.1"),
    ("chg-004", "payment-service", "09:50", "config", "log_level", "info", "debug"),
    ("chg-005", "order-service", "10:00", "config", "db_pool_size", 100, 10),
]

# service -> (usual connections in use, usual p95 latency in ms)
BASELINES = {
    "order-service": (60, 120),
    "payment-service": (45, 90),
    "inventory-service": (30, 70),
}

# The one fault. Only order-service metrics change after it.
FAULT_SERVICE = "order-service"
FAULT_CHANGE_ID = "chg-005"
FAULT_TIME = "10:00"
STUCK_CONNECTIONS = 10
# Minutes after the change -> latency in ms. From minute 8 it stays high.
LATENCY_RAMP = {3: 300, 4: 550, 5: 800, 6: 1050, 7: 1250}
LATENCY_HIGH = 1400

METRICS_START = "09:00"


def load_config():
    return json.loads(CONFIG_PATH.read_text())


def build(config):
    """Returns {table name: list of row dicts}, ordered for insertion."""
    rng = random.Random(config["seed"])
    now = datetime.strptime(config["dataset_now"], TIME_FORMAT)

    def at(clock):
        hour, minute = map(int, clock.split(":"))
        return now.replace(hour=hour, minute=minute, second=0)

    seen = {"source": SOURCE, "last_seen_at": now.strftime(TIME_FORMAT)}

    resources = [
        {"id": rid, "name": rid, "layer": layer, "type": rtype,
         "owner_team": owner, "metadata": {}, **seen}
        for rid, layer, rtype, owner in RESOURCES
    ]
    dependencies = [
        {"from_id": src, "to_id": dst, "relation_type": relation,
         "metadata": {}, **seen}
        for src, dst, relation in DEPENDENCIES
    ]
    changes = [
        {"id": cid, "resource_id": rid,
         "changed_at": at(clock).strftime(TIME_FORMAT), "change_type": ctype,
         "summary": f"{field} changed from {old} to {new}",
         "details": {"field": field, "old": old, "new": new}}
        for cid, rid, clock, ctype, field, old, new in CHANGES
    ]

    metrics = []
    start = at(METRICS_START)
    minutes = int((now - start).total_seconds() // 60)
    for service, (connections, latency) in BASELINES.items():
        for offset in range(minutes + 1):
            ts = start + timedelta(minutes=offset)
            used = connections + rng.randint(-4, 4)
            p95 = latency + rng.uniform(-8, 8)
            if service == FAULT_SERVICE:
                since = int((ts - at(FAULT_TIME)).total_seconds() // 60)
                if since >= 1:
                    used = STUCK_CONNECTIONS
                if since >= min(LATENCY_RAMP):
                    p95 = LATENCY_RAMP.get(since, LATENCY_HIGH) + rng.uniform(-40, 40)
            for name, value in (("db_connections_in_use", used),
                                ("latency_p95_ms", round(p95, 1))):
                metrics.append({"resource_id": service, "metric_name": name,
                                "ts": ts.strftime(TIME_FORMAT), "value": value})

    alerts = [{
        "id": "alert-001", "resource_id": FAULT_SERVICE,
        "metric_name": "latency_p95_ms", "fired_at": now.strftime(TIME_FORMAT),
        "severity": "critical",
        "summary": "order-service p95 latency is above 500 ms",
    }]

    return {"resources": resources, "dependencies": dependencies,
            "changes": changes, "metrics": metrics, "alerts": alerts}


def ground_truth():
    """The expected answer. It is written to a file, never to the database."""
    return {
        "alert_id": "alert-001",
        "root_cause": "order-service database connection pool reduced from 100 to 10",
        "root_cause_resource": FAULT_SERVICE,
        "root_cause_change_id": FAULT_CHANGE_ID,
        "affected_services": [FAULT_SERVICE],
    }
