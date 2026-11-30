"""Opt-in CLI publication provenance; caller declarations never imply clearance."""
import hashlib
import json
import os
from pathlib import Path
import re

from .contracts import ScientificError, require

RIGHTS_STATUSES = frozenset({"CLEARED", "CLEARED_WITH_CONDITIONS", "PERMISSION_REQUIRED",
                           "INCOMPATIBLE", "UNKNOWN", "LEGAL_REVIEW_REQUIRED"})


def parse_formats(value):
    require(isinstance(value, str), "Formats must be a comma-separated string")
    requested = value.split(",")
    require(all(fmt in {"svg", "png", "pdf"} for fmt in requested)
            and len(set(requested)) == len(requested), "Invalid or duplicate output formats; use svg,png,pdf")
    # Preserve the existing output order; PDF always follows SVG/PNG when selected.
    return tuple(fmt for fmt in ("svg", "png", "pdf") if fmt in requested)


def _object(value, allowed):
    require(isinstance(value, dict) and not set(value) - set(allowed),
            "Unknown or invalid publication metadata fields")


def _string(value, limit, name):
    require(isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip()),
            f"Invalid publication {name}: expected a nonempty string of at most {limit} characters")


def _strings(value, name):
    require(isinstance(value, list) and len(value) <= 50,
            f"Invalid publication {name}: expected at most 50 strings")
    for item in value:
        _string(item, 2048, name)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate publication metadata field")
        result[key] = value
    return result


def load_metadata(path):
    value = {}
    if path is not None:
        try:
            with Path(path).open("rb") as stream:
                raw = stream.read(64_001)
            require(len(raw) <= 64_000, "Publication metadata exceeds 64 KB")
            value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_object)
        except (OSError, UnicodeError, ValueError, RecursionError) as error:
            raise ScientificError(f"Invalid publication metadata: {error}") from error
    _object(value, {"figureId", "specVersion", "sourceCommit", "scientificValidation", "attribution", "rightsStatus"})
    if "figureId" in value:
        _string(value["figureId"], 9, "figureId")
        require(re.fullmatch(r"FIG-(P|[0-9]{2})-[0-9]{2}", value["figureId"]) is not None,
                "Invalid publication figureId; expected FIG-(P|dd)-dd")
    if "specVersion" in value:
        _string(value["specVersion"], 64, "specVersion")
    source = value.get("sourceCommit", os.environ.get("ASTRO_SOURCE_COMMIT"))
    if source is not None:
        _string(source, 128, "sourceCommit")
    science = value.get("scientificValidation", {})
    _object(science, {"status", "references"})
    if "status" in science:
        _string(science["status"], 128, "scientificValidation.status")
    if "references" in science:
        _strings(science["references"], "scientificValidation.references")
    if "attribution" in value:
        _strings(value["attribution"], "attribution")
    rights = value.get("rightsStatus", "UNKNOWN")
    require(isinstance(rights, str) and rights in RIGHTS_STATUSES, "Invalid publication rightsStatus")
    return dict(figureId=value.get("figureId"), specVersion=value.get("specVersion", "1.0"),
                sourceCommit=source, scientificValidation=dict(status=science.get("status"),
                references=science.get("references", [])), attribution=value.get("attribution", []),
                rightsStatus=rights)


def font_records(fig):
    from matplotlib.font_manager import findfont
    from matplotlib.text import Text
    records = {}
    for text in fig.findobj(Text):
        if text.get_visible() and text.get_text():
            properties = text.get_fontproperties()
            path = Path(findfont(properties))
            if path not in records:
                records[path] = dict(family=properties.get_name(), fileName=path.name,
                                     sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return sorted(records.values(), key=lambda item: (item["family"], item["fileName"]))
