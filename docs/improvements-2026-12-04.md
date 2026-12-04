# Measured reliability fixes — 4 December 2026

This update fixes reproducible privacy, authorization, retrieval and protocol defects. Measurements use disposable local state; existing user records and November evidence were preserved. The native suite passes **252 tests, zero failures and zero skips**, including the real HTTP process and isolated SDK checks. The source fingerprint was unchanged during that run.

## Before and after

| Check | Before | After | Scope |
| --- | --- | --- | --- |
| Complete redaction of repeated obfuscated emails | 1/19 | 19/19 | Same address with an invisible character inserted at each position; exact sanitized output checked |
| Cross-call pseudonym round-trip | Failed | Passed | Different people retain distinct tokens across calls in one session |
| Encoded document instructions detected | 1/6 | 6/6 | Plain, zero-width, URL, HTML, base64 and encoded-tag fixtures; four benign controls unchanged |
| Unauthorized internal-assessment disclosure | 2/2 affected identities | 0/2 | Public caller and developer outside the owning department; all four authorized reads still pass |
| Removed vector hits after shrinking a corpus | 2 | 0 | Three indexed fixture chunks replaced by a different single chunk |
| Vector hits after indexing an empty corpus | 3 | 0 | Empty means empty; it no longer retains the previous active corpus |
| BM25 median batch time on the curated corpus | 30.34 ms | 14.71 ms | 56 chunks, 225 queries per round, five alternating-order rounds; **2.06× faster** |
| BM25 common-term synthetic batch | 461.42 ms | 414.92 ms | 10,000 synthetic documents, 30 queries per round; **1.11× faster** |
| BM25 sparse-term synthetic batch | 599.94 ms | 1.80 ms | 10,000 synthetic documents, 90 queries per round; **333× faster for this sparse workload** |

BM25 rankings **and exact floating-point scores** match the publication snapshot for every measured query. The large sparse-term gain comes from avoiding scans of documents that contain none of the query terms. Common-term gains are much smaller. These are local component microbenchmarks with indexing excluded, not end-to-end request throughput or a production capacity claim. The postings index adds memory overhead alongside the retained term-frequency representation.

The legal-answer regression remains **211/211 excerpt answers source-verified**, with **84.9% expected-article relevance across 225 fixed questions**. The previously inspected 24-question set remains 20/24 expected-article matches, with 24 source-verified answers. These relevance numbers did not improve; the update preserves them while fixing other defects. The expectations are software-authored and do not establish independent legal correctness.

## Changes and compatibility

- PII matching now maps normalized positions back to the original input and covers overlapping sensitive spans. Repeated occurrences are handled independently. Pseudonym numbering continues across calls instead of restarting at one.
- Retrieved-document inspection checks normalized and encoded instructions. Three bounded normalization rounds include invisible characters and compatibility-width text. Encoded threats quarantine the whole chunk because normalized offsets cannot safely edit the original. Finite regression coverage is not universal injection resistance.
- Vector results are scoped to a content-addressed corpus snapshot. The active snapshot changes only after upload succeeds; an empty corpus publishes an empty registry. Old vectors remain stored but unreachable from the active snapshot. Snapshot cleanup is an operator storage task; this update does not delete existing vector history.
- Internal assessment details require ownership of the system's department or an appropriately cleared audit/compliance/admin role. Public registry visibility grants neither those details nor their count. Tool responses add `assessments_visible`; a withheld `assessments_count` is `null`, not a claim of zero records.
- BM25 visits only postings for matching terms and uses bounded top-k selection, preserving document-order tie breaking. Reindexing clears old postings.
- Trace reads scan physical lines from the end, stop after enough owner-matching records and tolerate malformed telemetry lines. The 10,000-record tail regression decodes only two records when requesting the latest two for that owner. Sparse-owner histories can still require scanning further back; memory includes the largest line. Audit-ledger verification still fails closed on corruption.
- REST and MCP searches share a 1–16,000-character query limit. Falsey non-object RPC parameters are rejected, and invalid request IDs are returned as `null`.
- Environment names must be exactly `development`, `test` or `production`; unknown names cannot silently skip production checks. A subprocess timeout regression uses minimal interpreter startup and a longer-lived child to avoid conflating slow interpreter startup with inherited-output-handle behavior.

## Reproduce and inspect

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m scripts.measure_hardening --implementation-ref cbbbbe9 --output artifacts/improvements/20261204/reproduced-before.json
.\.venv\Scripts\python.exe -m scripts.measure_hardening --output artifacts/improvements/20261204/reproduced-after.json
.\.venv\Scripts\python.exe -m scripts.evaluate_regression --output-dir artifacts/improvements/20261204/reproduced
```

The comparison uses commit `cbbbbe9` as its immutable baseline. Run component timing after other test processes finish. The native interpreter is the existing Python 3.13 environment with inherited system packages; advisory scans check the version locks, not an attestation of that interpreter's installed package set.

Evidence: [index](../artifacts/improvements/20261204/manifest.json), [before](../artifacts/improvements/20261204/before.json), [after](../artifacts/improvements/20261204/after.json), [role matrix](../artifacts/improvements/20261204/assessment-visibility.json), [full test output](../artifacts/improvements/20261204/complete-test-output.txt), [JUnit](../artifacts/improvements/20261204/complete-tests.xml), [source fidelity](../artifacts/improvements/20261204/source-fidelity.json), [fixed-question regression](../artifacts/improvements/20261204/fixed-question-regression.json), [advisory results](../artifacts/improvements/20261204/advisory-summary.json).

The first exploratory full-suite run had one subprocess-startup timing failure and 171 passes. Its raw `pytest-output.txt` and `tests.xml` remain alongside later passing runs; it is not presented as a production defect or silently removed. The final suite is `complete-tests.xml`.

## Hosted verification follow-up

The December [PR workflow](https://github.com/pavann19/KontextMCP/actions/runs/47312622680) passed **252 native-equivalent tests, 252 container tests and 39 integration checks**, with zero failures/skips and successful cleanup. Its source checksum matches the local run. The four-worker fixture workload completed **3,906 requests over 60.11 seconds with zero invalid responses**. Retained [CI evidence](../artifacts/ci/47312622680/summary.json) includes the raw workload samples, test results, retry/fault case and dependency audit. This hosted-runner measurement is not directly comparable to November's local-machine throughput and is not production capacity.

The local evidence directory above remains an immutable record of the earlier local session, including its then-blocked Docker/hosted status. The CI evidence is a separate later validation of the same code.

## Remaining verification

Fresh app, SDK and bootstrap advisory scans report no known findings for 91, 29 and 4 packages respectively. These do not replace an OS/container scan or establish absence of undisclosed vulnerabilities. The November container finding counts remain historical.

The [local Docker preflight](../artifacts/improvements/20261204/docker-preflight.json) remains blocked because the development machine's engine endpoint is unavailable; no local validation stack was started. The hosted workflow above completed its own disposable stack successfully. Desktop invocation, live Langfuse ingestion, independent legal review, external anchor custody, a fresh OS-image scan and long-duration production operation remain separate gaps.
