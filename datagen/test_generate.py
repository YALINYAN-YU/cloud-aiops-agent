import json
import re
import unittest

import generate

# Words that would state or suggest a cause. Checked in all database text.
CAUSE_WORDS = re.compile(
    r"\b(?:root.?cause|caus|because|due to|lead(s|ing)? to|result(s|ed|ing)? in|"
    r"fault|fail|bug|incident|outage|misconfig|wrong|mistake|broke|"
    r"exhaust|saturat|starv|bottleneck|too (low|small|few)|reduc|degrad|slow)",
    re.IGNORECASE)
# An alert reports a symptom, so it must not point at changes or settings.
ALERT_FORBIDDEN = re.compile(
    r"pool|connection|config|change|deploy|database|\bdb\b", re.IGNORECASE)


def texts(value):
    """Yields every string inside a row, including JSON keys and values."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from texts(key)
            yield from texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from texts(item)


class GenerateTest(unittest.TestCase):
    def setUp(self):
        self.config = generate.load_config()
        self.data = generate.build(self.config)

    def test_same_config_gives_same_data(self):
        self.assertEqual(json.dumps(self.data),
                         json.dumps(generate.build(self.config)))

    def test_row_counts(self):
        counts = {table: len(rows) for table, rows in self.data.items()}
        self.assertEqual(counts, {"resources": 22, "dependencies": 27,
                                  "changes": 5, "metrics": 426, "alerts": 1})

    def test_chain_from_service_to_switch(self):
        edges = {(d["from_id"], d["to_id"]) for d in self.data["dependencies"]}
        chain = ["order-service", "pod-order-1", "node-1", "vm-1", "host-1", "sw-1"]
        for edge in zip(chain, chain[1:]):
            self.assertIn(edge, edges)

    def test_connections_before_and_after_the_change(self):
        rows = [m for m in self.data["metrics"]
                if m["resource_id"] == "order-service"
                and m["metric_name"] == "db_connections_in_use"]
        before = [m["value"] for m in rows if m["ts"] <= "2026-06-01 10:00:00"]
        after = [m["value"] for m in rows if m["ts"] > "2026-06-01 10:00:00"]
        self.assertTrue(before and all(56 <= v <= 64 for v in before))
        self.assertEqual(after, [10] * 10)

    def test_database_text_does_not_hint_at_the_cause(self):
        for table, rows in self.data.items():
            for row in rows:
                for text in texts(row):
                    self.assertIsNone(CAUSE_WORDS.search(text),
                                      f"{table}: {text!r}")

    def test_alerts_describe_symptoms_only(self):
        for alert in self.data["alerts"]:
            self.assertIsNone(ALERT_FORBIDDEN.search(alert["summary"]),
                              alert["summary"])

    def test_changes_describe_only_what_changed(self):
        for change in self.data["changes"]:
            d = change["details"]
            self.assertEqual(set(d), {"field", "old", "new"})
            self.assertEqual(change["summary"],
                             f"{d['field']} changed from {d['old']} to {d['new']}")


if __name__ == "__main__":
    unittest.main()
