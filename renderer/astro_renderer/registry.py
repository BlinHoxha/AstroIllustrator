"""Authoritative identities and capabilities; frozen legacy data is resolved, never copied.

No schema engine or astronomy imports: loading remains bounded and offline. Validation
is deliberately explicit. The companion JSON Schema documents these same rules.
"""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path

CATALOGS = Path(__file__).resolve().parents[1] / "catalogs"
REGISTRY_PATH = "renderer/catalogs/constellations-v1.json"
SCENE_PROJECTIONS = {"SingleConstellation": "Gnomonic", "MultipleConstellations": "Gnomonic",
                     "HorizonView": "AltitudeAzimuth", "Asterism": "Gnomonic"}


class RegistryError(ValueError):
    def __init__(self, entry, field, rule):
        self.entry, self.field, self.rule = entry, field, rule
        super().__init__(f"Registry {entry}: {field}: {rule}")


def check(condition, entry, field, rule):
    if not condition:
        raise RegistryError(entry, field, rule)


def obj(value, entry, field, required, optional=()):
    check(isinstance(value, dict), entry, field, "must be an object")
    for name in required:
        check(name in value, entry, f"{field}.{name}", "required")
    check(not set(value) - set(required) - set(optional), entry, field, "unknown fields")


def text(value, entry, field):
    check(isinstance(value, str) and bool(value.strip()), entry, field, "must be a non-empty string")


def sequence(value, entry, field, nonempty=False):
    check(isinstance(value, list) and (bool(value) or not nonempty), entry, field, "must be an array" + (" with entries" if nonempty else ""))


def strings(value, entry, field, allowed=None, nonempty=False):
    sequence(value, entry, field, nonempty)
    for item in value:
        text(item, entry, field)
    check(len(set(value)) == len(value), entry, field, "must be unique")
    if allowed is not None:
        check(set(value) <= set(allowed), entry, field, "unsupported value")


class Registry:
    def __init__(self, document, legacy, terminology, catalog, raw=None):
        self.document = deepcopy(document)
        self.raw = raw if raw is not None else (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode()
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self._definitions = {}
        self._sources = {}
        self._entries = {}
        self._validate(legacy, terminology, catalog)

    def _validate(self, legacy, terminology, catalog):
        doc = self.document
        obj(doc, "registry", "$", ("schemaVersion", "registryVersion", "constellations", "asterisms", "provenance"))
        check(doc["schemaVersion"] == "1.0.0", "registry", "schemaVersion", "supported version is 1.0.0")
        text(doc["registryVersion"], "registry", "registryVersion")
        obj(doc["provenance"], "registry", "provenance", ("identities", "catalogue", "legacyDefinitions"))
        for key, path in (("identities", "terminology-v1.json"), ("catalogue", "bright-hyg-v41.json"), ("legacyDefinitions", "scene-definitions-v1.json")):
            check(doc["provenance"][key] == path, "registry", "provenance." + key, "must name bundled source")
        sequence(doc["constellations"], "registry", "constellations")
        check(len(doc["constellations"]) == 88, "registry", "constellations", "exactly 88 identities required")
        sequence(doc["asterisms"], "registry", "asterisms")
        terms = {t["id"]: t for t in terminology["constellations"]}
        asterism_terms = {t["id"]: t for t in terminology["asterisms"]}
        stars = {s["hip"]: s for s in catalog["stars"]}
        catalog_codes = {s["constellation"] for s in stars.values()}
        seen = {key: set() for key in ("code", "iau", "termId")}

        def hips(value, code, field, parents, nonempty=False):
            sequence(value, code, field, nonempty)
            for hip in value:
                check(type(hip) is int and hip > 0, code, field, "positive integer HIP required")
                check(hip in stars, code, field, "HIP must exist in bright-hyg")
                check(stars[hip]["constellation"] in parents, code, field, "HIP must belong to declared constellation/parents")
            check(len(set(value)) == len(value), code, field, "HIPs must be unique")

        def edges(value, code, field, parents):
            sequence(value, code, field, True)
            seen_edges = set()
            for pair in value:
                sequence(pair, code, field)
                check(len(pair) == 2, code, field, "edge must have two endpoints")
                hips(pair, code, field, parents, True)
                key = tuple(sorted(pair))
                check(key not in seen_edges, code, field, "undirected edges must be unique")
                seen_edges.add(key)

        def capability(entry, kind, available):
            code = entry["code"]
            caps = entry["capabilities"]
            obj(caps, code, "capabilities", ("scenes", "projections"))
            allowed = {"Asterism"} if kind == "asterism" else set(SCENE_PROJECTIONS) - {"Asterism"}
            strings(caps["scenes"], code, "capabilities.scenes", allowed)
            strings(caps["projections"], code, "capabilities.projections", set(SCENE_PROJECTIONS.values()))
            check(not caps["scenes"] or available, code, "capabilities.scenes", "rendering requires exactly one resolvable definition")
            check(set(caps["projections"]) == {SCENE_PROJECTIONS[s] for s in caps["scenes"]}, code,
                  "capabilities.projections", "must equal projections required by scenes")

        def definition(entry, line, kind, parents, term):
            code = entry["code"]
            reference = "datasetRef" in line
            native = "edges" in line
            check(reference != native, code, "definition", "exactly one of datasetRef and edges required")
            if reference:
                ref = line["datasetRef"]
                check(isinstance(ref, str) and ref == "scene-definitions-v1.json#" + code, code, "datasetRef", "must reference this code in frozen legacy dataset")
                matches = [d for d in legacy[kind + "s"] if d["code"] == code]
                check(len(matches) == 1, code, "datasetRef", "must resolve to exactly one legacy definition")
                resolved = deepcopy(matches[0])
                if kind == "asterism":
                    check(set(resolved["constellationCodes"]) == set(parents), code, "parentConstellations", "must match legacy definition")
            elif kind == "constellation":
                resolved = dict(code=code, name=term["internationalName"], edges=deepcopy(line["edges"]))
            else:
                resolved = dict(code=code, name=term["internationalName"], constellationCodes=list(parents),
                                starHipIds=deepcopy(entry["stars"]), edges=deepcopy(line["edges"]))
            edges(resolved["edges"], code, "edges", parents)
            if kind == "asterism":
                hips(resolved["starHipIds"], code, "stars", parents, True)
                check(all(set(e) <= set(resolved["starHipIds"]) for e in resolved["edges"]), code, "edges", "endpoints must be declared asterism stars")
            self._definitions[kind, code] = resolved
            self._sources[kind, code] = "legacy" if reference else "registry"

        for entry in doc["constellations"]:
            obj(entry, "constellation", "$", ("code", "iau", "latin", "termId", "principalStars", "lineSets", "boundary", "capabilities"))
            code = entry["code"]
            for key in ("code", "iau", "termId"):
                text(entry[key], "constellation", key)
                check(entry[key] not in seen[key], code, key, "must be unique")
                seen[key].add(entry[key])
            check(code in terms, code, "code", "must match terminology identity")
            term = terms[code]
            for key, source in (("code", "id"), ("termId", "id"), ("iau", "iauAbbreviation"), ("latin", "internationalName")):
                check(entry[key] == term[source], code, key, "must equal terminology identity")
            hips(entry["principalStars"], code, "principalStars", [code])
            obj(entry["boundary"], code, "boundary", ("available", "datasetRef"))
            check(entry["boundary"]["available"] is False and entry["boundary"]["datasetRef"] is None, code, "boundary", "boundaries unavailable in v1")
            sequence(entry["lineSets"], code, "lineSets")
            check(len(entry["lineSets"]) <= 1, code, "lineSets", "multiple definitions are ambiguous")
            for line in entry["lineSets"]:
                obj(line, code, "lineSets[]", ("id", "version", "kind", "authorship", "justification", "licence"), ("datasetRef", "edges"))
                for key in ("id", "version", "authorship", "justification", "licence"):
                    text(line[key], code, "lineSets[]." + key)
                check(line["kind"] == "educational-pattern", code, "lineSets[].kind", "only educational-pattern supported")
                definition(entry, line, "constellation", [code], term)
            capability(entry, "constellation", bool(entry["lineSets"]))
            self._entries["constellation", code] = entry
        check(seen["code"] == set(terms) == catalog_codes, "registry", "constellations", "identities must equal terminology and catalogue")
        seen_asterisms = set()
        for entry in doc["asterisms"]:
            obj(entry, "asterism", "$", ("code", "termId", "parentConstellations", "authorship", "justification", "licence", "capabilities"), ("datasetRef", "stars", "edges"))
            code = entry["code"]
            text(code, "asterism", "code")
            check(code not in seen_asterisms, code, "code", "asterism codes must be unique")
            seen_asterisms.add(code)
            text(entry["termId"], code, "termId")
            check(entry["termId"] in asterism_terms, code, "termId", "must exist in terminology")
            strings(entry["parentConstellations"], code, "parentConstellations", seen["code"], True)
            for key in ("authorship", "justification", "licence"):
                text(entry[key], code, key)
            if "datasetRef" in entry:
                check("stars" not in entry, code, "stars", "legacy reference must not duplicate native stars")
            else:
                check("stars" in entry, code, "stars", "native stars required")
            definition(entry, entry, "asterism", entry["parentConstellations"], asterism_terms[entry["termId"]])
            capability(entry, "asterism", True)
            self._entries["asterism", code] = entry

    def entry(self, kind, code):
        check(isinstance(kind, str) and isinstance(code, str) and (kind, code) in self._entries,
              str(code), "identity", "unknown kind/code")
        return deepcopy(self._entries[kind, code])

    def resolve(self, kind, code):
        self.entry(kind, code)
        check((kind, code) in self._definitions, code, "definition", "unresolved definition")
        return deepcopy(self._definitions[kind, code])

    def codes(self, scene, kind="constellation"):
        return [e["code"] for e in self.document[kind + "s"] if scene in e["capabilities"]["scenes"]]

    def definitions(self, kind):
        return [self.resolve(kind, e["code"]) for e in self.document[kind + "s"]
                if e["capabilities"]["scenes"]]

    def used(self, request):
        if request["illustrationType"] != "SkyChart":
            return []
        chart = request["skyChart"]
        if chart["sceneType"] == "Asterism":
            code = chart["asterismCode"]
            parents = self.resolve("asterism", code)["constellationCodes"]
            return [("constellation", c) for c in parents if ("constellation", c) in self._definitions
                    and self._entries["constellation", c]["capabilities"]["scenes"]] + [("asterism", code)]
        if chart["sceneType"] == "HorizonView" and chart.get("constellationCode") is None and chart.get("constellationCodes") is None:
            codes = self.codes("HorizonView")
        else:
            codes = chart.get("constellationCodes") if chart.get("constellationCodes") is not None else [chart.get("constellationCode") or "ORI"]
        return [("constellation", c) for c in codes] + ([("asterism", chart["asterismCode"])] if chart.get("asterismCode") else [])

    def provenance(self, request):
        used = self.used(request)
        if not any(self._sources[kind, code] == "registry" for kind, code in used):
            return None
        return dict(registryPath=REGISTRY_PATH, schemaVersion=self.document["schemaVersion"],
                    registryVersion=self.document["registryVersion"], registrySha256=self.sha256,
                    used=[dict(kind=kind, code=code, source=self._sources[kind, code],
                               definitionSha256=hashlib.sha256(json.dumps(self.resolve(kind, code), sort_keys=True,
                                   separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()) for kind, code in used])


def load(path=None):
    path = Path(path) if path is not None else CATALOGS / "constellations-v1.json"
    try:
        raw = path.read_bytes()
        check(b"\r" not in raw, "registry", "bytes", "registry must use LF")
        return Registry(json.loads(raw.decode("utf-8")), json.loads((CATALOGS / "scene-definitions-v1.json").read_bytes()),
                        json.loads((CATALOGS / "terminology-v1.json").read_bytes()),
                        json.loads((CATALOGS / "bright-hyg-v41.json").read_bytes()), raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RegistryError("registry", "file", "must be readable UTF-8 JSON") from error


@lru_cache(maxsize=1)
def get_registry():
    return load()


def resolve(kind, code):
    return get_registry().resolve(kind, code)
