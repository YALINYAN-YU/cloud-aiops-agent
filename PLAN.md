# cloud-aiops-agent: Project Plan

An AI agent that investigates cloud infrastructure incidents. It gathers evidence through tools, suggests a likely root cause, lists the affected services, and cites evidence for every claim. An engineer confirms the cause and makes the fix.

This is a personal project. All data is synthetic.

## How we build it

We build a thin end-to-end version first, then thicken it one layer at a time.

- **Phase 1 is the minimal version.** One fault, the simplest version of each layer, working from alert to report.
- **Phases 2 to 6 thicken it.** Each phase adds one capability, and the end-to-end demo must still work afterwards.

**Current phase: Phase 1. Do not build anything from later phases yet.**

## Target architecture

```
Alert -> Agent (Python, LangGraph)
           -> Agent Gateway (Go)      [added in Phase 4]
             -> MCP tools (Python)
               -> REST API (Go)       [access control added in Phase 3]
                 -> MariaDB
```

- REST means HTTP + JSON. No gRPC.
- The agent and MCP tools never connect to MariaDB directly. All data access goes through the REST API.
- All agent tools are read-only.

## Scenario

A small e-commerce platform with order, payment, and inventory services.

**Phase 1 fault:** a config change reduces the `order-service` database connection pool from 100 to 10. A few minutes later, its latency rises.

---

## Phase 1: Minimal end-to-end version

### 1.1 Project setup
- [ ] Folder structure for the Go API, Python MCP tools, Python agent, and data generator
- [ ] Docker Compose with MariaDB
- [ ] `.env.example`, and a `.gitignore` that excludes `.env`

Done when: MariaDB starts with one command.

### 1.2 Minimal data
- [ ] Tables: `resources`, `dependencies`, `changes`, `metrics`, `alerts`
- [ ] Generator with a fixed random seed, about 10 resources, one fault
- [ ] A few unrelated changes, so the answer is not the only change in the table
- [ ] Ground truth in a separate file that the API, tools, and agent cannot read

Done when: one command loads the same data every time.

### 1.3 Minimal REST API (Go)
- [ ] Get a resource's upstream and downstream dependencies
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

## Phase 2: Data ingestion and validation

- [ ] Separate ingestion for the resource inventory, a sample Git config repo, and operational docs (Markdown runbooks)
- [ ] Change records come from real Git commits in the sample repo, not direct inserts
- [ ] Validation rules: missing owner, duplicate resource, dependency on a resource that does not exist
- [ ] Bad records go to a quarantine table with the reason
- [ ] Rerunning ingestion does not create duplicates
- [ ] Runbook search endpoint and MCP tool
- [ ] Grow to about 40 resources

Done when: every planted bad record is caught, and the Phase 1 demo still works.

## Phase 3: Role-based and field-level access control

- [ ] Roles: SRE, developer, contractor
- [ ] Role-based: developers only see resources owned by their team
- [ ] Field-level: owner and IP are hidden by role; secrets are hidden from everyone
- [ ] Rules live in a policy file and are enforced in the REST API, not in the prompt
- [ ] Permissions follow the user who made the request, not the agent
- [ ] Tests for every role, including access that must be denied

Done when: the same question returns different fields for each role, and hidden fields never reach the model.

## Phase 4: Agent Gateway

- [ ] One entry point between the agent and the MCP tools
- [ ] Authentication, and passing a verified user identity through to the API
- [ ] Tool allowlist and rate limiting
- [ ] Audit log: who, which tool, which arguments, when, allowed or denied

Done when: the agent can only reach tools through the gateway, and every call is logged.

## Phase 5: More faults and evaluation

- [ ] Node failure that affects several services (impact assessment)
- [ ] Bad `payment-service` release that causes `order-service` errors (root cause is upstream)
- [ ] Not enough evidence; the correct answer is `unknown`
- [ ] Several variations of each fault, so results are not based on four examples
- [ ] Metrics: root cause accuracy, affected service accuracy, evidence validity
- [ ] A simple rule-based baseline to compare with the agent

Done when: one command prints the evaluation results.

## Phase 6: Documentation and demo

- [ ] Architecture diagram
- [ ] Evaluation results, including the cases the agent got wrong and why
- [ ] Known limitations
- [ ] Short demo recording

## Out of scope for now

Slack notifications, automatic fixes, a web UI, and deployment to a real cloud.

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
