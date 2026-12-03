# AudienceGraph AI

**Agentic GraphRAG for customer audience intelligence — a Real-Time CDP companion reference implementation.**

Discover multi-hop relationships across audiences, pseudonymous profiles, behavioral events, products, campaigns and channels. Quantify consent-eligible overlap, produce evidence-grounded affinity and cross-sell hypotheses, and prevent activation by design. Independent portfolio project; not an Adobe product or endorsed integration.

## Visual overview

![AudienceGraph AI agentic GraphRAG architecture](docs/graphics/architecture.svg)

![Typed audience knowledge graph and temporal consent records](docs/graphics/knowledge-graph.svg)

## Architecture

```mermaid
flowchart TD
    A[Dashboard / FastAPI] --> B[Authentication and purpose scope]
    B --> C[Versioned tenant graph snapshot]
    C --> D[Temporal edges and current consent intersection]
    D --> S[LangGraph supervisor]
    S --> P[Affinity subgraph]
    S --> O[Overlap subgraph]
    S --> X[Cross-sell hypothesis subgraph]
    P --> E[Evidence replay evaluator]
    O --> E
    X --> E
    E -->|One bounded retry| S
    E -->|Pass| G[Aggregate suppression and synthesis]
    E -->|Repeated failure| F[Fail closed]
    G --> L[Optional LLM evidence selection]
    L --> H[Revision check and audit digest]
    H --> I[Aggregate graph dashboard]
    J[Adobe segment definitions API] -. Read-only metadata .-> A
```

The graph uses typed, temporal adjacency lists over a pinned SQLite snapshot; no Neo4j service is needed. Native LangGraph compiles three specialist subgraphs with narrow outputs and a list-of-predecessors join. The local engine executes the same specialists serially. There is no unconstrained LLM planner. Lexical resolution identifies an audience when no explicit ID is supplied; ambiguous questions require an explicit selection. The workflow is a bounded fixed-plan system, with optional LLM evidence selection rather than an unrestricted conversational agent.

## Quick start

Python 3.11+ recommended. Run from this directory:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-local.txt
cp .env.example .env
python -m audiencegraph.keys
```

Copy the printed `AUDIENCE_KEYS=...` line into `.env` (replace the placeholder). Keep the printed plaintext admin and analyst keys private. Load the configuration and run:

```bash
set -a; source .env; set +a
uvicorn audiencegraph.api:create_app --factory --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Enter the generated admin key and click **Load synthetic demo (admin)**. This replaces the selected tenant's graph. Select Loyal customers and High purchase intent, choose analytics, and run. Connect using the analyst key for read-only queries. Disable `ENABLE_DEMO` outside the demonstration environment. Never use real data before completing the deployment controls in `docs/OPERATIONS.md`.

### Native LangGraph / Docker

After configuring `.env` above:

```bash
docker compose up --build
```

Or install `requirements.txt` and set `WORKFLOW_ENGINE=langgraph` before launching Uvicorn. Native mode requires installed LangGraph. Docker is a single-host loopback deployment, not HA production infrastructure.

## Example: multi-hop audience reasoning

```mermaid
flowchart LR
    A[Loyal audience] --- P[Eligible pseudonymous profiles]
    P --> E[Camera view events]
    P --> F[Lens view events]
    E --> C[Cameras]
    F --> L[Lenses]
    C -->|Related product| L
    L -->|Related product| B[Camera bags]
    P --- H[High purchase intent audience]
```

This is an aggregate schematic, not individual profile data. The synthetic snapshot has 30 profiles and three audiences. The sample analysis at 2026-01-01 compares Loyal with High purchase intent for the analytics purpose:

| Metric | Recorded result |
|---|---:|
| Loyal eligible profiles | 17 |
| Camera-view affinity | 17 / 17 |
| Lens-view affinity | 9 / 17 |
| Shared eligible profiles | 10 |
| Union | 25 |
| Jaccard overlap | 40% |
| Camera-to-lens opportunity | 8 |
| Lens-to-bag opportunity | 9 |

### Audience intelligence dashboard

![Recorded audience metrics and overlap](docs/graphics/audience-overlap.svg)

![Product affinity chart](docs/graphics/product-affinity.svg)

![Graph-derived cross-sell hypotheses](docs/graphics/cross-sell.svg)

The graphics visualize the recorded synthetic example; they are not live dashboard screenshots. The overlap diagram is schematic.

These counts are derived from synthetic data and represent observed relationships, not conversion forecasts. Campaign evidence with a small complement is suppressed.

```bash
python -m examples.run
```

See `examples/sample_result.json` for actual recorded output.

## API

```bash
export URL=http://127.0.0.1:8000
export ADMIN='your-generated-admin-key'
export ANALYST='your-generated-analyst-key'
curl -s -X POST "$URL/v1/demo" -H "X-API-Key: $ADMIN"
curl -s "$URL/v1/audiences" -H "X-API-Key: $ANALYST"
curl -s -X POST "$URL/v1/intelligence" -H "X-API-Key: $ANALYST" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Which products are associated with loyal customers?","audience":"loyal","compare_to":"intent","purpose":"analytics"}'
```

| Method | Endpoint | Role |
|---|---|---|
| GET | `/health` | public |
| POST | `/v1/demo` | admin, demo enabled |
| POST | `/v1/graph` | admin, replace snapshot |
| GET | `/v1/audiences` | authenticated |
| POST | `/v1/intelligence` | authenticated and authorized purpose |
| GET | `/v1/adobe/definitions` | admin, designated Adobe tenant |

OpenAPI schema: `/openapi.json`. Ingestion accepts the typed `Snapshot` contract (`nodes`, `edges`, `consents`). Relationships are validated against endpoint types. Temporal edges use half-open validity intervals. Consent uses most recent status at requested time AND present time from the latest supplied snapshot. Missing consent denies eligibility. This is a local consent model, not a substitute for Adobe policy enforcement or legal review.

## Adobe Real-Time CDP adapter

The read-only adapter calls the documented Adobe Experience Platform Segmentation Service endpoint `GET https://platform.adobe.io/data/core/ups/segment/definitions?limit=50` with an access token, API key, IMS organization and sandbox headers. Configure `AEP_TENANT`, `AEP_ACCESS_TOKEN`, `AEP_CLIENT_ID`, `AEP_ORG_ID`, and `AEP_SANDBOX`. The endpoint returns only the first page of segment IDs/names; it does not fetch profiles, segment memberships, or import them into the graph automatically. Actual profile/event/consent normalization must be implemented and reviewed for your AEP XDM schemas. No PQL execution, segment creation, destination activation, or production Adobe data is included.

Official reference: https://experienceleague.adobe.com/en/docs/experience-platform/segmentation/api/segment-definitions

## GraphRAG and model grounding

The deterministic retrieval engine traverses audience → profile → event → product; audience → profile → campaign → channel; and audience → profile → event → product → related product. It deduplicates profiles and returns aggregate evidence records with relationship path schemas and result-local IDs. It does not expose raw customer paths or source records. Overlap is set-based, and small cells/complements are suppressed. The model optionally ranks up to three already-verified evidence IDs using an OpenAI-compatible endpoint. Configure `LLM_API_KEY`, `LLM_MODEL` and optional trusted `LLM_BASE_URL` only after a data-handling review. The model cannot change counts or add facts; malformed results fall back safely. The query text and aggregate evidence are transmitted to the provider when enabled. Do not enter personal or confidential data. Without a model key, synthesis is deterministic.

## File guide

| File | Responsibility |
|---|---|
| `models.py` | Typed entities, edges, consent and time validation |
| `graph.py` | Temporal adjacency index, lexical resolution, multi-hop retrieval and overlap |
| `workflow.py` | Supervisor, three parallel specialist subgraphs, replay evaluation, synthesis |
| `llm.py` | Optional validated evidence ranking |
| `store.py` | Tenant isolation, snapshot revision and audit digest |
| `adobe.py` | Read-only Adobe segment metadata |
| `api.py` | REST API, role/purpose scope and security headers |
| `keys.py` | Generate demo keys and hashed config |
| `demo.py` | Synthetic customer intelligence graph |
| `web/` | Responsive interactive dashboard |
| `tests/` | Regression tests and optional LangGraph parity |


```bash
python -m pytest -q
python -m compileall -q audiencegraph
node --check web/app.js
```

## Google Ads engineering — repository-specific visual design gallery

Consent-aware aggregate GraphRAG; existing snapshot and affinity/overlap workflow. The following ten diagrams are independent design proposals, not claims of implemented Google connectors or measured performance. Conceptual data inputs: Google Ads segment metadata, GA4 aggregate events, BigQuery consented cohorts.

### Adaptation strategy for the current repository

The current typed snapshot, temporal adjacency index and deterministic analytics are the reusable core. Add a separate Google read-only adapter, a versioned aggregate feature contract and an account-to-tenant mapping; do not replace the existing Adobe adapter or imply access to Google user lists.

Google integration references: [Google Ads reporting](https://developers.google.com/google-ads/api/docs/reporting/uireports) · [GA4 Data API](https://developers.google.com/analytics/devguides/reporting/data/v1). These are proposed adapter contracts; live data access and field compatibility must be validated separately.

### 01. Cohort-aware retrieval

![AudienceGraphAI: Cohort-aware retrieval](docs/graphics/google-ads/01-system-architecture.svg)

**What this graphic shows:** Audience resolution is lexical and ambiguous inputs require explicit selection. Proposed Google metadata joins use aggregate cohort keys, not user identifiers.

**Reading the diagram:** Read query → resolve audience → pin revision → traverse affinity → suppress small cohorts → cite evidence. The flow represents proposed processing or decision dependencies, not external API execution.

**Step-by-step workflow:** Resolve a question and audience against allowed identifiers; reject ambiguous names. Pin the snapshot, traverse audience→eligible cohort→event→product, deduplicate, then select aggregate evidence and suppress small cells.

**How to adapt the current repository:** Reuse graph.py and models.py for traversal and validation. A new Google metadata importer must translate audience IDs to explicit, authorized cohort mappings before store.py commits a revision.

**Outputs, failure handling and validation:** Return counts, paths and revision IDs; test ambiguous audience labels, stale revisions and denied-purpose requests.

### 02. Typed audience graph

![AudienceGraphAI: Typed audience graph](docs/graphics/google-ads/02-knowledge-graph.svg)

**What this graphic shows:** Audience-to-cohort membership, product affinity and campaign targeting are time-bounded. Consent must be valid at event time and review time; edges do not imply Google supplies member-level data.

**Reading the diagram:** Audience · Cohort · Product · Campaign · Channel · Consent record. Links are conceptual associations; use the accompanying text for direction and semantics.

**Step-by-step workflow:** Represent audiences, campaigns, product categories and consent records as distinct types. Membership and event edges carry validity periods; targeting edges only describe intended campaign configuration.

**How to adapt the current repository:** Extend the existing typed graph model with account-scoped Google resource names and provenance; keep actual cohort membership in an approved first-party aggregate contract.

**Outputs, failure handling and validation:** Reject orphan edges, overlapping incompatible intervals and cross-tenant references; verify no raw member path leaks.

### 03. Affinity and overlap fan-out

![AudienceGraphAI: Affinity and overlap fan-out](docs/graphics/google-ads/03-agent-workflow.svg)

**What this graphic shows:** Specialists emit narrow typed outputs. Evaluation waits for all branches; replay checks counts and suppresses small or complementary cohorts.

**Reading the diagram:** Snapshot → affinity analyst / parallel alternative: overlap analyst / parallel alternative: cross-sell analyst → evidence replay → synthesize. The flow represents proposed processing or decision dependencies, not external API execution.

**Step-by-step workflow:** Supervisor pins the graph and dispatches affinity, overlap and cross-sell subgraphs. Each produces its own typed result; the join waits for all three. Replay checks numeric evidence before synthesis.

**How to adapt the current repository:** Reuse workflow.py's existing list-of-predecessors join and optional llm.py evidence ranking. Introduce Google-specific metric context in the state without changing deterministic counts.

**Outputs, failure handling and validation:** Exercise out-of-order completion, failed branch and one retry; answer only when all required evidence passes.

### 04. Temporal consent intersection

![AudienceGraphAI: Temporal consent intersection](docs/graphics/google-ads/04-data-pipeline.svg)

**What this graphic shows:** Historical permission alone does not authorize present analysis. Denied or unknown consent excludes the relevant cohort from the proposed aggregate workflow.

**Reading the diagram:** Event-time eligibility → current eligibility → intersect → minimum cohort → report. The flow represents proposed processing or decision dependencies, not external API execution.

**Step-by-step workflow:** At requested time resolve historical consent, then re-evaluate current consent and purpose. Intersect eligible sets, apply thresholds to counts and complements, and emit only permitted aggregates.

**How to adapt the current repository:** Retain existing graph.py temporal consent logic; a new ingestion adapter must populate authoritative consent from permitted first-party records, not assume Ads metadata grants consent.

**Outputs, failure handling and validation:** Test revoked, expired, missing and conflicting consent; verify small-group suppression before the LLM receives any data.

### 05. Overlap matrix interpretation

![AudienceGraphAI: Overlap matrix interpretation](docs/graphics/google-ads/05-governance.svg)

**What this graphic shows:** Compute overlap on permitted aggregate membership inputs. Shared segment definitions alone are not evidence of shared membership; small cells are suppressed.

**Reading the diagram:** Eligible audience A · Eligible audience B · Shared eligible cohort · Suppressed cell · Distinct reach. Links are conceptual associations; use the accompanying text for direction and semantics.

**Step-by-step workflow:** For eligible A and B calculate |A∩B| and |A∪B|; Jaccard equals intersection divided by union. Check distinct reach and suppress small cells or complements.

**How to adapt the current repository:** Reuse existing set-based overlap implementation for approved synthetic or consented membership inputs; Google audience report totals alone cannot recover intersection.

**Outputs, failure handling and validation:** Verify disjoint, identical and empty sets; guard zero denominator and compare results to known fixtures.

### 06. Evidence replay and abstention

![AudienceGraphAI: Evidence replay and abstention](docs/graphics/google-ads/06-evaluation.svg)

**What this graphic shows:** A deterministic evaluator recomputes the cited evidence and numeric overlap. Optional language model wording cannot override failed evidence checks.

**Reading the diagram:** Evidence IDs → pinned revision → count replay → compare → retry once → abstain. The flow represents proposed processing or decision dependencies, not external API execution.

**Step-by-step workflow:** Take result-local evidence IDs and revision, re-run the bounded traversal/count, compare reported values, and retry once if inconsistent. Fail closed after repeated failure.

**How to adapt the current repository:** Reuse the deterministic evaluator and optional LLM evidence selector. Add source row checksums and import timestamps so Google-derived evidence can be independently replayed.

**Outputs, failure handling and validation:** Corrupt count, remove a citation or change revision; evaluator must reject rather than let a model repair numbers by invention.

### 07. Affinity decision example

![AudienceGraphAI: Affinity decision example](docs/graphics/google-ads/07-use-case.svg)

**What this graphic shows:** A synthetic retail example illustrates an audience-to-product path. It yields a hypothesis for human review, not a targeting action or estimated lift.

**Reading the diagram:** High-intent cohort → product affinity → candidate campaign → consent filter → review. The flow represents proposed processing or decision dependencies, not external API execution.

**Step-by-step workflow:** For a synthetic high-intent cohort, trace product views and related categories, check affinity and overlap, apply consent/suppression, and create an analyst-facing campaign hypothesis.

**How to adapt the current repository:** Reuse the existing affinity and cross-sell specialists. Add a Google campaign metadata association and export a recommendation with evidence, not an activation request.

**Outputs, failure handling and validation:** Validate that the suggested category is supported by a graph path; mark any inferred lift as unknown.

### 08. Google data mapping

![AudienceGraphAI: Google data mapping](docs/graphics/google-ads/08-cloud-deployment.svg)

**What this graphic shows:** The conceptual adapter separates campaign metadata from authorized aggregate outcomes. Verify reporting granularity and permitted use before building any live integration.

**Reading the diagram:** Ads audience resource → approved metadata mapping → aggregate graph → GA4 outcomes → BigQuery evidence. The flow represents proposed processing or decision dependencies, not external API execution.

**Step-by-step workflow:** Fetch allowed Google Ads resource metadata with validated GAQL, GA4 aggregate reports and authorized BigQuery cohort summaries. Normalize account IDs, dates and metric grain, then stage and validate a snapshot.

**How to adapt the current repository:** Add a separate adapter alongside adobe.py; use store.py's atomic revision import. Map Ads identifiers and GA4 dimensions explicitly rather than equate platform audiences.

**Outputs, failure handling and validation:** Reconcile totals with source reports; test pagination, quotas, partial imports, duplicate records and incompatible grains.

### 09. Aggregate privacy threat model

![AudienceGraphAI: Aggregate privacy threat model](docs/graphics/google-ads/09-domain-controls.svg)

**What this graphic shows:** Reject unauthorized access and prevent membership inference through suppression and purpose restrictions. Audit only aggregate results and necessary provenance.

**Reading the diagram:** Unscoped request · Small cohort · Stale consent · Cross-tenant edge · Evidence leakage. Links are conceptual associations; use the accompanying text for direction and semantics.

**Step-by-step workflow:** Identify leakage through cross-account edges, repeated small-cohort queries, stale consent and evidence payloads. Deny unauthorized access and audit aggregate decisions.

**How to adapt the current repository:** Extend API purpose checks and store tenant scoping with rate limits, query-budget controls and aggregate-only exports; avoid storing identifiers in traces.

**Outputs, failure handling and validation:** Test differencing attacks, cross-tenant IDs and stale permission; ensure denial responses do not reveal membership.

### 10. Audience evaluation plan

![AudienceGraphAI: Audience evaluation plan](docs/graphics/google-ads/10-domain-validation.svg)

**What this graphic shows:** Measure retrieval path accuracy, aggregate count reproducibility and policy refusal behavior on synthetic fixtures. No performance benchmark is claimed.

**Reading the diagram:** Labeled affinity paths → exact overlap fixtures → suppression tests → consent changes → regression gate. The flow represents proposed processing or decision dependencies, not external API execution.

**Step-by-step workflow:** Construct small synthetic graphs with known affinity paths, counts and revocation events; run native and local modes, compare results and replay audit digests.

**How to adapt the current repository:** Extend existing tests with mocked Google report fixtures and adapter contract tests. Evaluate retrieval separately from numeric counting and narrative grounding.

**Outputs, failure handling and validation:** Measure path recall, exact count match, policy refusal and citation validity; set release thresholds before live trials.

