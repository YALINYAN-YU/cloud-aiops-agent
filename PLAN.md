# cloud-aiops-agent: Project Plan

An AI agent that investigates cloud infrastructure incidents. It gathers evidence through tools, suggests a likely root cause, lists the affected services, and cites evidence for every claim. An engineer confirms the cause and makes the fix.

This is a personal project. All data is synthetic.

## How we build it

We build a thin end-to-end version first, then thicken it one layer at a time.

- **Phase 1 is the minimal version.** One fault, the simplest version of each layer, working from alert to report.
- **Phases 2 to 8 thicken it.** Each phase adds capability, and the end-to-end demo must still work afterwards.
- **Phases 1 to 5 are core. Phases 6 to 8 are extensions.**

**Current phase: Phase 1. Do not build anything from later phases yet.**

## Target architecture

```
Alert -> Agent (Python, LangGraph)
           -> Agent Gateway (Go)      [added in Phase 4]
             -> MCP tools (Python)
               -> REST API (Go)       [access control added in Phase 3]
                 -> MariaDB

Web topology view (Cytoscape.js) -> REST API   [added in Phase 6]
```

- REST means HTTP + JSON. No gRPC.
- The agent and MCP tools never connect to MariaDB directly. All data access goes through the REST API.
- All agent tools are read-only.
- The agent never applies fixes. An engineer approves or rejects each root cause analysis (RCA) report.

## Topology model

Three layers, designed in from the start:

| Layer | Resources |
|---|---|
| Physical | hosts, racks, switches |
| Logical | VMs, Kubernetes clusters, nodes, pods |
| Service | services, databases |

- Nodes (resources) and edges (dependencies) both carry metadata, `source`, and `last_seen_at`.
- `depends_on` and `runs_on` are separate relationship types.
- Relationships cross layers, for example: service -> pod -> node -> VM -> host -> switch.
- "Node" in that chain means a Kubernetes node.

## Scenario

A small e-commerce platform with order, payment, and inventory services.

**Phase 1 fault:** a config change reduces the `order-service` database connection pool from 100 to 10. A few minutes later, its latency rises.

---

## Phase 1: Minimal end-to-end version (core)

### 1.1 Project setup
- [ ] Folder structure for the Go API, Python MCP tools, Python agent, and data generator
- [ ] Docker Compose with MariaDB
- [ ] `.env.example`, and a `.gitignore` that excludes `.env`

Done when: MariaDB starts with one command.

### 1.2 Minimal data
- [ ] Tables: `resources`, `dependencies`, `changes`, `metrics`, `alerts`
- [ ] `resources` records layer, type, and metadata; `dependencies` records relationship type (`depends_on`, `runs_on`) and metadata
- [ ] Every resource and dependency stores `source` and `last_seen_at`
- [ ] Generator with a fixed random seed and fixed timestamps, about 20 resources across all three layers, one fault
- [ ] At least one complete chain from a service down to a switch
- [ ] A few unrelated changes, so the answer is not the only change in the table
- [ ] Ground truth in a separate file that the API, tools, and agent cannot read

Done when: one command loads the same data every time.

### 1.3 Minimal REST API (Go)
- [ ] Get a resource's upstream and downstream dependencies, with layer, relationship type, and metadata
- [ ] Get recent changes for a resource
- [ ] Get metrics for a resource in a time window
- [ ] Basic unit tests

Done when: a person can find the root cause using only `curl`.

### 1.4 Minimal MCP tools (Python)
- [ ] Three read-only tools, one per endpoint
- [ ] Each tool result gets an evidence ID, assigned by code and not by the model

Done when: each tool can be called and tested without the agent.

### 1.5 Minimal agent (Python, LangGraph)
- [ ] Input: one alert
- [ ] Simple tool-calling loop with a maximum number of steps
- [ ] Output: JSON with root cause, affected services, and evidence IDs
- [ ] Code check that every cited evidence ID exists
- [ ] Return `unknown` when there is not enough evidence

Done when: the agent handles the connection pool alert from start to finish.

### 1.6 End-to-end check
- [ ] One command runs the full demo
- [ ] Compare the report with the ground truth
- [ ] README with setup steps and a sample report

Done when: a new user can clone the repo and run the demo from the README.

---

## Phase 2: Data ingestion, validation, and drift detection (core)

- [ ] Separate ingestion for the resource inventory, a sample Git config repo, and operational docs (Markdown runbooks)
- [ ] Change records come from real Git commits in the sample repo, not direct inserts
- [ ] Validation rules: missing owner, duplicate resource, dependency on a resource that does not exist
- [ ] Bad records go to a quarantine table with the reason
- [ ] Rerunning ingestion does not create duplicates
- [ ] Runbook search endpoint and MCP tool
- [ ] Observed state: a synthetic snapshot of what is running, separate from the Git config
- [ ] Drift detection: compare declared config (Git) with observed state, and report each difference (missing, unexpected, or changed)
- [ ] Data freshness: flag resources and dependencies not seen recently, based on `last_seen_at`
- [ ] Grow to about 40 resources

Done when: every planted bad record, drift, and stale record is reported, and the Phase 1 demo still works.

## Phase 3: Role-based and field-level access control (core)

- [ ] Roles: SRE, developer, contractor
- [ ] Role-based: developers only see resources owned by their team
- [ ] Field-level: owner and IP are hidden by role; secrets are hidden from everyone
- [ ] Rules live in a policy file and are enforced in the REST API, not in the prompt
- [ ] Permissions follow the user who made the request, not the agent
- [ ] Tests for every role, including access that must be denied

Done when: the same question returns different fields for each role, and hidden fields never reach the model.

## Phase 4: Agent Gateway and human review (core)

- [ ] One entry point between the agent and the MCP tools
- [ ] Authentication, and passing a verified user identity through to the API
- [ ] Tool allowlist and rate limiting
- [ ] Audit log: who, which tool, which arguments, when, allowed or denied
- [ ] Human review: an engineer approves or rejects the RCA report on the command line
- [ ] A report stays pending until that decision, and each decision is logged

Done when: the agent can only reach tools through the gateway, every call is logged, and every RCA report gets a recorded approve or reject decision.

## Phase 5: Impact analysis, more faults, and evaluation (core)

- [ ] Impact (blast radius) tool: given a failed component, walk the dependency graph and list affected services (REST endpoint and read-only MCP tool)
- [ ] The walk crosses all three layers, handles cycles, and follows Phase 3 access rules
- [ ] Node failure that affects several services (impact assessment)
- [ ] Bad `payment-service` release that causes `order-service` errors (root cause is upstream)
- [ ] Not enough evidence; the correct answer is `unknown`
- [ ] Several variations of each fault, so results are not based on four examples
- [ ] Metrics: root cause accuracy, affected service accuracy, evidence validity
- [ ] A simple rule-based baseline to compare with the agent

Done when: one command prints the evaluation results.

## Phase 6: Web topology view (extension)

- [ ] Simple web view of the topology (Cytoscape.js), reading only from the REST API
- [ ] Drill down from service layer to logical and physical layers
- [ ] Links from a resource to its related alerts and runbooks
- [ ] Same role-based and field-level rules as the API

Done when: a person can start at an alerting service, drill down to its switch, and open the related alerts and runbooks.

## Phase 7: Production hardening (extension)

- [ ] Timeouts and retries
- [ ] The agent returns `unknown` if the LLM fails
- [ ] Structured logs
- [ ] Prometheus metrics: latency, tool calls, token usage
- [ ] GitHub Actions runs the tests on every push
- [ ] Helm deployment to a local kind cluster

Done when: tests pass in GitHub Actions, the demo runs on kind, the metrics can be read, and a simulated LLM failure returns `unknown`.

## Phase 8: Documentation and demo (extension)

- [ ] Architecture diagram
- [ ] Evaluation results, including the cases the agent got wrong and why
- [ ] Known limitations
- [ ] Short demo recording

## Out of scope for now

Slack notifications, automatic fixes, any web UI beyond the topology view, deployment to a real cloud, and deep network modeling (BGP, VXLAN).

---

## Working rules for Claude Code

1. Work on one numbered step at a time. Show a plan and wait for approval before writing code.
2. Stop and ask before deciding table schemas, fault design, validation rules, access policy, or the agent prompt. Offer options with trade-offs; the project owner decides.
3. Choose the simplest solution that meets the "Done when" line. Do not add extra features or dependencies.
4. Run the tests and show the real output before calling a step done.
5. After each step, explain the core code in simple terms: what it does and why it is designed this way.
6. Do not run `git commit` or `git push`. The project owner does this.
7. Never commit API keys. Fake secrets in the data must look clearly fake, such as `FAKE_PASSWORD_1`.
8. After a step is approved, tick its boxes here. Update "Current phase" only when the whole phase is done.
