# Implementation status and prioritized remaining work

## Observer sky charts, REWORK 2 — 3 December 2026

AST-SKY-001 REWORK 2 is complete locally, uncommitted in Mode B on the
recorded task branch at 0e96820. The owner's 3 December decision permits leaders.
R1 PolarSky handedness and R3 readable localized captions and their tests remain.
Star labels first try adjacent glyph positions; nearby free boxes receive short
straight 0.8 pt leaders, capped at 40 pt. Each leader starts at its label box,
ends on its own glyph edge and clears other glyphs (including hollow strokes)
and labels. Only labels without a leader require their own glyph to be nearest.
Longer names reserve space first; all boxes avoid glyphs, labels, markers, lines
and the plot margin. The 3% rule remains exclusive to constellation names.
Manifests record leader endpoints/length or omission reasons and obstacle counts.
Pilot Sirius and all six required FullSky names are labelled; all four examples
test every visible eligible HIP, label clearance, leader geometry and adjacency.

Verified this session: 85/85 default tests (40.337 s wall, <=60) and
85/85 dense (64.427 s); 58 decision/SVG + 20 CLI comparisons with zero
differences against the reverified round-1 baseline; capabilities byte-identical;
four examples repeat SVG/PDF bytes. Dense CLI medians: HorizonView 6.085418 s,
FullSky 9.827013 s, ratio 1.614846 <=2 (seven measured pairs after warm-up).
Verification uses process-local `OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1`;
default means `ASTRO_FULL_DENSE` unset. Tests, inputs and limits are unchanged.
No project or machine thread configuration was changed. The earlier unbounded
thread runs and timing failure are retained; all final CLI comparisons use the
same recorded limits for both scenes and the unchanged round-1 baseline bytes.
Python source remained frozen through verification. Performance work groups
candidate rows to exclude vertically disjoint glyphs, batches exact collision
tests and the same 36 spherical boundary iterations, measures layout
without drawing an empty canvas and skips reservations during export.

Evidence: `.tools/ast-sky-001/rework-2/` (commands, summary, labels, timings,
determinism, regression capture, capabilities and scope audit); pilot SVG/PNG/PDF
in `rework-2/pilot/`. Earlier evidence and handoffs are preserved. No Git writes,
network, installs, escalation or .NET command. Independent R2/reviewer .NET checks,
planner publication/AtlasAudit round-2 copy and owner visual acceptance remain.

## Observer sky charts, REWORK 1 blocked — 2 December 2026

R1 orientation corrections and R3 readable localization fallback are implemented
locally; three focused R1 tests pass. R2 adjacent-glyph placement is experimental:
pilot Sirius places, but mandatory FullSky bright labels cannot all satisfy the
specified fixed style, all-glyph clearance and nearest-glyph constraints. An
independent interval search excludes all box centres within ±100 px for Sirius,
Capella, Rigel, Betelgeuse and Aldebaran, with zero unresolved cells, even using
actual ink radii and ignoring lines/labels/margins. Evidence and exact commands
are in `.tools/ast-sky-001/rework-1/`. Owner constraint/scope decision required.
No full AC1–AC12 rerun or review-ready claim for this rework. Mode B, uncommitted
at the unchanged 0e96820 baseline; no Git writes/.NET/network/installs. Historical
round-1 evidence below does not certify this partial rework. See the latest
SESSION_HANDOFF and coordination record for the checkpoint and pending decision.

## Observer sky charts — 2 December 2026

AST-SKY-001 is implemented locally, uncommitted Mode B, at baseline `0e96820`
on `task/AST-SKY-001-observer-sky-charts`, for independent R2 review. Both
milestones are present: SkyView with landscape framing, overlays and measured
constellation labels; FullSky and both modes/hemispheres of PolarSky. These are
Python CLI scenes only. Capabilities and .NET/API/frontend contracts are unchanged.
The registry is integrated at this Git baseline; earlier entries below retain
their historical pre-integration status.

Scientific checks cover projection radius/conformality, exact catalogue-domain
membership, sampled/clipped arcs, AltAz parity, of-date polar spherical relations,
SOFA configuration at Prishtina/Sydney, true-pole altitude, Polaris, Sirius
culmination, grid/ecliptic frames, label extents and fallback, circumpolar regions,
coverage errors and deterministic export. The default/dense Python suites pass 80/80 each (57.738 s / 76.444 s wall).
Exact commands, environments and output are in the task evidence.
The 58 decision/SVG and 20 complete CLI-set regression reports zero differences;
capabilities stdout is byte-identical. All four new examples render with repeatable
SVG/PDF; Prishtina SkyView has SVG/PNG/PDF evidence. Dense FullSky median is
8.293731 s versus 5.234369 s HorizonView, ratio 1.584476, meeting the 2× limit.

Evidence: `.tools/ast-sky-001/` (baseline-files, commands, captures, comparison,
capabilities, determinism, timings, pilot-improved and scope audit).
.NET not run: reviewer. Reviewer verification/build/tests, planner publication
and AtlasAudit copy, owner visual acceptance and subsequent owner Git gates remain.
No dependencies, datasets, terminology, existing tests/examples, .NET or protected
renderer modules changed; astronomy adds one helper and preserves existing functions.

## Constellation registry — 1 December 2026

Blocked at the final coordination audit: EC main advanced during execution from
55ef5f0 through 181c178, which modifies AGENTS.md, PROJECTS.md and README.md.
The owner required all commits after reopen db8cb192 to touch only other projects'
task records. Work is preserved; owner reconciliation and reopening are required.

AST-ATLAS-REG-001 is implemented, uncommitted in Mode B at baseline
fd4718051de308a2d2dbe76378e26df28d6977c6 on its recorded task branch. The versioned
registry lists all 88 terminology/catalogue identities, retaining only the existing
five constellation patterns and Summer Triangle as legacy references. Python
validates and resolves both legacy and native definitions; code/capability sets
are generated for .NET validation and AI proposals. Native fixtures exercise
rendering, required labels and complete manifest provenance without adding real
line definitions. The new capability endpoint separates recognised identities,
line definitions, asterisms, scenes, projections and unavailable boundaries.
Code fields remain OpenAPI strings; existing definition response shapes remain.

Verified this session: 64/64 Python tests pass in default (40.073962 s wall,
limit 60 s) and ASTRO_FULL_DENSE=1 (52.888465 s wall) modes. A fresh-process
registry load takes 42.4651 ms (limit 50 ms). An earlier exploratory first load
was 75.6363 ms; five subsequent measurements were 37.1340–42.5460 ms.
The worktree-faithful baseline verifies all 25 renderer files against Git blobs;
the 58 decisions/SVGs and 20 CLI sets compare with zero differences, including
SVG, PNG, manifest and stdout bytes. Regeneration is covered by the Python suite.
The exact prescribed no-restore Release build passes (30.843338 s, zero warnings
and errors), including the new .NET tests. Prepared assets pass all 11 predicate
fixtures, 40 file fingerprints and 10 asset checks. No restore or dotnet test ran.

Evidence uses new `-rework-2` names under `.tools/ast-atlas-reg-001/`, including
commands-rework-2.jsonl, baseline-files-rework-2.json and differences-rework-2.json.
Earlier blocked-session and planner evidence is preserved. The existing Ollama
prompt-bound assertion now reads the generated-list instruction field with
GetValue(null), replacing its assumption that the old whitelist was constant.
All other existing test files remain unchanged. The OpenAPI addition was generated
offline from the new DTOs, preserving existing snapshot bytes; live snapshot drift,
endpoint byte tests, .NET parity and independent regression are reviewer checks.
No frontend, dependency, protected dataset or astronomical calculation change.
Independent R2 review and all commit/merge/push gates remain outstanding.

## Controlled star display name — 30 November 2026

AST-TERM-002 implements amended A3 for chart label text only. HIP 4427 resolves
to Tiansi in en and sq; Cih remains the catalogue geometry name and a historical
terminology alias. IAU authority/adoption metadata is separate from Albanian
linguistic approval; status stays `international`, terminology stays version 1.
Only labels that use an override add manifest `labelSources`, ordered after
`outputs` and before optional `publication`. Scientific results, hashing,
catalogue data, selection thresholds and placement rules remain unchanged.
Verified this session: 53/53 tests pass in default (39.080 s wall, limit 60 s)
and full-dense (36.332 s wall) modes. New tests cover all other catalogue HIP
fallbacks, metadata, catalogue hash, forced en/sq SVG text, provenance order,
unchanged geometry/hash/science and label clearance. All 24 baseline renderer
files pass worktree-faithful Git blob verification.
The 58 chart decisions/SVGs and 20 CLI sets compare with zero differences,
including SVG/PNG/manifest/stdout bytes. Scope checks and `git diff --check`
pass; catalogue and requirements diffs are empty. Per-command evidence is in
`.tools/ast-term-002/commands.jsonl`; comparison details are in `differences.json`.
The task remains uncommitted in Mode B at baseline ffe98d8 (which already includes
AST-PUB-001). Independent review, .NET pass-through tests and visual acceptance
remain pending. No API, frontend, dependency or production label-selection change.

## Publication export, rework verification — 30 November 2026

AST-PUB-001 retains the opt-in CLI PDF export and closed publication metadata
schema. Requirements and installed pinned versions are unchanged.
The owner-approved baseline-v2 fixture copies 20 unchanged files byte-for-byte
from the working tree and obtains only __main__.py through git cat-file --filters;
all 21 files match their baseline blob IDs. The old archive fixture and captures
remain evidence of the invalid comparison described in review finding F-01.
Fresh baseline-v2 and working captures report zero differences for 58 chart
decision/SVG cases and 20 CLI cases, including complete SVG, PNG, manifest and stdout
bytes. No input, output, hash semantics or production code was changed for rework.
Both Python suites pass 50/50: default 28.097 s wall (limit 60 s), full dense
36.006 s wall. End-to-end PDF checks confirm identical geometry/science and
SVG/PNG bytes, repeatable PDF bytes, embedded TrueType without Type3, MediaBox
481.88976 x 700.15748 pt, opt-in publication fields,
caller rights values, metadata errors with exit 2/ScientificError, and resolved
DejaVu Sans font hashes. Dense-horizon CLI medians over seven alternating pairs
after warm-up are 4.785105 s default and 5.730370 s with PDF:
ratio 1.197543, overhead 19.754% (limit 25%).
Evidence is under `.tools/ast-pub-001/`: commands.jsonl, baseline-v2-record.json,
differences-v2.json, environment-audit-v2.json, pdf-acceptance-v2.json and timings.json.
The optional full_cli.py 58-case expansion was not run; it is not used as evidence.
Changes remain uncommitted in Mode B. Planner publication, independent review
and reviewer .NET checks remain pending. This records verification facts only.

## Label-placement performance — 28 November 2026

AST-ATLAS-PERF-001 caches text bounds per alignment and vectorises overlap calculations
inside `draw_chart`, retaining candidate order, scoring, fallback and connector rules.
All 58 comparison renders have identical label decisions, scientific records and SVG bytes;
the 20 CLI examples also retain identical manifests outside `outputs` and identical SVG/PNG.
The fresh 28 November capture/compare confirms zero differences against the saved baseline.
Historical alternating seven-run dense medians are 4.423 s locally, 8.168 s at `beb93aa`
and 3.964 s at `09131397`; all reference timing checks pass. Timing was not rerun after
the test-only extension. The approved per-render catalogue HIP sets in two dense tests
preserve every assertion. The default eight-case dense subset passes 39 tests in
24.890 s test / 29.777 s wall time, meeting the 60 s target; `ASTRO_FULL_DENSE=1`
passes 39 tests (32 dense cases) in 31.684 s test / 35.489 s wall time. Both pin
TEMP/TMP to task scratch. The previous default-suite time blocker is resolved.
The coordination task holds evidence and the fresh checkpoint for independent review.
Changes remain uncommitted under Mode B. .NET builds/tests and independent review
were not run by the executor.

## Atlas figure standard — 17 November 2026

Round-4 rework adds a leader where a label is at least as close to another
plotted magnitude-4-or-brighter star as to its own star. Edge-clamped labels
are measured again at their final position before distance and ambiguity checks.
The existing 20 pt leader rule and deterministic fallback remain in force.

Round-3 presentation rework keeps every required star label within the plot and
ties distant labels to their plotted stars with leader lines. Candidate placement
uses display-coordinate bounds and distances, nearby positions first, and a
bounded best-effort fallback. Scientific points and selection are unchanged.

AST-ATLAS-001 updates renderer drawing for existing charts and diagrams. Approved
Albanian terminology is read from `renderer/catalogs/terminology-v1.json` at draw
time; unapproved entries use the recorded English or international fallback.
Localized titles, star labels, dated figure annotations, compass/scale/magnitude
elements and source/method notes are presentation only. The AngularSeparation
diagram names its two rays in HIP request order. Existing angle geometry remains
to scale and has no schematic badge. The A4 portrait canvas is 170 × 247 mm;
PNG is 300 DPI. The scientific catalogue, calculations, request/response schema,
geometry and manifest scientific fields are unchanged. Print/editorial and HYG
publication licensing acceptance remain open.
Catalogue attribution appears only where catalogue stars are used. J2000 identifies
static chart positions and the angular-separation reference; dated positions carry
no J2000 method label. Static, horizon and computed Polaris figures retain approved
method descriptions; teaching, separation and schematic diagrams omit a repeated
method line. Dense star labels use a bounded best-effort placement so valid renders
do not fail. The scale bar uses the centre plate scale exactly; fractional elevation
uses the language decimal separator, and magnitude legends respect the request limit.

## Controlled atlas terminology catalogue — 17 November 2026

AST-TERM-001 adds the [terminology catalogue](../../renderer/catalogs/terminology-v1.json)
and [editorial guide](../atlas-terminology.md) as reference data. Wave 1 entries carry
the owner's recorded approvals; unresolved wording and implementation details remain open.
At the AST-TERM-001 checkpoint no renderer or scientific catalogue code changed;
AST-ATLAS-001 subsequently added renderer read access to the terminology catalogue.

## Model comparison and atlas evaluation — 17 November 2026

The completed [Qwen3 model comparison](../qa/ollama-qwen3-model-comparison-2026-11-17.md)
and [atlas chart evaluation](../qa/atlas-chart-evaluation-2026-11-17.md) are recorded as QA
evidence. No product code changed. qwen3:4b is a research candidate only.

Original checkpoint: **27 October 2026**, with later updates from 4 November 2026 in the
sections immediately below. This is an evidence inventory, not a release certificate.

## Local Ollama chart-proposal pilot — 13 November 2026

AST-AI-002 adds an opt-in Development-only Ollama provider through the sibling AI-Framework
adapter. It uses the same chart schema, grounding, validation, review, budget ledger and
error semantics as Azure, with zero-price usage entries. Startup rejects non-loopback
endpoints, insufficient context and an Ollama timeout no longer than the application
deadline. Azure remains the only configured provider for other environments. The live
Qwen3 1.7B safety evaluation is recorded in the [QA result](../qa/ollama-qwen3-1.7b-chart-evaluation-2026-11-13.md).
AST-AI-002 was committed as `ad530e4`, fast-forwarded into `master` and pushed on
13 November 2026 after independent R2 review (APPROVE WITH MINOR NOTES). AST-AI-003
(14 November 2026, frontend `a4278933f9ba798b2badaa6a4622664ea8977a98`) made the Studio privacy notice provider-neutral. No product-readiness decision has been made.

## AI budget ledger — 11 November 2026

AST-AI-001 adds a product-owned SQLite reservation ledger and routes chart proposals through
AI-Framework metering. Enabled AI now requires a positive monthly budget and configured model
prices; disabled AI requires none. Budget denial is 429 and other metering denial is 503.
Costs are estimates from reported tokens and operator prices, not a provider billing cap.
The work was committed as `f8f5f88`, fast-forwarded into `master` and pushed on
11 November 2026. Verification and
remaining limits are recorded in the dated session handoff and coordination task record.

## AI chart proposals — 4 November 2026

Implemented the approved first AI feature across AI-Framework, backend and web. The shared
interface/Azure adapter are separate from retrieval; Astro owns proposal validation and
limits; Studio provides explicit review/apply without automatic rendering. Coordinates/time
remain explicit form inputs. AI is disabled by default; enabling requires a compatible Azure
deployment and credentials. Bedrock structured support, captions, RAG and image generation
remain future work. General Framework and scientific Python geometry are unchanged.
Read [setup, limits and evaluation scope](../ai-chart-proposals.md).

Verification passed: 58 Astro .NET tests, 36 AI-Framework tests, 42 frontend tests and 58
browser checks (50 mocked/eight real API), plus contract/static/format/build checks. Provider
responses are simulated; actual science rendering is exercised separately. Review screenshots
are explicitly fixture-backed. Details are recorded in the session handoff. Live Azure/model quality,
independent scientific/human acceptance and deployment remain separate outstanding checks.

## Repository checkpoint preparation — 4 November 2026

The user requested review, commit and push of both repositories. Fresh checks passed:
44 .NET tests, 25 Python tests, 37 frontend tests, Python dependency consistency,
generated-contract drift, workspace typecheck, lint, formatting, frozen-lockfile validation
and the web production build. Isolated readiness/capabilities/OpenAPI probes also passed.
All 48 browser checks passed (40 mock-backed and eight real-API across both layouts),
and Android/iOS scaffold exports passed; native device/runtime acceptance remains open.
Frontend Git is initialized on `main` against the existing frontend origin; backend keeps
`master`. Ignore rules and explicit contract line endings support safe, reproducible
checkpoints. The October sections below retain their original historical evidence.

## API-contract milestone — 27 October 2026 (latest at the original checkpoint)

The user approved and the implementation now delivers all five API priorities: published
OpenAPI, generated frontend types, coordinate-specific errors, dependency readiness/runtime
capabilities and scene metadata in history. Details and regeneration instructions are in
[the API contract](../api-contract.md) and frontend
[workflow](../../../AstroIllustrator.Frontend/docs/07-api-contract.md).

Fresh results: **29 Core + 15 API/process .NET tests**, **25 Python tests**, **37 frontend
unit/component tests**, and **48 browser checks** (40 mock-backed, eight real-API, both
desktop/narrow). Generated-output/provenance drift, workspace typecheck, zero-warning lint
and production build passed. The final browser run used the production build with an isolated
local proxy; earlier dev-server runs hit Chrome resource/suspended-network errors and are not
passing evidence. Explicit discovery reload was added after the suspend incident exposed a
recovery gap; it retains drafts and never resubmits renders. Numeric field errors keep stable
labels through aria-describedby. The old 42/36 counts below belong to the previous checkpoint.

No database migration, scientific geometry change, shared-framework adoption, native delivery
or deployment was introduced. Backend output was isolated because the user's normal API
binaries were locked. Restart the normal backend/frontend to load the new code. Independent
science/print, manual screen-reader/Albanian editorial acceptance and secured hosting are next.

## Previous: six-area web stabilization review

The user requested verification and fixes across forms/recovery, Studio layout, history,
observers/exports, accessibility/layout/language and milestone closure. Current evidence is in
the [review and screenshot record](../../../AstroIllustrator.Frontend/docs/06-web-stabilization-review.md).
The local functional checks passed: **36 unit/component tests**, **42 browser checks** with
real API enabled (34 mocked, eight real-API), four focused keyboard/cancel rechecks, workspace
typecheck, zero-warning lint, formatting and production build. Additional real pagination,
Albanian geometry-invariance and SVG/PNG preview checks passed. Six screenshots are retained
in frontend `docs/qa/2026-10-27/`. Native/cloud/backend standalone suites were not rerun.

Fixed: cached scene labels beside history IDs; distinct cancelled styling; readable controls
and larger preview; collapsible assumptions with visible warnings; mobile-independent pending/
error/cancel feedback; non-obstructing completion feedback; failure text without error codes;
retained observer edits after failed delete; stale preset save errors; associated field error
descriptions. Backend source and scientific calculations are unchanged. One detail GET per
visible history row is the documented temporary trade-off for absent summary metadata.

The local web stabilization review is complete with explicit remaining limits: human
screen-reader/editorial/usability acceptance, backend coordinate-specific errors, scientific
print/accuracy review, OpenAPI/capability reporting and secured/native delivery. Earlier
verification tables and counts below preserve baseline history; use this section and the
linked review for the current checkpoint.
The original context-preservation task was read-only. A subsequent launcher change added
frontend `scripts/pnpm.cmd` without dependency installation or application behavior changes.
Fresh launcher checks are recorded below; historical app suites were not rerun.

## Launcher update: 26 October 2026

Implemented `scripts/pnpm.cmd` beside the unchanged PowerShell wrapper. It checks for local
Node/pnpm, runs from the repository root and forwards arguments/exit codes with scoped PATH.
Verified from another working directory: pnpm 10.28.2, Node 24.22.1, a quoted argument, exit
code 7 and unchanged caller PATH/location. Vite started on temporary port 5190 and served
HTTP 200; the task-owned server was stopped. Startup required a sandbox-external retry after
esbuild access was denied inside the sandbox. No machine execution policy was changed.

## Evidence legend

Latest fix (27 October): removed the Studio mapping from generic `observer` validation errors
to Latitude. Group errors remain in the error banner; only explicit coordinate field keys
can mark individual inputs. The backend still returns a combined WGS84 error, so the current
response cannot pinpoint Longitude. No client-side astronomy rules or backend changes were
introduced. A new mock-backed browser regression passed on desktop and narrow layouts,
including longitude 181 rejection and successful retry after correction. This does not
constitute a new real-backend validation run or rerun of the historical full browser suite.
Fresh workspace typecheck, zero-warning lint and web build passed. The build needed an
approved sandbox-external retry after esbuild access denial. Browser checks used installed
Google Chrome because the default Playwright headless executable was absent; nothing was
downloaded.

- **S**: actual source inspected in this task.
- **H**: actual execution recorded earlier in the accessible conversation; not rerun now.
- **U**: direct user screenshot/statement, with its limited scope.
- **P**: proposed/discussed only.

“Implemented and verified” below identifies the verification kind. A broader claim such as
production-ready, independently certified scientific accuracy, live cloud operation or native
device acceptance requires evidence that does not currently exist.

## Implemented and verified

| Capability                                                                        | State/evidence                        | Relevant source or record                                                                                      |
| --------------------------------------------------------------------------------- | ------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| Layered .NET/Python backend                                                       | S; real API used historically H       | `src/{AstroIllustrator.Core,AstroIllustrator.Infrastructure,AstroIllustrator.Api}`, `renderer/astro_renderer/` |
| Backend liveness on 5188                                                          | S/H/U; user displayed Healthy         | `Api/Program.cs`, `/health/live` screenshot                                                                    |
| Supported discovery endpoints                                                     | S/H                                   | `Api/Program.cs`; frontend dashboard/catalog                                                                   |
| Schema 2.1 relevant-payload validation                                            | S/H                                   | `Core/IllustrationValidator.cs`, `renderer/astro_renderer/contracts.py`, request examples/client tests         |
| Single ORI/UMI, multiple constellations, Summer Triangle and Horizon rendering    | S/H                                   | `charts.py`; real-API browser journey scenarios                                                                |
| Six supported template/mode diagram combinations                                  | S/H                                   | `diagrams.py`, discovery definitions, real-API scenarios                                                       |
| UTC/local time and DST rejection/selection                                        | S/H                                   | `ObserverTime`, `contracts.py`; DST browser journey                                                            |
| Synchronous lifecycle/error persistence                                           | S/H for exercised cases               | `RenderJobService.cs`, `Persistence.cs`; full lifecycle test source also exists                                |
| SQLite startup migrations/history                                                 | S/H for normal API persistence/reopen | `Persistence.cs`; migration upgrade test source inspected, not freshly executed                                |
| Observer CRUD/duplicate-name errors                                               | S/H                                   | `ObserverPresetEndpoints.cs`, `features/observers.tsx`, browser scenarios                                      |
| SVG/PNG/manifest delivery and SHA-256 verification                                | S/H                                   | `PythonRendererClient.cs`, renderer entry point, real-API artifact checks                                      |
| Web Dashboard/Studio/Catalog/Library/job detail                                   | S/H                                   | `apps/web/src/app.tsx`, `features/`                                                                            |
| Shared client packages and temporary source-derived adapter                       | S/H                                   | `packages/{contracts,api-client,design-tokens,shared-utils}`                                                   |
| Versioned editor draft/reset, locale separation, actual-payload finite validation | S/H                                   | draft schema/request builder, web component/browser checks                                                     |
| Preview zoom/pan/keyboard controls, safe artifact URLs and downloads              | S/H                                   | `features/job-view.tsx`, api-client; tested browser flows                                                      |
| English/Albanian resources and responsive layouts                                 | S/H for tested views                  | `apps/web/src/locales/i18n.ts`, resources/CSS; editorial review pending                                        |
| Client failure/cancel feedback and draft preservation                             | S/H                                   | Studio/API client; mocked error and cancellation tests                                                         |
| Workspace checks and web build                                                    | H                                     | Prior formatting/lint/typecheck/unit/build runs; not executed by this task                                     |
| Android/iOS JavaScript bundle exports                                             | H only for export                     | `apps/mobile`; does not establish runtime/mobile feature completion                                            |

### Exact historical frontend verification record

- **33 unit/component tests**, across five files (client/request builder, draft/feedback,
  domain-neutral helpers).
- **28 Playwright checks** across desktop 1280×900 and narrow 390×844 Chromium projects.
  The set mixed mock-backed UX/failure tests and opt-in real-API tests.
- Real API journeys included **11 supported scene/mode scenarios**, artifact MIME/hash
  checks and downloads, reopen/reload, observer CRUD, and an explicit DST overlap case.
- Frozen offline dependency install, formatting, zero-warning lint, workspace/tool/E2E
  type checking and web build passed earlier.
- Android and iOS Expo exports passed earlier. No emulator/simulator/device execution.
- Ignored QA screenshots exist under frontend `.tools/`; they are local historical evidence.

The integrated tests used an isolated frontend `.tools/integration-workspace`, copied
renderer/catalog inputs, existing backend assembly and existing Python environment on port 5199. They did not use the user's normal database/artifact workspace. Historical task-owned
servers were stopped then; this does not describe which user servers are running now.

Backend .NET/Python test **source** was inspected (Core contracts/lifecycle, API/migrations,
process bridge, Python renderer/extended scenes). The full backend suites were not freshly
executed during this documentation task; no new backend pass count is claimed. Existing
backend validation documents remain records of their own earlier checks.

## Implemented but requiring improvements

| Area                       | Improvement / verification still needed                                                                                                                                 |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Local startup              | `scripts/pnpm.cmd` now avoids unsigned PowerShell execution. Versions, arguments, exit status, caller environment and HTTP startup were verified; README/setup updated. |
| Studio usability           | Preview, controls, feedback and disclosures were improved and locally checked. Fine chart typography and independent usability/print acceptance remain open.            |
| Library/history            | Summary scene metadata now provides labels without per-row reads. Unknown history keeps generic labels/IDs; existing fields remain compatible.                          |
| Manual DTOs                | Generated OpenAPI types and drift checks are now implemented; runtime response validation remains a separate risk-based improvement.                                    |
| Error/capability reporting | ProblemDetails, precise coordinate keys, runtime bounds and readiness are implemented. Readiness is not per-request scientific validity.                                |
| Response validation        | Client has typed casts and output safety checks, not comprehensive runtime response validation. Decide risk-based coverage.                                             |
| Scientific/export quality  | Independent reference/tolerance review, print legibility/fonts, licensing/attribution packaging and Albanian editorial review.                                          |
| Accessibility              | Automated checks and keyboard fixes exist; manual screen-reader/contrast/usability coverage remains.                                                                    |
| Hosting                    | Development proxy works; preview/production routing, TLS, CORS and access control require explicit setup.                                                               |
| Existing documentation     | Older backend README/integration milestones lag frontend reality; this context directory records that discrepancy.                                                      |

## Partially implemented

| Area                  | Existing part                                                            | Missing part                                                                          |
| --------------------- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------- |
| Native app            | Expo tabs/shared wrapper/tokens, compatible packages, bundle exports     | Forms/API/history/drafts/localization/share/location permission and device acceptance |
| Scientific acceptance | Deterministic pipeline, reference-oriented tests, assumptions and hashes | Broad independent external review and declared end-to-end accuracy acceptance         |
| Release automation    | Local checks, frontend CI workflow file; 4 Nov push recorded (see note)  | Backend CI workflow, evidence of hosted CI runs, release/deployment                   |
| Reproducibility       | Pinned snapshots, request/geometry/output hashes, library provenance     | Cross-environment guarantees and accepted publication/print workflow                  |

Note: the 4 November push of both repositories is a historical record from the session
handoff. On 7 November 2026 the local remote-tracking refs `origin/master` (`1b11142`) and
`origin/main` (`4640c56`) pointed at those checkpoint commits as of their last fetch; the
remote itself was not freshly queried.

## Planned but not implemented

- Authentication/authorization, public/test hosting controls, deliberate TLS/CORS/device access.
- Functional mobile MVP, permissions, native share and platform runtime testing.
- Sun/Moon/planet ephemerides, solar time, conjunctions and event discovery.
- Broader AI astronomical interpretation, grounded explanations/captions, scenery generation
  and Bedrock structured support. Only the narrower chart-description proposal/review
  capability, with an Azure OpenAI provider, is implemented locally (4 November, disabled by
  default, not live-verified; see above).
- General Framework references or runtime integration. AI-Framework Core/Azure is
  source-referenced by the chart-proposal feature since 4 November.
- Projects/collections/accounts, atlas/PDF/batch, durable workers/progress/server cancellation.
- AR and other speculative capabilities from the broader vision.

## Blocked or requiring clarification

There is **no access blocker** to this documentation task: all four repositories were available.
These are unresolved choices, not excuses to stop ordinary authorized web work:

- Scene metadata now comes from summaries; per-row reads are removed. User-defined naming/
  projects remain a future product decision.
- Which scientific tolerances/independent reviewer and print acceptance define “ready”?
- Which test hosting/authentication model and intended audience precede external sharing?
- Frontend versioning/publication policy. Its Git repository exists on `main` with `origin`
  (4 November); no package or deployment has been published.
- Native delivery priority and available Android/iOS device/tooling ownership.
- Further AI use cases, the live Azure deployment/model, operator budgets/monitoring and
  recorded live evaluations. The first use case (chart proposals) and first provider (Azure
  OpenAI) were decided on 4 November.
- Ephemeris source and event definitions before planet/conjunction implementation.

Do not label any of these as approved implementation merely because a roadmap was discussed.

## Recommended implementation order

### Priority 1: stabilize the working web MVP

1. **Complete:** frontend `scripts/pnpm.cmd` selects existing local tooling and preserves
   arguments/exit status; startup and setup docs were checked. No execution-policy changes.
2. Manually smoke-test supported scenes/modes with the real API; confirm the distinct UTC,
   local time, DST gap/overlap, empty-sky and scientific rejection behavior.
3. Exercise validation/network/server/cancel states and draft restoration/reset across scenes.
4. Improve Studio preview readability and presentation of lengthy provenance/details.
5. Improve scene identification in history without fabricating absent summary metadata.
6. Confirm observer create/edit/delete/conflict and actual SVG/PNG/manifest downloads.
7. Review desktop/narrow layouts, keyboard/focus/reduced motion and en/sq wording manually.
8. Run relevant regression checks/build, record precise evidence and refresh docs/handoff.

These substeps were recommended in conversation. Step 1 is now implemented and checked.
Steps 2–8 have now received local functional verification and frontend improvements in the
six-area review above. Human screen-reader/editorial/usability and independent science/print
acceptance remain open; do not equate local checks with a production release gate.

### Later priorities

2. **Implemented and verified:** OpenAPI, generated client types/drift checks, precise
   coordinate errors, capabilities/readiness and history metadata. Broader versioning/auth/
   deployment policies remain separate decisions.
3. Independent science, export/print/editorial and accessibility acceptance; run alongside
   contract work rather than postponing scientific correctness until after AI.
4. Secured reachable test environment with deliberate access/TLS/CORS/device networking.
5. Functional native MVP and real-device verification on the stable contract.
6. Backend ephemerides/solar-time foundation, then rigorously defined event discovery.
7. **Implemented locally (4 November), not live-verified:** narrow chart-description
   proposal/review. Grounded explanations, with evaluations, remain.
8. Optional artistic layers and larger atlas/project/PDF/batch/durable-job features as needed.

This is a product recommendation, not a rigid technical dependency graph. AI for supported
scenes can be moved forward after foundations 1–3 by explicit prioritization; mobile and
planetary calculations are not prerequisites for that narrow use case.
