"""Publication CLI regressions, using only the pinned renderer dependencies."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import matplotlib
from matplotlib.font_manager import FontProperties, findfont

from astro_renderer.__main__ import main, render
from astro_renderer.contracts import ScientificError
from astro_renderer.publication import load_metadata, parse_formats

ROOT = Path(__file__).resolve().parents[2]


class PublicationExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.folder = Path(cls.temporary.name)
        cls.request = json.loads((ROOT / "examples/orion.json").read_text(encoding="utf-8"))
        cls.metadata = dict(figureId="FIG-P-01", specVersion="1.0", sourceCommit="15e142e",
                            scientificValidation=dict(status="REVIEW_PENDING", references=["Caller reference"]),
                            attribution=["Caller attribution"], rightsStatus="PERMISSION_REQUIRED")
        cls.metadata_path = cls.folder / "metadata.json"
        cls.metadata_path.write_text(json.dumps(cls.metadata), encoding="utf-8")
        cls.default = render(cls.request, cls.folder / "default")
        cls.pdf_fonttype = matplotlib.rcParams["pdf.fonttype"]
        cls.first = render(cls.request, cls.folder / "first", "svg,png,pdf", cls.metadata_path)
        cls.second = render(cls.request, cls.folder / "second", "svg,png,pdf", cls.metadata_path)
        cls.manifest = json.loads((cls.folder / "first/manifest.json").read_text(encoding="utf-8"))
        cls.pdf = (cls.folder / "first/chart.pdf").read_bytes()

    def test_pdf_is_identical_on_repeat_and_fonttype_is_scoped(self):
        self.assertEqual(self.first, self.second)
        self.assertEqual(self.pdf, (self.folder / "second/chart.pdf").read_bytes())
        self.assertEqual(matplotlib.rcParams["pdf.fonttype"], self.pdf_fonttype)
        self.assertNotIn(b"/CreationDate", self.pdf)
        self.assertNotIn(b"/ModDate", self.pdf)
        self.assertIn(b"/Creator (AstroIllustrator 0.2.0)", self.pdf)
        self.assertIn(b"/Producer (AstroIllustrator)", self.pdf)

    def test_pdf_embeds_truetype_without_type3(self):
        self.assertIn(b"/FontFile2", self.pdf)
        self.assertNotIn(b"/Type3", self.pdf)

    def test_pdf_keeps_170_by_247_mm_canvas(self):
        match = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", self.pdf)
        self.assertIsNotNone(match)
        self.assertAlmostEqual(float(match[1]), 481.89, delta=0.05)
        self.assertAlmostEqual(float(match[2]), 700.16, delta=0.05)

    def test_opt_in_preserves_existing_artifacts_and_science(self):
        default = json.loads((self.folder / "default/manifest.json").read_text(encoding="utf-8"))
        self.assertNotIn("publication", default)
        for name in ("chart.svg", "chart.png"):
            self.assertEqual((self.folder / "default" / name).read_bytes(),
                             (self.folder / "first" / name).read_bytes())
        self.assertEqual(list(self.manifest), list(default) + ["publication"])
        for key in default:
            if key != "outputs":
                self.assertEqual(default[key], self.manifest[key], key)
        self.assertEqual(self.manifest["outputs"][:2], default["outputs"])
        self.assertEqual([item["format"] for item in self.first["outputs"]], ["svg", "png", "pdf", "manifest"])
        for item in self.first["outputs"]:
            self.assertEqual(item["sha256"], hashlib.sha256((self.folder / "first" / item["fileName"]).read_bytes()).hexdigest())

    def test_publication_schema_and_caller_values(self):
        publication = self.manifest["publication"]
        self.assertEqual(set(publication), {"figureId", "specVersion", "sourceCommit", "scientificValidation",
                                            "attribution", "rightsStatus", "fonts"})
        self.assertRegex(publication["figureId"], r"^FIG-(P|[0-9]{2})-[0-9]{2}$")
        for key, value in self.metadata.items():
            self.assertEqual(publication[key], value)
        self.assertTrue(publication["fonts"])
        expected = Path(findfont(FontProperties(family="DejaVu Sans")))
        self.assertEqual(publication["fonts"], [dict(family="DejaVu Sans", fileName=expected.name,
                        sha256=hashlib.sha256(expected.read_bytes()).hexdigest())])
        for font in publication["fonts"]:
            self.assertEqual(set(font), {"family", "fileName", "sha256"})
            self.assertRegex(font["sha256"], r"^[0-9a-f]{64}$")

    def test_metadata_alone_opts_in_and_cli_pdf_only_is_repeatable(self):
        result = render(self.request, self.folder / "metadata-only", "svg", self.metadata_path)
        self.assertEqual([o["format"] for o in result["outputs"]], ["svg", "manifest"])
        self.assertIn("publication", json.loads((self.folder / "metadata-only/manifest.json").read_text(encoding="utf-8")))
        with patch.dict(os.environ, {"ASTRO_SOURCE_COMMIT": "environment-commit"}):
            process = subprocess.run([sys.executable, "-m", "astro_renderer", "--output-dir",
                                      str(self.folder / "cli"), "--formats", "pdf"],
                                     input=json.dumps(self.request).encode(), capture_output=True, cwd=ROOT / "renderer")
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual([o["format"] for o in json.loads(process.stdout)["outputs"]], ["pdf", "manifest"])
        self.assertEqual(self.pdf, (self.folder / "cli/chart.pdf").read_bytes())
        self.assertFalse((self.folder / "cli/chart.svg").exists())
        self.assertFalse((self.folder / "cli/chart.png").exists())
        publication = json.loads((self.folder / "cli/manifest.json").read_text(encoding="utf-8"))["publication"]
        self.assertEqual(publication, dict(figureId=None, specVersion="1.0", sourceCommit="environment-commit",
                         scientificValidation=dict(status=None, references=[]), attribution=[], rightsStatus="UNKNOWN",
                         fonts=self.manifest["publication"]["fonts"]))

    def test_source_commit_precedence_and_no_inferred_validation(self):
        with patch.dict(os.environ, {}, clear=True):
            publication = load_metadata(None)
            self.assertIsNone(publication["sourceCommit"])
            self.assertIsNone(publication["scientificValidation"]["status"])
            self.assertEqual(publication["rightsStatus"], "UNKNOWN")
        with patch.dict(os.environ, {"ASTRO_SOURCE_COMMIT": "environment"}):
            self.assertEqual(load_metadata(None)["sourceCommit"], "environment")
            self.assertEqual(load_metadata(self.metadata_path)["sourceCommit"], "15e142e")
            path = self.folder / "null-source.json"
            path.write_text('{"sourceCommit": null}', encoding="utf-8")
            self.assertIsNone(load_metadata(path)["sourceCommit"])

    def assert_cli_error(self, options):
        stdin = io.TextIOWrapper(io.BytesIO(json.dumps(self.request).encode()), encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["astro_renderer", "--output-dir", str(self.folder / "invalid"), *options]), \
                patch.object(sys, "stdin", stdin), patch.object(sys, "stdout", stdout), patch.object(sys, "stderr", stderr):
            with self.assertRaises(SystemExit) as error:
                main()
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(stdout.getvalue(), "")
        payload = json.loads(stderr.getvalue())
        self.assertEqual(payload["error"], "ScientificError")
        self.assertTrue(payload["message"])
        self.assertFalse((self.folder / "invalid").exists())

    def test_invalid_and_unknown_metadata_use_scientific_error_json(self):
        invalid = [[], None, {"unknown": "value"}, {"fonts": []}, {"rightsStatus": "cleared"},
                   {"rightsStatus": []}, {"figureId": "FIG-1-01"}, {"figureId": "FIG-١٢-01"},
                   {"figureId": "FIG-P-01\n"}, {"figureId": True}, {"specVersion": "x" * 65},
                   {"specVersion": " "}, {"sourceCommit": 1}, {"sourceCommit": "x" * 129},
                   {"scientificValidation": []}, {"scientificValidation": {"unknown": True}},
                   {"scientificValidation": {"status": "x" * 129}},
                   {"scientificValidation": {"references": [1]}}, {"attribution": "credit"},
                   {"attribution": ["x" * 2049]}, {"attribution": ["credit"] * 51}]
        for value in invalid:
            with self.subTest(value=value):
                path = self.folder / "invalid.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                self.assert_cli_error(["--publication-metadata", str(path)])

    def test_invalid_files_use_scientific_error_json(self):
        path = self.folder / "malformed.json"
        for raw in (b"{", b"\xff", b" " * 64_001, b'{"rightsStatus":"UNKNOWN","rightsStatus":"CLEARED"}'):
            with self.subTest(raw=raw[:50]):
                path.write_bytes(raw)
                self.assert_cli_error(["--publication-metadata", str(path)])
        self.assert_cli_error(["--publication-metadata", str(self.folder / "absent.json")])

    def test_format_selection_is_closed_and_ordered(self):
        for value in ("", "jpg", "pdf,pdf", "svg,", "SVG", "svg, png"):
            with self.subTest(value=value):
                self.assert_cli_error(["--formats", value])
        self.assertEqual(parse_formats("pdf,png,svg"), ("svg", "png", "pdf"))
        for value in ("svg", "png", "pdf", "svg,pdf", "png,pdf"):
            self.assertEqual(set(parse_formats(value)), set(value.split(",")))

    def test_all_rights_statuses_are_echoed_and_metadata_limits_accept_boundaries(self):
        for rights in ("CLEARED", "CLEARED_WITH_CONDITIONS", "PERMISSION_REQUIRED", "INCOMPATIBLE",
                       "UNKNOWN", "LEGAL_REVIEW_REQUIRED"):
            value = copy.deepcopy(self.metadata)
            value.update(rightsStatus=rights, figureId="FIG-12-34", specVersion="s" * 64, sourceCommit="c" * 128,
                         attribution=["a" * 2048] * 2, scientificValidation=dict(status="s" * 128, references=["r"] * 50))
            path = self.folder / "boundary.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            self.assertEqual(load_metadata(path), value)


if __name__ == "__main__":
    unittest.main()
