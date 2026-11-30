# Renderer CLI

Run from `renderer` using the prepared, pinned virtual environment. The request is
schema 2.1 JSON on stdin; stdout is the artifact descriptor JSON. For example, in
PowerShell:

```powershell
Get-Content -Raw ../examples/orion.json | ..\.venv\Scripts\python.exe -m astro_renderer --output-dir ../artifacts/example
Get-Content -Raw ../examples/orion.json | ..\.venv\Scripts\python.exe -m astro_renderer --output-dir ../artifacts/publication --formats svg,png,pdf --publication-metadata metadata.json
```

`--formats` accepts a nonempty comma-separated selection of `svg`, `png`, `pdf`
(no duplicates, spaces or other values). The default is `svg,png`. Artifacts are
listed in SVG, PNG, PDF order, followed by the manifest, regardless of option order.
Only selected image formats are written; use a fresh output directory to avoid
retaining artifacts from earlier invocations. The manifest is always written.

PDF is vector output from the same figure, with the existing 170 × 247 mm canvas.
Its fonts are embedded as TrueType (`pdf.fonttype=42`, scoped to the PDF save).
CreationDate and ModDate are omitted; Creator is `AstroIllustrator 0.2.0` and
Producer is `AstroIllustrator`. Identical requests and options produce identical
bytes in the same pinned environment. This does not guarantee byte stability
across Matplotlib, font or platform changes, or PDF/X, CMYK/ICC compliance.

## Publication metadata

Requesting PDF or supplying `--publication-metadata <JSON file>` appends a
`publication` object to the manifest. Neither option changes the geometry,
scientific results, SVG or PNG bytes. Without either option, the existing manifest
and stdout JSON remain unchanged, even if `ASTRO_SOURCE_COMMIT` is set.
PDF descriptors include their SHA-256, as do the existing output descriptors.

The optional UTF-8 JSON file has a closed schema: only these keys are allowed,
and all are optional. An empty object is valid. For example:

```json
{
  "figureId": "FIG-P-01",
  "specVersion": "1.0",
  "sourceCommit": "15e142e1a39afb45b80548b903a1665a2ee1ee83",
  "scientificValidation": {
    "status": "REVIEW_PENDING",
    "references": ["Caller-supplied reference"]
  },
  "attribution": ["Caller-supplied attribution"],
  "rightsStatus": "PERMISSION_REQUIRED"
}
```

| Field | Validation and default |
| --- | --- |
| `figureId` | `FIG-(P\|[0-9]{2})-[0-9]{2}`; null when omitted (no ID is invented) |
| `specVersion` | Nonblank string, 1–64 characters; default `1.0` for this publication block |
| `sourceCommit` | Nonblank string, 1–128 characters, or null; file value takes precedence, then `ASTRO_SOURCE_COMMIT`, then null. Explicit null suppresses the environment fallback. The renderer never invokes Git. |
| `scientificValidation` | Object allowing only `status` (nonblank string, 1–128 characters) and `references` (list); defaults to `{"status": null, "references": []}` |
| `attribution` | List of caller strings; default `[]` |
| `rightsStatus` | `CLEARED`, `CLEARED_WITH_CONDITIONS`, `PERMISSION_REQUIRED`, `INCOMPATIBLE`, `UNKNOWN`, or `LEGAL_REVIEW_REQUIRED`; default `UNKNOWN` |

Both string lists allow 0–50 entries, each a nonblank string of at most 2048
characters. The file is limited to 64,000 bytes. Unknown fields (including caller
`fonts`), duplicate fields, malformed JSON, invalid encodings, types and lengths
are rejected with exit code 2 and `ScientificError` JSON on stderr, before export.
Invalid `--formats` values use the same error path.

The generated `fonts` list records the family, file name and SHA-256 of the font
files resolved for figure text using `matplotlib.font_manager.findfont`. The
pinned figures use DejaVu Sans. The renderer echoes rights, attribution and
validation declarations supplied by the caller; it does not determine clearance
or certify scientific validation.

DejaVu fonts are based on Bitstream Vera and distributed under their font licence
terms (including retained copyright/permission notices), with DejaVu changes in
the public domain and imported Arev glyphs copyright Tavmjong Bah. The full notice ships with the pinned Matplotlib installation
in `matplotlib/mpl-data/fonts/ttf/LICENSE_DEJAVU`; retain it when redistributing
font files. Font provenance does not establish rights to catalogue data or other
figure content.

## Verification

From `renderer`:

```powershell
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:ASTRO_FULL_DENSE = '1'
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Set `TEMP` and `TMP` to a writable task scratch directory for sandboxed test runs.

Verification checkpoint, **30 November 2026** (AST-PUB-001 rework): the approved
21-file baseline fixture passes all blob checks. Fresh comparison reports zero
differences for 58 chart decision/SVG cases and 20 complete CLI artifact sets.
Both Python suites pass 50/50 (default 28.097 s wall; full dense 36.006 s).
End-to-end PDF checks cover artifact/science preservation, repeatability, TrueType
embedding, page size, publication fields, metadata errors and resolved font hashes.
Dense-horizon CLI median PDF overhead is 19.754% over seven alternating
pairs after warm-up. Evidence and raw timings: `.tools/ast-pub-001/` at repository
root. The optional full_cli.py expansion was not run and is not used as evidence.
Work is uncommitted in Mode B; independent review and reviewer .NET checks are
pending. These are verification facts, with no acceptance or rights-clearance decision.
