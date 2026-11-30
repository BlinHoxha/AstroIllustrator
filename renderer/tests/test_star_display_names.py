"""IAU display names affect rendered labels and provenance, never scientific identity."""
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from matplotlib.text import Annotation, Text
from matplotlib.transforms import Bbox

from astro_renderer.__main__ import CATALOGS, render
from astro_renderer.charts import REQUIRED_LABEL_HIPS, draw_chart, glyph_size
from astro_renderer.localization import catalogue, star_label

ROOT = Path(__file__).resolve().parents[2]
SOURCE = dict(hip=4427, label="Tiansi", catalogueName="Cih", termId="HIP_4427",
              nameAuthority="IAU WGSN", adopted="2025-11-13")


class StarDisplayNameTests(unittest.TestCase):
    def test_resolver_uses_iau_name_in_both_languages_and_catalogue_fallback(self):
        terms = catalogue()
        stars = json.loads((CATALOGS / "bright-hyg-v41.json").read_text(encoding="utf-8"))["stars"]
        for language in ("en", "sq"):
            with self.subTest(language=language):
                # The resolver deliberately has no language-dependent branch.
                self.assertEqual(star_label(4427, "Cih", terms), ("Tiansi", SOURCE))
                for star in stars:
                    if star["hip"] != 4427:
                        self.assertEqual(star_label(star["hip"], star["name"], terms),
                                         (star["name"], None), star["hip"])
                self.assertEqual(star_label(-1, "Unrecorded", terms), ("Unrecorded", None))

    def test_terminology_metadata_and_catalogue_identity(self):
        terms = catalogue()
        self.assertEqual(terms["version"], 1)
        entry = next(item for item in terms["stars"] if item["hip"] == 4427)
        self.assertEqual(entry["id"], "HIP_4427")
        self.assertEqual(entry["constellation"], "CAS")
        self.assertEqual(entry["internationalName"], "Tiansi")
        self.assertEqual(entry["displayName"], "Tiansi")
        self.assertEqual(entry["status"], "international")
        self.assertEqual(entry["nameAuthority"], "IAU WGSN")
        self.assertEqual(entry["adopted"], "2025-11-13")
        self.assertEqual(entry["historicalNames"], [dict(name="Cih", source="HYG v4.1")])
        self.assertEqual([item["hip"] for item in terms["stars"] if item.get("nameAuthority")], [4427])
        # Baseline ffe98d8 catalogue SHA-256, normalised for Windows checkout EOLs.
        raw = (CATALOGS / "bright-hyg-v41.json").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "9bea145bd96941b8cce52c9da1e7b9f66fc48f60dc306e95d6e3c141d750b3ce")
        self.assertEqual(next(star for star in json.loads(raw)["stars"] if star["hip"] == 4427)["name"], "Cih")

    def test_forced_label_provenance_placement_and_unchanged_geometry(self):
        def checked_draw(geometry, science, request, palette):
            fig = draw_chart(geometry, science, request, palette)
            fig.canvas.draw()
            ax = fig.axes[0]
            renderer = fig.canvas.get_renderer()
            glyphs = []
            for point in geometry["points"]:
                x, y = ax.transData.transform((point["x"], point["y"]))
                radius = math.sqrt(glyph_size(point["magnitude"])) * fig.dpi / 144 + 2
                glyphs.append(Bbox.from_bounds(x-radius, y-radius, 2*radius, 2*radius))
            annotations = [item for item in ax.texts if isinstance(item, Annotation)]
            label = next(item for item in annotations if item.get_text() == "Tiansi")
            # Text bounds exclude any leader line, as in the existing placement checks.
            box = Text.get_window_extent(label, renderer)
            self.assertFalse(any(box.overlaps(glyph) for glyph in glyphs))
            self.assertTrue(ax.bbox.contains(box.x0, box.y0))
            self.assertTrue(ax.bbox.contains(box.x1, box.y1))
            for other in annotations:
                if other is not label:
                    self.assertFalse(box.overlaps(Text.get_window_extent(other, renderer)))
            return fig

        for language in ("en", "sq"):
            with self.subTest(language=language), tempfile.TemporaryDirectory() as temporary:
                folder = Path(temporary)
                request = json.loads((ROOT / "examples/southern-horizon.json").read_text(encoding="utf-8"))
                request["language"] = language
                chart = request["skyChart"]
                chart.pop("timeReference")
                chart.update(timeUtc="2027-01-15T20:00:00Z", magnitudeLimit=3,
                             azimuthCenterDegrees=0, fieldOfViewDegrees=180)
                render(request, folder / "unforced", "svg")
                original = json.loads((folder / "unforced/manifest.json").read_text(encoding="utf-8"))
                self.assertNotIn("labelSources", original)
                self.assertNotIn("Tiansi", (folder / "unforced/chart.svg").read_text(encoding="utf-8"))
                point = next(item for item in original["geometry"]["points"] if item["hip"] == 4427)
                self.assertEqual(point["name"], "Cih")
                self.assertGreater(point["altitudeDeg"], 0)
                metadata = folder / "publication.json"
                metadata.write_text("{}", encoding="utf-8")
                with patch("astro_renderer.charts.REQUIRED_LABEL_HIPS", REQUIRED_LABEL_HIPS | {4427}), \
                        patch("astro_renderer.__main__.draw_chart", side_effect=checked_draw):
                    result = render(request, folder / "forced", "svg", metadata)
                manifest = json.loads((folder / "forced/manifest.json").read_text(encoding="utf-8"))
                svg = ET.parse(folder / "forced/chart.svg")
                text = [item.text for item in svg.iter("{http://www.w3.org/2000/svg}text")]
                self.assertIn("Tiansi", text)
                self.assertNotIn("Cih", text)
                self.assertEqual(manifest["labelSources"], [SOURCE])
                self.assertEqual(list(manifest)[-3:], ["outputs", "labelSources", "publication"])
                for key in ("geometry", "geometryHash", "scientificResults"):
                    self.assertEqual(manifest[key], original[key], key)
                self.assertEqual(result["geometryHash"], original["geometryHash"])
                self.assertNotEqual(manifest["outputs"], original["outputs"])


if __name__ == "__main__":
    unittest.main()
