# ImpactGraph

**Know what breaks before you merge.**

An evidence-first full-stack change impact investigator. Rather than treating an LLM's guess as a diagnosis, ImpactGraph first maps changed files to a user-declared architecture, follows reverse dependencies, and ranks components for focused review. An optional AI summary explains the computed evidence.

## Quick start (zero external dependencies)

Requires Python 3.10+.

```bash
python -m impactgraph.server
```

Open http://127.0.0.1:8080. The synthetic commerce-platform demo loads automatically. Select a node to inspect its dependency chain, review the generated test checklist, and export a JSON report. Use Change input to upload or paste your own manifest and unified diff.

### Docker

```bash
docker build -t impactgraph .
docker run --rm -p 127.0.0.1:8080:8080 impactgraph
```

### AI explanation (optional)

Set an OpenAI API key in your server environment, not in frontend code or Git. Optionally set OPENAI_MODEL to a Responses API-compatible model (default: gpt-4.1-mini).

PowerShell:

```powershell
$env:OPENAI_API_KEY = "your-key"
python -m impactgraph.server
```

The browser checkbox must be explicitly enabled before analysis metadata is transmitted to OpenAI. Raw code and diffs are not transmitted; component identifiers, signal labels, scores and dependency chains are. API charges may apply. Without a key or if the request fails, the deterministic summary remains fully functional.

## Architecture

```mermaid
flowchart LR
    UI[Browser dashboard] --> API[Python HTTP API]
    API --> D[Unified diff parser]
    API --> M[Manifest validation]
    D --> G[Reverse dependency traversal]
    M --> G
    G --> R[Risk scoring and evidence chains]
    R --> T[Review checklist]
    R --> E[Optional AI explanation]
    E --> UI
    T --> UI
```

### Dependency manifest

Edges mean **consumer → provider**. Changing a provider propagates potential impact to consumers, transitively. Paths ending with "/" match a prefix; other paths are exact. Criticality is an integer from 1 to 5.

```json
{
  "nodes": [
    {"id":"api","label":"API","kind":"service","criticality":4,"paths":["api/"]},
    {"id":"web","label":"Web","kind":"frontend","criticality":3,"paths":["web/"]}
  ],
  "edges": [{"source":"web","target":"api"}]
}
```

Generate your diff from Git, for example:

```bash
git diff main...HEAD > change.diff
```

The demo is synthetic and contains no private code. It models 9 components and 2 changed files, including a changed payment signature and database schema. It demonstrates direct and transitive impact, including unaffected inventory.

### Generate a starter graph for Python projects

Run the scanner against a trusted local source directory. It parses Python imports with AST, never executes files, and outputs a file-level manifest. Review it for dynamic imports, non-Python services, API dependencies and criticality before use. It intentionally does not attempt runtime tracing.

```bash
python -m impactgraph.scan /path/to/local/repo > manifest.json
```

Upload the JSON and diff in Change input. Paths in the diff should be relative to the same scan root.

### Risk model

For a reachable node, score = clamp(42 − 10 × shortest impact depth + 8 × criticality + min(18, direct added/removed lines) + 7 × number of direct signal categories, 1, 100). Unreachable nodes score zero. High is 75+, medium 45–74, low 1–44. Signals are simple lexical indicators (schema, security, runtime and contract).

The graph uses breadth-first traversal over reversed edges, O(V + E), after file-to-component matching. Scores are review-priority heuristics, **not calibrated failure probabilities**, and cannot guarantee a safe merge. One shortest evidence chain is shown per component. Unmapped changed files are explicitly flagged. The graph reflects the supplied manifest, which can be hand-authored or generated for Python source with the starter scanner described below.

## API

| Method | Route | Purpose |
|---|---|---|
| GET | /api/health | Health and model configuration status |
| GET | /api/demo | Sample input |
| POST | /api/analyze | Compute evidence report |

POST body: `{"manifest":{"nodes":[...],"edges":[...]},"diff":"unified diff text","use_ai":false}`. Returns ranked nodes, edges, changes, unmatched paths, summary, test recommendations, limitations and explanation.

## GitHub pull request automation

This repository includes a **GitHub Actions PR review**. Every opened, updated, reopened or ready-for-review PR generates a Markdown impact review, posts or updates a single bot comment for same-repository PRs, writes a job summary and uploads JSON/Markdown artifacts. It uses the trusted base branch's .impactgraph.json and reads the PR diff only as data. No PR-head source is executed. No API key is needed.

To integrate another repository, copy the impactgraph Python package, .github/workflows/impact-review.yml and your architecture manifest into its trusted default branch. If the manifest is absent, a static Python scan of the base checkout is used. New components missing from the base map are flagged as unmapped; update the base manifest deliberately. The workflow uses GitHub's short-lived token scoped to contents:read and pull-requests:write. Fork PRs intentionally skip comments because their tokens are read-only; they still receive a job summary and artifacts. Verify repository/organization policies permit bot comments.

To run the exact PR review locally:

```bash
git diff main...HEAD > change.diff
python -m impactgraph.pr_report --diff change.diff
```

This creates impactgraph-review.md and impactgraph-report.json. The review is advisory, not a merge gate; AI is deliberately disabled for automated PRs to avoid transmitting repository metadata.

## Tests

```bash
python -m unittest discover -s tests -v
node --check static/app.js
```

GitHub Actions runs both checks on pushes and pull requests.

## Security and scope

- No uploaded repository code or diff is executed.
- Inputs are bounded and validated; frontend untrusted text is rendered using textContent.
- External AI is opt-in and receives reduced metadata only.
- The service binds to localhost by default. It has no authentication or multi-user persistence; do not expose it publicly without access controls and rate limiting.
- GitHub PR analysis is advisory and never applies patches. The optional scanner only maps static local Python imports. Analyses are ephemeral within the browser session and exportable as JSON.
- The included demo is illustrative, not a real incident or performance benchmark.

## Project structure

```
impactgraph/   Python HTTP server, analysis, scanner and optional AI
static/        Responsive dashboard (HTML/CSS/JS)
examples/      Synthetic architecture and diff
tests/         Engine and HTTP integration tests
.github/       Continuous integration
```
