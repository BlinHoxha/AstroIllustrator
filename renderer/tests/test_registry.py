from contextlib import contextmanager
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from astro_renderer import registry
from astro_renderer.contracts import ScientificError, validate

ROOT = Path(__file__).resolve().parents[2]
C = ROOT / 'renderer/catalogs'
FIXTURE = json.loads((Path(__file__).parent/'fixtures/registry-native-definition.json').read_bytes())


def native_document():
    doc = deepcopy(registry.get_registry().document)
    entry = next(e for e in doc['constellations'] if e['code'] == FIXTURE['code'])
    entry.update(principalStars=deepcopy(FIXTURE['principalStars']), lineSets=[deepcopy(FIXTURE['lineSet'])],
                 capabilities=deepcopy(FIXTURE['capabilities']))
    return doc


@contextmanager
def installed(value):
    registry.get_registry.cache_clear()
    try:
        with patch.object(registry, 'load', return_value=value):
            yield
    finally:
        registry.get_registry.cache_clear()


class RegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = json.loads((C/'constellations-v1.json').read_bytes())
        cls.legacy = json.loads((C/'scene-definitions-v1.json').read_bytes())
        cls.terms = json.loads((C/'terminology-v1.json').read_bytes())
        cls.catalog = json.loads((C/'bright-hyg-v41.json').read_bytes())

    def build(self, doc=None, legacy=None, terms=None, catalog=None):
        return registry.Registry(doc if doc is not None else self.document,
            self.legacy if legacy is None else legacy, self.terms if terms is None else terms,
            self.catalog if catalog is None else catalog)

    def reject(self, mutate, doc=None):
        value = deepcopy(self.document if doc is None else doc)
        mutate(value)
        with self.assertRaises(registry.RegistryError) as caught:
            self.build(value)
        self.assertTrue(caught.exception.entry)
        self.assertTrue(caught.exception.field)
        self.assertTrue(caught.exception.rule)
        return str(caught.exception)

    def test_identity_sets_legacy_resolution_and_defensive_copies(self):
        value = self.build()
        self.assertIs(registry.get_registry(), registry.get_registry())
        self.assertEqual(88, len(value.document['constellations']))
        self.assertEqual({e['id'] for e in self.terms['constellations']},
                         {e['code'] for e in value.document['constellations']})
        for kind in ('constellation','asterism'):
            for definition in self.legacy[kind+'s']:
                self.assertEqual(definition, value.resolve(kind, definition['code']))
        copy = value.resolve('constellation','ORI')
        copy['edges'].clear()
        self.assertTrue(value.resolve('constellation','ORI')['edges'])
        for kind, code in [('constellation','AND'),('constellation','UNKNOWN'),('wrong','ORI')]:
            with self.assertRaises(registry.RegistryError): value.resolve(kind, code)

    def test_identities_types_unique_fields_and_unknown_fields(self):
        self.build()  # accepted counterparts for every rejecting mutation below
        mutations = [lambda d: d['constellations'].pop(),
            lambda d: d.update(schemaVersion='2.0.0'), lambda d: d.update(registryVersion=''),
            lambda d: d.update(asterisms={}), lambda d: d.update(extra=True),
            lambda d: d['provenance'].update(catalogue='unknown.json')]
        for field in ('code','iau','termId'):
            mutations.append(lambda d, f=field: d['constellations'][1].update({f:d['constellations'][0][f]}))
        for field in ('code','iau','latin','termId'):
            mutations.append(lambda d, f=field: d['constellations'][0].update({f:'wrong'}))
            mutations.append(lambda d, f=field: d['constellations'][0].update({f:[]}))
        for field, value in [('principalStars',{}),('principalStars',[True]),('lineSets',{}),
                             ('boundary',None),('extra',1)]:
            mutations.append(lambda d, f=field, v=value: d['constellations'][0].update({f:v}))
        mutations += [lambda d: d['asterisms'].append(deepcopy(d['asterisms'][0])),
            lambda d: d['asterisms'][0].update(code=[]), lambda d: d['asterisms'][0].update(termId='UNKNOWN'),
            lambda d: d['asterisms'][0].update(parentConstellations=['ZZZ']),
            lambda d: d['asterisms'][0].update(parentConstellations=['LYR','LYR']),
            lambda d: d['asterisms'][0].update(parentConstellations=['LYR']),
            lambda d: d['asterisms'][0].update(extra=1)]
        for mutate in mutations:
            with self.subTest(mutation=mutate): self.reject(mutate)
        missing = deepcopy(self.catalog)
        missing['stars'] = [s for s in missing['stars'] if s['constellation'] != 'AND']
        with self.assertRaises(registry.RegistryError): self.build(catalog=missing)

    def test_legacy_missing_duplicate_reference_and_ambiguous_sources(self):
        self.build()
        for mutate in [lambda d: d['constellations'][0]['lineSets'][0].update(datasetRef='scene-definitions-v1.json#UMI'),
            lambda d: d['constellations'][0]['lineSets'][0].update(datasetRef=None),
            lambda d: d['constellations'][0]['lineSets'][0].update(edges=[[27989,25336]]),
            lambda d: d['constellations'][0]['lineSets'].append(deepcopy(d['constellations'][0]['lineSets'][0])),
            lambda d: d['constellations'][0]['lineSets'][0].pop('datasetRef'),
            lambda d: d['asterisms'][0].update(stars=[91262]),
            lambda d: d['asterisms'][0].update(edges=[[91262,102098]])]:
            self.reject(mutate)
        for mutate in [lambda d: d['constellations'].pop(0),
                       lambda d: d['constellations'].append(deepcopy(d['constellations'][0])),
                       lambda d: d['asterisms'].clear(),
                       lambda d: d['asterisms'].append(deepcopy(d['asterisms'][0])),
                       lambda d: d['constellations'][0]['edges'].append([27989,25])]:
            legacy = deepcopy(self.legacy); mutate(legacy)
            with self.assertRaises(registry.RegistryError): self.build(legacy=legacy)

    def test_native_definitions_and_all_hip_edge_rules(self):
        doc = native_document()
        value = self.build(doc)
        self.assertEqual(dict(code='AND',name='Andromeda',edges=[[677,5447]]), value.resolve('constellation','AND'))
        index = next(i for i,e in enumerate(doc['constellations']) if e['code']=='AND')
        for bad in [[], [[677,5447],[5447,677]], [[677,677]], [[677]], [[677,5447,25]],
                    [[677,99999999]], [[677,25]], [[True,5447]], 'bad', [[677,'5447']]]:
            self.reject(lambda d, b=bad: d['constellations'][index]['lineSets'][0].update(edges=b),doc)
        for bad in [[677,677],[677,25],[99999999],['677']]:
            self.reject(lambda d, b=bad: d['constellations'][index].update(principalStars=b),doc)
        for field in ('id','version','authorship','justification','licence'):
            self.reject(lambda d, f=field: d['constellations'][index]['lineSets'][0].update({f:''}),doc)
        self.reject(lambda d: d['constellations'][index]['lineSets'][0].update(kind='boundary'),doc)
        self.reject(lambda d: d['constellations'][index]['lineSets'][0].update(extra=1),doc)
        asterism = deepcopy(self.document)
        a = asterism['asterisms'][0]
        a.pop('datasetRef'); a.update(stars=[91262,102098,97649],edges=[[91262,102098],[102098,97649],[97649,91262]])
        self.assertEqual(self.legacy['asterisms'][0],self.build(asterism).resolve('asterism','SummerTriangle'))
        for field, bad in [('stars',[]),('stars',[25]),('stars',[91262,102098]),('edges',[[91262,25]]),('edges',[])]:
            self.reject(lambda d,f=field,b=bad: d['asterisms'][0].update({f:b}),asterism)
        self.reject(lambda d: d['asterisms'][0].pop('stars'),asterism)

    def test_capabilities_match_definitions_and_scene_projections(self):
        self.build()
        for mutate in [lambda d: d['constellations'][0].update(lineSets=[]),
            lambda d: d['constellations'][0]['capabilities'].update(scenes=['Asterism']),
            lambda d: d['constellations'][0]['capabilities'].update(scenes=['Unknown']),
            lambda d: d['constellations'][0]['capabilities'].update(scenes=[True]),
            lambda d: d['constellations'][0]['capabilities'].update(scenes=['HorizonView','HorizonView']),
            lambda d: d['constellations'][0]['capabilities'].update(projections=['Unknown']),
            lambda d: d['constellations'][0]['capabilities'].update(projections=['Gnomonic']),
            lambda d: d['constellations'][0]['capabilities'].update(projections='Gnomonic'),
            lambda d: d['constellations'][0]['capabilities'].update(extra=True),
            lambda d: d['constellations'][0]['boundary'].update(available=True),
            lambda d: d['constellations'][0]['boundary'].update(datasetRef='anything'),
            lambda d: d['asterisms'][0]['capabilities'].update(scenes=['SingleConstellation']),
            lambda d: d['asterisms'][0]['capabilities'].update(projections=[])]:
            self.reject(mutate)
        disabled = deepcopy(self.document)
        disabled['constellations'][0]['capabilities'] = dict(scenes=[],projections=[])
        self.build(disabled)  # definition available without advertised rendering is valid

    def test_every_schema_required_field_is_enforced(self):
        schema=json.loads((C/'schemas/constellations-v1.schema.json').read_bytes())
        tested=set()
        def walk(node, value, path, document):
            if isinstance(value,dict):
                required = list(node.get('required',[]))
                for branch in node.get('oneOf',[]):
                    if all(k in value for k in branch.get('required',[])):
                        required.extend(branch.get('required',[]))
                for key in required:
                    identity = tuple(p if isinstance(p,str) else '[]' for p in path)+(key,)
                    if identity in tested: continue
                    modified=deepcopy(document); target=modified
                    for part in path: target=target[part]
                    target.pop(key)
                    with self.subTest(path=path,key=key):
                        with self.assertRaises(registry.RegistryError): self.build(modified)
                    tested.add(identity)
                for key,child in node.get('properties',{}).items():
                    if key in value: walk(child,value[key],path+[key],document)
            elif isinstance(value,list):
                for i,child in enumerate(value): walk(node['items'],child,path+[i],document)
        walk(schema,self.document,[],self.document)
        walk(schema,native_document(),[],native_document())
        native_asterism = deepcopy(self.document)
        native_asterism['asterisms'][0].pop('datasetRef')
        native_asterism['asterisms'][0].update(stars=[91262,102098,97649],edges=[[91262,102098],[102098,97649],[97649,91262]])
        walk(schema,native_asterism,[],native_asterism)
        def required_paths(node,path=()):
            found={path+(k,) for k in node.get('required',[])}
            for branch in node.get('oneOf',[]): found.update(path+(k,) for k in branch.get('required',[]))
            for k,child in node.get('properties',{}).items(): found.update(required_paths(child,path+(k,)))
            if 'items' in node: found.update(required_paths(node['items'],path+('[]',)))
            return found
        self.assertEqual(required_paths(schema),tested)
        self.assertGreater(len(tested),30)

    def test_rejections_are_deterministic_and_loader_is_controlled(self):
        mutate=lambda d: d['constellations'][0].update(iau='bad')
        self.assertEqual(self.reject(mutate),self.reject(mutate))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'registry.json'
            for raw in [b'{', b'\xff', b'{}\r\n', json.dumps(self.document).encode('utf-16')]:
                path.write_bytes(raw)
                with self.assertRaises(registry.RegistryError): registry.load(path)
            with self.assertRaises(registry.RegistryError): registry.load(Path(tmp)/'missing')

    def test_python_scene_parity_and_native_acceptance(self):
        value=self.build()
        for scene in ('SingleConstellation','MultipleConstellations','HorizonView'):
            self.assertEqual({'ORI','UMI','LYR','CYG','AQL'},set(value.codes(scene)))
        request=json.loads((ROOT/'examples/orion.json').read_bytes())
        for code in [e['code'] for e in self.document['constellations']]:
            request['skyChart']['constellationCode']=code
            if code in value.codes('SingleConstellation'): validate(request)
            else:
                with self.assertRaisesRegex(ScientificError,'Invalid constellation codes'): validate(request)
        request['skyChart']['constellationCode']='AND'
        with installed(self.build(native_document())): validate(request)

    def test_native_asterism_is_data_only_with_parent_resolution_and_required_labels(self):
        from astro_renderer.charts import chart_scene, draw_chart
        import matplotlib.pyplot as plt
        doc = deepcopy(self.document)
        a = doc['asterisms'][0]
        a.pop('datasetRef')
        a.update(stars=[91262,102098,97649],edges=[[91262,102098],[102098,97649],[97649,91262]])
        value = self.build(doc)
        request = json.loads((ROOT/'examples/summer-triangle.json').read_bytes())
        with installed(value):
            validate(request)
            geometry,science = chart_scene(request,self.catalog,self.legacy)
            fig = draw_chart(geometry,science,request,dict(background='white',foreground='black',line='#555555'))
            try:
                labels = [text.get_text() for text in fig.axes[0].texts]
                for name in ('Vega','Deneb','Altair'): self.assertIn(name,labels)
            finally: plt.close(fig)
            block=value.provenance(request)
        self.assertEqual(['LYR','CYG','AQL','SummerTriangle'],[item['code'] for item in block['used']])
        self.assertEqual(['legacy','legacy','legacy','registry'],[item['source'] for item in block['used']])
        # Capability for another scene does not make all-sky HorizonView draw it.
        doc=native_document()
        entry=next(e for e in doc['constellations'] if e['code']=='AND')
        entry['capabilities']=dict(scenes=['SingleConstellation'],projections=['Gnomonic'])
        self.assertNotIn('AND',self.build(doc).codes('HorizonView'))

    def test_generator_is_deterministic_and_generated_bytes_are_current(self):
        spec=importlib.util.spec_from_file_location('generate_registry_dotnet',ROOT/'tools/generate_registry_dotnet.py')
        generator=importlib.util.module_from_spec(spec); spec.loader.exec_module(generator)
        expected=generator.generate()
        self.assertEqual(expected,generator.generate())
        self.assertNotIn(b'\r',expected)
        self.assertEqual(expected,(ROOT/generator.OUTPUT).read_bytes(),
            'Generated registry stale/edited: run tools/generate_registry_dotnet.py with pinned Python')
        self.assertIn(hashlib.sha256((C/'constellations-v1.json').read_bytes()).hexdigest().encode(),expected)

    def test_native_and_mixed_requests_render_with_complete_provenance(self):
        from astro_renderer.__main__ import render
        value=self.build(native_document())
        for codes in [['AND'],['ORI','AND']]:
            request=json.loads((ROOT/'examples/orion.json').read_bytes())
            chart=request['skyChart']; chart.pop('constellationCode',None)
            chart.update(sceneType='SingleConstellation' if len(codes)==1 else 'MultipleConstellations',constellationCodes=codes)
            with installed(value), tempfile.TemporaryDirectory() as tmp:
                render(request,tmp,formats='svg')
                manifest=json.loads((Path(tmp)/'manifest.json').read_bytes())
            self.assertEqual(self.legacy,manifest['lineSet'])
            self.assertEqual(hashlib.sha256((C/'scene-definitions-v1.json').read_bytes()).hexdigest(),manifest['lineSetSha256'])
            block=manifest['registryDefinitions']
            self.assertEqual('registryDefinitions',list(manifest)[list(manifest).index('lineSetSha256')+1])
            self.assertEqual(value.sha256,block['registrySha256'])
            self.assertEqual('2026.1',block['registryVersion'])
            self.assertEqual(codes,[d['code'] for d in block['used']])
            self.assertEqual(['registry'] if len(codes)==1 else ['legacy','registry'],[d['source'] for d in block['used']])
            for definition in block['used']:
                raw=json.dumps(value.resolve(definition['kind'],definition['code']),sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')
                self.assertEqual(hashlib.sha256(raw).hexdigest(),definition['definitionSha256'])
            self.assertIn([677,5447],manifest['geometry']['edges'])
        request=json.loads((ROOT/'examples/orion.json').read_bytes())
        self.assertIsNone(self.build().provenance(request))


if __name__=='__main__': unittest.main()
