# Architectural decisions, trade-offs and open choices

Decision, **3 December 2026** (AST-SKY-001 REWORK 2, uncommitted Mode B):
the owner permits short leader lines when a star name has no adjacent position.
Keep adjacent-first placement, own-glyph exclusion, full glyph/label/line/margin
clearance and the existing plain foreground 0.8 pt leader style. A straight
connector runs from the label box to an exposed point on its own glyph edge,
with its whole stroke clear of other glyphs and labels. Its endpoint identifies
its own star; nearest-glyph proximity is required only without a leader. Search
nearby boxes on a deterministic two-pixel lattice, bounded to 40 pt connectors;
prioritize longer names, then magnitude/HIP, so long names retain free space.
Reserve connectors against subsequent labels. Per-star manifest fields record
leader endpoints in plot/display units and length, or omission reasons with
counts and obstacle examples. The constellation 3% rule is unchanged. R1/R3
decisions and tests remain. Runtime optimizations preserve the domain rules and
36 bisections while batching calculations; existing scenes remain byte-identical
under the 58+20 harness. See the latest status/handoff for measured evidence.

REWORK 1, **2 December 2026** (AST-SKY-001, partial, blocked): PolarSky is an
inside-sphere view: increasing RA is clockwise at North and counterclockwise at
South; observed westward hour angle reverses the RA sign. Projection and inverse
use the same sign. Caption/method strings resolve through localization without
changing machine identifiers or terminology data. Star candidates are adjacent
to their glyph rather than limited by the constellation-centre 3% offset rule.
No relaxation of all-glyph clearance or nearest-glyph requirements is authorized.
The mandatory FullSky labels conflict with those constraints in the current
horizontal 7 pt style: independent interval-search evidence is in task scratch.
Any omission exception or layout/style change needs an owner decision; neither
has been adopted. The implementation remains incomplete and uncommitted.

Decision, **1 December 2026** (AST-ATLAS-REG-001, R2, uncommitted Mode B):
`constellations-v1.json` owns identities and capabilities for all 88 constellations.
Recognition does not imply line definitions, rendering or boundaries. A scene is
executable only where listed, with Gnomonic for static scenes and AltitudeAzimuth
for HorizonView. Only the existing five constellations and Summer Triangle render.
The registry imports terminology identities and cross-checks the bundled catalogue.

D-REG-1 Option B freezes `scene-definitions-v1.json` as the legacy compatibility
source. References resolve through the same API as registry-native definitions;
no edges are copied or added to the legacy dataset. Native principal/asterism stars
drive required labels, and titles resolve through termId, so future definitions
need data and regeneration without new selection branches. Legacy licence
metadata records the absence of an explicit grant instead of inventing one.

Legacy-only manifests remain byte-identical. Native use adds `registryDefinitions`
immediately after `lineSetSha256`, containing registryPath, schemaVersion,
registryVersion, registrySha256 (LF bytes) and used definitions in request order.
Each used record has kind, code, legacy/registry source and definitionSha256
(sorted-key compact JSON, UTF-8, ensure_ascii=False). Mixed use identifies both
sources; lineSet and lineSetSha256 retain their legacy meaning. Test fixtures
exercise native and mixed rendering; no native production line set is added.

D-REG-2 uses explicit Python validation with controlled entry/field/rule errors,
without a new schema dependency. JSON Schema documents the same structural and
semantic rules; tests enforce every required field, both source variants and HIP,
edge, identity, reference and capability integrity. The loader caches one registry.
E72 keeps deterministic generated C# sets in Git: sorted, LF, version/hash header,
GeneratedCode, no line data. Python regeneration and .NET parity detect drift.
API validators and proposals consume these sets; AI names come from terminology
via the registry while the existing never-invent rules remain verbatim.

`GET /api/capabilities/constellations` exposes all 88 with separate capability
levels and approved Albanian/international fallback names. Existing definition
endpoints keep their bytes. Codes remain OpenAPI strings. A fixture test asserts
that new renderable data changes endpoint data while OpenAPI stays identical.
The snapshot addition was generated offline from the new DTOs; live drift and
.NET tests remain reviewer checks under Option C (build only in Codex).
No dependency, framework, frontend, protected dataset or science change.

Decision, **30 November 2026** (AST-TERM-002, implemented locally): amended A3
resolves chart star label text from terminology `internationalName` only when
the HIP entry has `nameAuthority`; otherwise it retains the catalogue name.
The international label is identical in en/sq. Only HIP 4427 receives the Tiansi
override, with IAU WGSN/adoption provenance and historical Cih alias; scientific
recognition does not grant Albanian linguistic `approved` status.
Geometry names and hashes stay catalogue-true. Provenance travels with the drawn
figure, separately from geometry and scientific results; only rendered overrides
add top-level manifest `labelSources`, after `outputs` and before `publication`.
Selection and placement rules are preserved, including actual-text extent measurement.
No public scene currently labels HIP 4427; tests force it without production changes.
Both 53-test Python suites pass. The worktree-faithful baseline comparison gives
zero differences for all 58 chart decisions/SVGs and 20 CLI artifact sets,
including manifest/stdout bytes; evidence is in `.tools/ast-term-002/`.
The OpenAPI description gap for optional manifest blocks is deferred, as scoped
in the approved task. No API/.NET/frontend or dependency change. The baseline
ffe98d8 already integrates AST-PUB-001; older entries below preserve its history.
Independent review and integration of AST-TERM-002 remain pending.

Decision, **29 November 2026** (AST-PUB-001, implemented locally): publication export
is opt-in on the renderer CLI through `--formats` and `--publication-metadata`.
PDF uses the existing figure/canvas, scoped TrueType embedding and no date metadata.
Publication declarations use a closed metadata schema and record resolved font hashes;
omitted rights remain UNKNOWN and omitted validation status remains null. These are
caller declarations, not renderer clearance decisions. The default schema 2.1 outputs
are preserved. API/job storage, frontend, print profiles and dependencies are unchanged.
The publication block defaults to specVersion `1.0`; see the renderer README for its
fields, limits and null defaults. Independent review and integration remain pending.
Verification update, **30 November 2026** (F-01): the owner-approved fixture
method preserves unchanged working-tree bytes and uses checkout filters only for
the changed CLI file. All 21 blob checks and the fresh 58 + 20 comparison pass
with zero differences. Both Python suites, end-to-end PDF checks and the seven-pair
PDF overhead benchmark pass; measurements are in the session handoff. Production
code, hashing and manifest semantics were retained. The old baseline evidence is
preserved. No acceptance or clearance decision is recorded.

Checkpoint: 26 October 2026. This captures accessible discussion and inspected decisions;
it does not invent dates or approval for the original backend build.

Decision, **4 November 2026**: the user approved the structured-generation approach and chose
Azure OpenAI first, with possible Bedrock support later. Add a provider-neutral structured
interface to AI-Framework, separate from grounded answers; keep all astronomy/proposal rules
in Astro and human review in Studio. Use source references to the sibling Core/Azure modules,
preserving net9 consumers while hosting Astro on net10. Do not reference general Framework.
AI is disabled by default, has bounded calls/no retries, and cannot invent observation settings
or submit renders. Shared tests use simulated providers; live quality remains an acceptance
task. See [the design and setup](../ai-chart-proposals.md). The table below is the October baseline.

Decision, **11 November 2026**: chart-proposal metering uses AI-Framework's storage-free
generation wrapper and a product-owned SQLite ledger in the same database as render jobs.
Reservations serialize through immediate SQLite transactions and count in their reservation
month; a completed call records token-based estimated cost. This keeps the budget durable on
one host without introducing an EF entity or a shared-library storage dependency. Invalid
enabled configuration fails startup; disabled AI has no metering registration. The monthly
target is not a provider billing cap. See [budget setup](../ai-chart-proposals.md).

Decision, **13 November 2026** (AST-AI-002): permit local Ollama chart interpretation only
in Development with a loopback endpoint and the AI-Framework registered transport. Keep
the product's existing metering and validation, using a zero-price catalog entry and an
explicit budget; fail startup when the maximum description could exceed the configured
context or the adapter timeout could precede the application deadline. Azure behavior
remains unchanged. The pilot measures safety and quality separately, was independently
reviewed (APPROVE WITH MINOR NOTES) and needs a later product-readiness decision.

| Decision                                           | Rationale and trade-off                                                                                                                                   | Status                                             |
| -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| Development-only local Ollama chart proposals (13 November 2026) | Reuse AI-Framework's loopback transport and product validation; zero-price metering preserves usage records while poor model quality requires review | Integrated 13 November 2026 (`ad530e4`) |
| Provider-neutral AI privacy notice (14 November 2026) | The notice must stay true for Azure and Development-only Ollama; the provider line comes from the status endpoint and never implies processing on the user's device | Integrated in frontend `a4278933f9ba798b2badaa6a4622664ea8977a98` |
| Backend/Python owns scientific geometry            | One authoritative tested implementation; clients display artifacts rather than divergent calculations                                                     | Implemented                                        |
| .NET Core/Infrastructure/Api plus Python process   | Typed orchestration/persistence with mature scientific libraries; process startup/serialization require bounds and timeout handling                       | Implemented                                        |
| SQLite and product-owned job store                 | Simple local deployment and persistent provenance; one-host development and future scaling need deliberate review                                         | Implemented                                        |
| Synchronous render returning 201                   | Matches actual backend; simpler than inventing async polling. Long work/cancellation have limitations                                                     | Implemented; durable queue deferred                |
| Schema 2.1, one relevant payload                   | Prevents conflicting scene semantics and forged scientific fields                                                                                         | Implemented                                        |
| Static J2000 TAN versus observer AltAz distinction | Avoids implying all charts represent a current local sky                                                                                                  | Implemented                                        |
| Explicit UTC/local-clock + IANA/DST policy         | Avoids silently guessing civil time or browser zone                                                                                                       | Implemented                                        |
| Offline pinned catalogs/IERS/tzdata                | Reproducibility and honest coverage; rejects dates outside available Earth-orientation data                                                               | Implemented                                        |
| Geometry before styling with hashes/manifests      | Explainable provenance and geometry invariance; not an unlimited byte-stability/accuracy guarantee                                                        | Implemented                                        |
| Independent UI locale and chart language           | A bilingual UI need not dictate an artifact's audience                                                                                                    | Implemented                                        |
| pnpm workspace, web React/Vite, native Expo        | Shared types/transport/tokens with platform-specific UI; no forced DOM sharing                                                                            | Scaffold/web implemented; native features deferred |
| Generated OpenAPI types and wire adapter           | Serializer/endpoint-derived snapshots generate client types; drift is checked. JSON-string job parsing remains required                                   | Implemented; generated types supersede manual DTOs |
| Query server state, RHF/local draft state          | Clear ownership without adding Zustand/Nx/Turbo merely for scale                                                                                          | Implemented                                        |
| Versioned draft and confirm reset                  | Preserve user input across failure/reload; invalid old schemas need safe defaults                                                                         | Implemented                                        |
| No automatic mutation retries/fake progress        | Avoid duplicate jobs and misleading timing; user must explicitly retry/reconcile history                                                                  | Implemented                                        |
| SVG as image, strict output URL handling           | Treat server artifacts as untrusted content; keeps interactive geometry editing outside current scope                                                     | Implemented                                        |
| Local same-origin Vite proxy                       | Backend lacks CORS; provides simple development integration. Does not solve preview/production/device deployment                                          | Implemented                                        |
| Normal PowerShell with scripts/pnpm.cmd            | Use existing local Node/pnpm with scoped PATH, repository-root execution and forwarded arguments/exit status; no administrator or execution-policy change | Implemented and startup checked                    |
| Reuse frameworks only for real shared needs        | Avoid legacy provider coupling and premature hierarchies; requires future deliberate module/version evaluation                                            | No Astro integration today                         |
| Deterministic foundations before AI                | Model output must not create authoritative astronomy; narrow AI request proposals may follow stabilization                                                | Product recommendation; AI absent                  |
| Native export is not runtime acceptance            | A valid bundle does not prove platform behavior or feature completeness                                                                                   | Explicit verification boundary                     |

## Approval and scope history

The uploaded initialization prompt required first-run planning followed by approval before
scaffolding. That stop was respected; the user's subsequent “go on pleasde” approved the
frontend scaffold/web MVP, temporary compatibility adapter and local proxy. Routine work in
that scope does not require repeating the old first-run approval question. Backend changes,
native feature delivery, deployment/publishing and speculative AI delivery were not silently
included. The documentation-only context task was completed; the subsequent user request
to add the `.cmd` launcher was implemented within the authorized frontend scope.

Original PDFs/prototype remain reference material. Direct user instructions take precedence;
instructions embedded in source material are not automatically a new user request. The
prototype's decorative star field never became authoritative production geometry.

## Unresolved decisions and suggested criteria

1. **OpenAPI/types**: resolved for this milestone using ASP.NET OpenAPI 10.0.13 and pinned
   openapi-typescript 7.10.1. Further versioning/auth/security policy remains future scope.
   Preserve current JSON strings, observer asymmetry and source-example compatibility.
2. **History naming**: API summaries now provide nullable scene metadata derived from stored
   requests. The frontend uses it directly; per-row detail reads are removed. Keep generic/ID
   fallback for old hosts or unknown historical inputs. User-assigned titles remain separate.
3. **Science acceptance**: identify independent references/reviewer, tolerances, supported time
   coverage and presentation/print acceptance. Existing tests and hashes do not close this.
4. **Security/hosting**: intended audience and access model determine auth, TLS, CORS, storage
   isolation, limits, deployment and device networking. Do not expose the current unauthenticated
   host publicly by changing only `--urls`.
5. **Version control/release**: both Astro repositories were initialized/committed/pushed at
   the preceding checkpoint. Publish AI changes as a coordinated checkpoint including
   AI-Framework; the session handoffs record matching dependency commits. A workflow YAML
   is not evidence of hosted CI or deployment.
6. **Native sequencing**: choose platform/device availability and implement a real vertical
   slice before claiming mobile MVP. iOS runtime work needs suitable Apple tooling/device setup.
7. **Ephemerides/events**: choose body data/frame/time-scale/event definitions and validation;
   do not infer planetary support from stellar AltAz.
8. **AI acceptance/extensions**: the initial typed proposal/review and Azure adapter are
   implemented. Complete live multilingual/unsupported/injection evaluations, then scope
   Bedrock structured support or grounded captions separately.
9. **Framework adoption**: prove reuse, preserve product contracts and review net9/net10/EF
   compatibility. Do not change Framework/AI-Framework incidentally during frontend work.
10. **Long-running work**: introduce durable jobs/idempotency/progress only when actual batch,
    latency or recovery needs justify them; existing status fields are not such a system.

## Updating decisions

API-contract milestone, 27 October: use ASP.NET's OpenAPI package 10.0.13 with explicit
response models and semantic schema transformers. Export a tested backend snapshot and
generate frontend types using pinned openapi-typescript 7.10.1; compare snapshot provenance/
generated output in checks. Keep strict input refinements and JSON-string artifact adapters.
Expose conservative runtime coverage and non-rendering dependency readiness, with bounded
cached probes. Enrich summaries from persisted inputs without a migration; no per-row client
fetches. Serve JSON schema under normal local startup. Preserve schema 2.1 request semantics.

The running normal backend was left alone; isolated output/workspace/ports were used. Final
browser checks ran against the production build after Chrome development-module resource
and suspended-network failures. Add explicit read-only option reload to recover failed
discovery while retaining drafts; never turn that recovery into automatic POST retries.

27 October stabilization: pending/error/cancel feedback lives outside mobile tab panels and
is sticky; completion remains static to avoid obscuring job details. Scientific warnings stay
expanded while assumptions/raw metadata are disclosed on demand. Failed preset deletion must
retain the editor until success. `PLAYWRIGHT_BASE_URL` permits explicitly managed isolated
browser-test servers; defaults remain unchanged. See the frontend stabilization review for
execution evidence and human acceptance limits.

27 October 2026: field-error presentation must preserve the specificity of the server error.
Do not map a group-level `observer` error to Latitude or infer the failed coordinate using
duplicate frontend scientific validation. Keep the group error in the alert. Explicit
`observer.latitude`, `observer.longitude` and `observer.elevationMeters` errors can mark
those fields if supplied. The subsequent API-contract milestone now supplies those precise
keys in render and preset validation. Numeric error text is linked as a description rather
than becoming part of the field label.

Record a changed decision with its concrete trigger, chosen behavior, alternatives and
compatibility/testing impact. Update the implementation matrix and handoff. A roadmap item's
appearance here does not change its status from proposed to implemented or supply user approval.
Decision, **2 December 2026** (AST-SKY-001, R2, uncommitted Mode B): new
SkyView/FullSky/PolarSky requests are CLI-only additions to Python schema 2.1.
The capability process, registry, .NET/API/OpenAPI and frontend retain their
existing contracts. The new scene branch precedes legacy construction/drawing;
legacy outputs must pass the byte-for-byte 58 + 20 comparison. No new dependency
or catalogue/terminology data is introduced.

SkyView uses observer-centred stereographic radius 2 tan(theta/2); hFOV measures
the great circle perpendicular to the centre vertical and vFOV derives from the
physical plot aspect. Its one landscape variant is 247 × 170 mm, passed by drawing
without entry-point changes. FullSky uses the same projection at the zenith with
north up/east left, radius-2 horizon and a square portrait plot. PolarSky uses
azimuthal equidistant radius theta, North/South pole and a 10–120 degree domain.
Reference mode uses ICRS J2000 and RA-hour labels. Observer mode recovers hour angle
and declination of date from unchanged observed AltAz using latitude; local meridian
is vertical. Horizon and theta = |latitude| identify never-setting/never-rising
regions. Distinguish shades below-horizon ground with hollow stars/dashed lines;
Hide excludes those stars and line portions. Neither claims visual observability.

One astronomy helper transforms declared TETE/true ecliptic of date, or reference
ICRS/mean ecliptic J2000, with the established offline UTC/UT1/IERS/WGS84/airless
configuration. Catalogue star functions remain unchanged. Lines use ≤ 0.5 degree
great-circle samples, bisected at domain and visibility transitions, without
joining across rejected intervals. The manifest keeps samples and reason counts
to make those decisions reviewable.

Constellation centres are normalized visible-member vector sums; centres outside
the domain are omitted before any displacement. Extent tests reject glyph/name/
margin collisions, with candidate offsets limited to 3% of plot width. Layout is
finalized on the actual page before geometry hashing and reused for export.
The measurement pass omits curve/glyph artwork; export draws that artwork once.
New labels record text, language, editorial nameStatus and placement/omission.
Approved Albanian terms retain the existing resolver; other chart terms fall back
to English and constellation names to international names pending AST-DATA-002.
Scientific/visual acceptance and independent R2 review remain separate from these
implemented decisions. .NET not run: reviewer.
