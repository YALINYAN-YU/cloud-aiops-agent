# Architecture

> Status: draft. Phase 1 is in progress. Components marked with a later phase are planned, not built.
> For build steps and progress, see [PLAN.md](PLAN.md).

## What this system does

`cloud-aiops-agent` investigates cloud infrastructure incidents. Given an alert, it looks up dependencies, recent changes, and metrics. It then returns a report with a likely root cause, the affected services, and the evidence behind each claim. An engineer approves or rejects the report.

This is a personal project. All data is synthetic.

## Overview

```mermaid
flowchart TD
    Engineer["Engineer"]
    Alert["Alert"]
    Agent["RCA agent<br/>Python, LangGraph"]
    Gateway["Agent Gateway<br/>Go, Phase 4"]
    MCP["MCP tools<br/>Python"]
    API["REST API<br/>Go"]
    Policy["Access policy<br/>Phase 3"]
    DB[("MariaDB")]
    Ingest["Ingestion and validation<br/>Phase 2"]
    Sources["Inventory, Git repo, runbooks"]
    Datagen["Data generator<br/>Python"]
    Web["Topology view<br/>Phase 6"]

    Alert --> Agent
    Agent -->|"tool call"| Gateway
    Gateway --> MCP
    MCP -->|"HTTP + JSON"| API
    Policy --> API
    API --> DB
    Datagen -->|"Phase 1: loads directly"| DB
    Datagen -->|"Phase 2"| Sources
    Sources --> Ingest
    Ingest --> DB
    Web --> API
    Agent -->|"RCA report"| Engineer
```

In Phase 1 there is no gateway, so the agent calls the MCP tools directly.

## Components

| Component | Responsibility | Does not do | Phase |
|---|---|---|---|
| **Data generator** (`datagen/`) | Creates repeatable synthetic resources, dependencies, changes, metrics, and alerts from a fixed seed | Expose the ground truth to the API, tools, or agent | 1 |
| **MariaDB** | Stores topology, changes, metrics, and alerts | Accept connections from the agent or MCP tools | 1 |
| **REST API** (`api/`) | Serves dependencies, changes, and metrics; the only read path to the data | Decide the root cause | 1 |
| **MCP tools** (`mcp_tools/`) | Wrap API endpoints as read-only tools and attach an evidence ID to every result | Query the database | 1 |
| **RCA agent** (`agent/`) | Chooses which tools to call, reasons over the results, writes the report | Change infrastructure | 1 |
| **Ingestion and validation** | Imports inventory, Git commits, and runbooks; quarantines bad records; flags drift and stale data; adds a runbook search endpoint and MCP tool | Silently drop bad records | 2 |
| **Access policy** | Defines what each role can see, by resource and by field; enforced in the REST API | Rely on the prompt for security | 3 |
| **Agent Gateway** | Single entry point for tool calls: authentication, tool allowlist, rate limits, audit log | Contain investigation logic | 4 |
| **Report approval** | Keeps each report pending until an engineer approves or rejects it | Trigger automatic fixes | 4 |
| **Impact analysis** | Walks the dependency graph from a failed resource and lists affected services; a REST endpoint plus a read-only MCP tool | Bypass access rules | 5 |
| **Evaluation** | Compares reports with the ground truth and a rule-based baseline | Feed answers back to the agent | 5 |
| **Topology view** | Shows resources, dependencies, and impact in a web page | Replace a full monitoring UI | 6 |

## Example: the Phase 1 incident

A config change reduces the `order-service` database connection pool from 100 to 10. A few minutes later, its latency rises.

1. The agent receives a latency alert for `order-service`.
2. It gets the metrics and confirms when latency started to rise.
3. It gets the dependencies and checks whether another resource could be the cause.
4. It gets recent changes and finds the connection pool change just before the rise.
5. It writes a report that cites the evidence IDs from these results.
6. Code checks that every cited ID exists.

Example report (illustrative; the final format is set in step 1.5):

```json
{
  "root_cause": "Database connection pool reduced from 100 to 10",
  "root_cause_resource": "order-service",
  "affected_services": ["order-service"],
  "evidence_ids": ["ev-001", "ev-003"]
}
```

If the evidence is not strong enough, `root_cause` is `unknown`.

## Topology model

Resources belong to three layers: service, logical, and physical.

```
service -> pod -> node -> VM -> host -> switch
```

Two relationship types are kept separate:

- `depends_on`: one resource needs another, such as `order-service` and `payment-service`, or a host and its switch.
- `runs_on`: a resource is hosted by another, such as a pod on a node.

Every resource and relationship records its `source` and `last_seen_at`, so stale data can be flagged.

## Design rules

1. **One read path.** The agent, tools, and web view read data only through the REST API, so access rules cannot be bypassed.
2. **Read-only tools.** The agent can investigate but cannot change anything.
3. **Evidence IDs come from code.** The model can cite an ID but cannot create one. This proves the evidence exists, not that the conclusion is right; evaluation measures that.
4. **Security is not in the prompt.** Hidden fields are removed by the API before the model sees them.
5. **`unknown` is a valid answer.** A wrong root cause costs more than an honest "not enough evidence".

## Production hardening

Phase 7 adds timeouts and retries, structured logs, Prometheus metrics, tests in GitHub Actions, and Helm deployment to a local kind cluster. If the LLM fails, the agent returns `unknown`.

## Open decisions

- [x] Resource schema: one `resources` table for all layers, with `owner_team` as a column and other type-specific fields in JSON (step 1.2)
- [x] Reference time for deciding that a record is stale: the fixed `dataset_now` in `datagen/config.json` (step 1.2)
- [ ] How the caller's identity reaches the API before the gateway exists (Phase 3)
