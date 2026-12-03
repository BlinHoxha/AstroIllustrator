"""AST-SKY-001: geometry, visibility, SOFA configuration and artifact checks.

AC7 assumptions: ICRS J2000 catalogue positions, angular proper motion only
(no parallax/radial velocity); UTC; bundled IERS UT1/polar motion; WGS84;
airless. ERFA is the installed SOFA implementation, not an independent model.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest
import warnings

import erfa
import numpy as np
import astropy.units as u
from astropy.coordinates import AltAz, EarthLocation, SkyCoord, TETE, GeocentricTrueEcliptic, BarycentricMeanEcliptic
from astropy.time import Time
from astropy.utils import iers

from astro_renderer.__main__ import CATALOGS, render
from astro_renderer.astronomy import observer_positions, sky_overlay_positions
from astro_renderer.charts import (chart_scene, draw_chart, glyph_size, sky_vectors, sky_angles, sky_equatorial,
    sky_horizontal, sky_basis, sky_project, sky_inverse, sky_frame, sky_domain,
    sky_arc, sky_clip, sky_label_centres, REQUIRED_LABEL_HIPS, AUTOMATIC_LABEL_MAGNITUDE)
from astro_renderer.contracts import ScientificError, validate, resolve_time
from astro_renderer.localization import catalogue, labels

ROOT = Path(__file__).resolve().parents[2]
CATALOG = json.loads((CATALOGS / 'bright-hyg-v41.json').read_bytes())
DEFINITIONS = json.loads((CATALOGS / 'scene-definitions-v1.json').read_bytes())


def request(scene='FullSky', latitude=42.67272, pole='North', reference=False):
    chart = dict(sceneType=scene, projection='AzimuthalEquidistant' if scene == 'PolarSky' else 'Stereographic',
                 magnitudeLimit=5, constellationLabels='all')
    if not reference:
        chart.update(observer=dict(latitude=latitude, longitude=151.21 if latitude < 0 else 21.16688,
                     elevationMeters=0 if latitude < 0 else 597),timeUtc='2027-01-15T21:00:00Z')
    if scene == 'SkyView':
        chart.update(centerAzimuthDegrees=180,centerAltitudeDegrees=30,horizontalFieldOfViewDegrees=120,page='Landscape')
    if scene == 'PolarSky':
        chart.update(pole=pole,maxPolarDistanceDegrees=90)
    return dict(schemaVersion='2.1',illustrationType='SkyChart',language='sq',preset='PrintMonochrome',skyChart=chart)


class SkyViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = {}

    def scene(self, value):
        key = json.dumps(value,sort_keys=True)
        if key not in self.cache:
            validate(value)
            self.cache[key] = chart_scene(value,CATALOG,DEFINITIONS)
        return self.cache[key]

    def test_ac2_stereographic_radius_position_angle_and_local_scale(self):
        projection = sky_frame(request('SkyView')['skyChart'])[0]
        center,right,up = sky_basis(180,30)
        measurements = []
        for theta in (0,30,60):
            t = math.radians(theta)
            radial = math.cos(t)*center+math.sin(t)*right
            xy = sky_project([radial],projection)[0]
            np.testing.assert_allclose(xy,[2*math.tan(t/2),0],atol=1e-9)
            for pa in (0,45,120,270):
                a = math.radians(pa)
                v = math.cos(t)*center+math.sin(t)*(math.cos(a)*right+math.sin(a)*up)
                np.testing.assert_allclose(sky_project([v],projection)[0],2*math.tan(t/2)*np.array([math.cos(a),math.sin(a)]),atol=1e-9)
            eps = 1e-6
            tangent = -math.sin(t)*center+math.cos(t)*right
            lengths = []
            for direction in (tangent,up):
                plus = math.cos(eps)*radial+math.sin(eps)*direction
                minus = math.cos(eps)*radial-math.sin(eps)*direction
                lengths.append(np.linalg.norm(sky_project([plus],projection)-sky_project([minus],projection))/(2*eps))
            self.assertAlmostEqual(lengths[0]/lengths[1],1,delta=1e-6)
            np.testing.assert_allclose(lengths,[1/math.cos(t/2)**2]*2,rtol=1e-6)
            measurements.append((theta,lengths))
        print('AC2 local scales (centre, mid-field, edge):',measurements)
        horizon_chart = request('SkyView')['skyChart']
        horizon_chart['centerAltitudeDegrees'] = 0
        p,bounds,_,_ = sky_frame(horizon_chart)
        geometry = dict(sceneType='SkyView',projection=p,bounds=bounds)
        self.assertFalse(sky_domain([-sky_basis(180,0)[0]],geometry)[0])

    def test_ac2_polar_radius_and_inverse_both_poles(self):
        for pole in ('North','South'):
            for reference in (True,False):
                projection = sky_frame(request('PolarSky',pole=pole,reference=reference)['skyChart'])[0]
                sign = 1 if pole == 'North' else -1
                v = sky_vectors([0,45,180,350],sign*np.array([90,75,30,-20]))
                xy = sky_project(v,projection)
                np.testing.assert_allclose(np.linalg.norm(xy,axis=1),np.radians([0,15,60,110]),atol=1e-9)
                np.testing.assert_allclose(sky_inverse(xy,projection),v,atol=1e-12)
                self.assertIsNone(projection['horizontalFieldOfViewDegrees'])
                self.assertEqual(len(projection['frameSamples']),8)
                for sample in projection['frameSamples']:
                    vector = sky_inverse([[sample['x'],sample['y']]],projection)
                    if reference:
                        self.assertIsNone(sample['altitudeDegrees'])
                    else:
                        az,alt = sky_angles(sky_horizontal(vector,42.67272))
                        self.assertAlmostEqual(float(az[0]),sample['azimuthDegrees'],delta=1e-6)
                        self.assertAlmostEqual(float(alt[0]),sample['altitudeDegrees'],delta=1e-6)

    def test_ac3_landscape_frame_and_inverse(self):
        geometry,_ = self.scene(request('SkyView'))
        p = geometry['projection']
        self.assertEqual(p['horizontalFieldOfViewDegrees'],120)
        self.assertEqual(geometry['pageMillimeters'],[247,170])
        w,h = geometry['plotMillimeters']
        self.assertAlmostEqual(p['verticalFieldOfViewDegrees'],math.degrees(4*math.atan(math.tan(math.pi/6)*h/w)),delta=1e-9)
        for sample in p['frameSamples']:
            az,alt = sky_angles(sky_inverse([[sample['x'],sample['y']]],p))
            self.assertAlmostEqual(float(az[0]),sample['azimuthDegrees'],delta=1e-6)
            self.assertAlmostEqual(float(alt[0]),sample['altitudeDegrees'],delta=1e-6)
        for path in geometry['polylines']:
            xy = np.array(path['xy'])
            self.assertTrue(np.all(xy[:,0] >= geometry['bounds'][0]-1e-9))
            self.assertTrue(np.all(xy[:,0] <= geometry['bounds'][1]+1e-9))
            self.assertTrue(np.all(xy[:,1] >= geometry['bounds'][2]-1e-9))
            self.assertTrue(np.all(xy[:,1] <= geometry['bounds'][3]+1e-9))

    def test_ac4_ac6_complete_catalogue_and_horizon_coordinate_parity(self):
        stars = [s for s in CATALOG['stars'] if s['magnitude'] <= 5]
        for scene in ('SkyView','FullSky'):
            value = request(scene)
            geometry,science = self.scene(value)
            alt,az,_ = observer_positions(stars,value['skyChart'])
            vectors = sky_vectors(az,alt)
            mask = sky_domain(vectors,geometry) & (alt >= 0)
            expected = {s['hip']:(float(a),float(z)) for s,a,z,m in zip(stars,alt,az,mask) if m}
            self.assertEqual({p['hip'] for p in geometry['points']},set(expected))
            for p in geometry['points']:
                np.testing.assert_allclose([p['altitudeDeg'],p['azimuthDeg']],expected[p['hip']],atol=1e-9,rtol=0)
            horizon = copy.deepcopy(value)
            horizon['skyChart'] = dict(sceneType='HorizonView',projection='AltitudeAzimuth',magnitudeLimit=5,
                observer=value['skyChart']['observer'],timeUtc=value['skyChart']['timeUtc'],azimuthCenterDegrees=180,fieldOfViewDegrees=180)
            old,_ = chart_scene(horizon,CATALOG,DEFINITIONS)
            shared = {p['hip']:p for p in old['points']}
            for p in geometry['points']:
                if p['hip'] in shared:
                    np.testing.assert_allclose([p['altitudeDeg'],p['azimuthDeg']],
                        [shared[p['hip']]['altitudeDeg'],shared[p['hip']]['azimuthDeg']],atol=1e-9,rtol=0)
            self.assertEqual(science['visibilityCounts']['withinMagnitudeLimit'],len(stars))

    def test_ac4_ac6_ac10_polar_modes_and_circumpolar_regions(self):
        stars = [s for s in CATALOG['stars'] if s['magnitude'] <= 5]
        for pole,latitude,reference in [('North',42.67272,True),('South',42.67272,True),
                ('North',42.67272,False),('South',42.67272,False),('South',-33.87,False)]:
            value = request('PolarSky',latitude,pole,reference)
            geometry,science = self.scene(value)
            sign = 1 if pole == 'North' else -1
            if reference:
                expected = {s['hip'] for s in stars if 90-sign*s['decDeg'] <= 90}
                self.assertEqual({p['hip'] for p in geometry['points']},expected)
                self.assertFalse(any(p['kind']=='horizon' for p in geometry['polylines']))
                self.assertEqual(len([m for m in geometry['markers'] if m['kind']=='rightAscension']),12)
            else:
                alt,az,_ = observer_positions(stars,value['skyChart'])
                eq = sky_equatorial(sky_vectors(az,alt),latitude)
                _,decs = sky_angles(eq)
                expected = {s['hip'] for s,dec in zip(stars,decs) if 90-sign*dec <= 90}
                self.assertEqual({p['hip'] for p in geometry['points']},expected)
                self.assertAlmostEqual(geometry['circumpolarLimit']['declinationDegrees'],sign*(90-abs(latitude)),delta=1e-6)
                for p in geometry['points']:
                    self.assertEqual(p['visibility']=='visible',p['altitudeDeg']>=0)
                    h = math.radians(p['hourAngleDegrees'])
                    dec = math.radians(p['declinationDegrees'])
                    phi = math.radians(latitude)
                    altitude = math.degrees(math.asin(math.sin(phi)*math.sin(dec)+math.cos(phi)*math.cos(dec)*math.cos(h)))
                    self.assertAlmostEqual(altitude,p['altitudeDeg'],delta=1e-6)
                    horizontal = sky_horizontal([p['vector']],latitude)
                    a,z = sky_angles(horizontal)
                    self.assertAlmostEqual(float(z[0]),p['altitudeDeg'],delta=1e-6)
                    if 90-sign*p['declinationDegrees'] < abs(latitude):
                        self.assertEqual(p['visibility']=='visible',sign*latitude>0)
                value['skyChart']['belowHorizon'] = 'Hide'
                hidden,_ = self.scene(value)
                self.assertEqual({p['hip'] for p in hidden['points']},{p['hip'] for p in geometry['points'] if p['visibility']=='visible'})

    def test_ac5_spherical_samples_no_gaps_and_boundary_endpoints(self):
        wide_polar = request('PolarSky',reference=True)
        wide_polar['skyChart']['maxPolarDistanceDegrees'] = 120
        for value in (request('SkyView'),request('FullSky'),request('PolarSky'),request('PolarSky',pole='South'),wide_polar):
            geometry,_ = self.scene(value)
            for path in geometry['polylines']:
                vectors = np.array(path['vectors'])
                angles = np.degrees(np.arctan2(np.linalg.norm(np.cross(vectors[:-1],vectors[1:]),axis=1),np.sum(vectors[:-1]*vectors[1:],axis=1)))
                self.assertTrue(np.all(angles <= .500000001))
                mid = vectors[:-1]+vectors[1:]
                mid /= np.linalg.norm(mid,axis=1)[:,None]
                self.assertTrue(sky_domain(mid,geometry).all())
                if geometry['mode']=='ObserverAware':
                    horizontal = sky_horizontal(mid,geometry['latitudeDegrees']) if geometry['sceneType']=='PolarSky' else mid
                    if path['visibility']=='visible':
                        self.assertTrue(np.all(horizontal[:,2]>=-1e-10))
                    else:
                        self.assertTrue(np.all(horizontal[:,2]<=1e-10))
        geometry,_ = self.scene(request('FullSky'))
        clipped = sky_clip(sky_arc(sky_vectors(30,-20),sky_vectors(30,20)),geometry,'test')
        self.assertEqual(len(clipped),1)
        self.assertAlmostEqual(clipped[0]['vectors'][0][2],0,delta=1e-10)

    def test_ac7_sofa_configuration_at_two_observers(self):
        selected = [s for s in CATALOG['stars'] if s['hip'] in {11767,32349,27989,24436,91262,102098,97649,71683,30438,65474,80763,113368}]
        self.assertGreaterEqual(len(selected),10)
        table = iers.earth_orientation_table.get()
        for latitude in (42.67272,-33.87):
            payload = request(latitude=latitude)['skyChart']
            alt,az,_ = observer_positions(selected,payload)
            t = Time(resolve_time(payload))
            xp,yp = table.pm_xy(t)
            ra,dec = np.radians([s['raDeg'] for s in selected]),np.radians([s['decDeg'] for s in selected])
            pmra = np.radians(np.array([s['pmRaCosDecMasYr'] for s in selected])/3600000)/np.cos(dec)
            pmdec = np.radians(np.array([s['pmDecMasYr'] for s in selected])/3600000)
            obs = payload['observer']
            aob,zob,*_ = erfa.atco13(ra,dec,pmra,pmdec,0,0,t.jd1,t.jd2,float(t.delta_ut1_utc),
                 math.radians(obs['longitude']),math.radians(latitude),obs['elevationMeters'],xp.to_value(u.rad),yp.to_value(u.rad),0,0,0,.55)
            reference = sky_vectors(np.degrees(aob),90-np.degrees(zob))
            actual = sky_vectors(az,alt)
            residual = np.degrees(np.arctan2(np.linalg.norm(np.cross(actual,reference),axis=1),np.sum(actual*reference,axis=1)))*3600
            print('AC7 SOFA maximum residual arcsec',latitude,float(max(residual)))
            self.assertLessEqual(float(max(residual)),1)

    def test_ac7_true_poles_polaris_and_sirius_culmination(self):
        for latitude in (42.67272,-33.87):
            payload = request(latitude=latitude)['skyChart']
            pole = sky_overlay_positions(np.array([0.]),np.array([90. if latitude>0 else -90.]),payload,'equatorial')
            altitude = sky_angles(pole)[1][0]
            print('AC7 true pole altitude / latitude degrees',float(altitude),abs(latitude))
            self.assertAlmostEqual(float(altitude),abs(latitude),delta=.001)
        payload = request()['skyChart']
        star = next(s for s in CATALOG['stars'] if s['hip']==11767)
        alt,az,_ = observer_positions([star],payload)
        h,dec = sky_angles(sky_equatorial(sky_vectors(az,alt),42.67272))
        predicted = np.degrees(np.arcsin(np.sin(np.radians(42.67272))*np.sin(np.radians(dec))+
                     np.cos(np.radians(42.67272))*np.cos(np.radians(dec))*np.cos(np.radians(h))))
        np.testing.assert_allclose(predicted,alt,atol=.01)
        print('AC7 Polaris altitude / spherical prediction degrees',float(alt[0]),float(predicted[0]))
        sirius = next(s for s in CATALOG['stars'] if s['hip']==32349)
        instant = Time(resolve_time(payload))
        times = instant+np.arange(0,86164.1,30)*u.s
        source = SkyCoord(ra=sirius['raDeg']*u.deg,dec=sirius['decDeg']*u.deg,
            pm_ra_cosdec=sirius['pmRaCosDecMasYr']*u.mas/u.yr,pm_dec=sirius['pmDecMasYr']*u.mas/u.yr,frame='icrs',obstime=Time('J2000'))
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',erfa.ErfaWarning)
            evolved = source.apply_space_motion(new_obstime=times)
        location = EarthLocation.from_geodetic(21.16688*u.deg,42.67272*u.deg,597*u.m)
        observed = SkyCoord(ra=evolved.ra,dec=evolved.dec,frame='icrs').transform_to(AltAz(obstime=times,location=location,pressure=0*u.hPa))
        index = int(np.argmax(observed.alt.deg))
        _,decs = sky_angles(sky_equatorial(sky_vectors(observed.az.deg,observed.alt.deg),42.67272))
        maximum = 90-abs(42.67272-decs[index])
        print('AC7 Sirius 30-second sampled maximum / culmination / declination degrees',float(observed.alt.deg[index]),float(maximum),float(decs[index]))
        self.assertAlmostEqual(float(observed.alt.deg[index]),float(maximum),delta=.01)

    def test_ac8_grid_ecliptic_frames_and_albanian_cardinals(self):
        value = request('FullSky')
        value['skyChart']['overlays'] = ['horizon','cardinals','altAzGrid','equatorialGrid','ecliptic']
        geometry,_ = self.scene(value)
        cardinals = [p for p in geometry['markers'] if p['kind']=='cardinal']
        self.assertEqual([p['text'] for p in cardinals],['V','L','J','P'])
        az,alt = sky_angles([p['vector'] for p in cardinals])
        np.testing.assert_allclose(az,[0,90,180,270],atol=1e-6)
        np.testing.assert_allclose(alt,0,atol=1e-6)
        for frame in ('equatorial','ecliptic'):
            vectors = sky_overlay_positions(np.array([0.,180.]),np.array([0.,0.]),value['skyChart'],frame)
            h,dec = sky_angles(sky_equatorial(vectors,42.67272))
            self.assertTrue(np.all(np.abs(dec)<.01))
        for path in geometry['polylines']:
            if path['kind']=='altAzGrid' and 'altitudeDegrees' in path['identity']:
                alt = sky_angles(path['vectors'])[1]
                np.testing.assert_allclose(alt,path['identity']['altitudeDegrees'],atol=1e-6)
            if path['kind']=='equatorialGrid':
                v = np.array(path['vectors'])[len(path['vectors'])//2]
                # The non-clipped samples come from the declared TETE grid.
                identity = path['identity']
                if 'declinationDegrees' in identity:
                    self.assertAlmostEqual(float(sky_angles(sky_equatorial([v],42.67272))[1][0]),identity['declinationDegrees'],delta=.01)

    def test_ac8_nominal_declared_frames_to_one_microdegree(self):
        payload = request()['skyChart']
        time = Time(resolve_time(payload))
        location = EarthLocation.from_geodetic(21.16688*u.deg,42.67272*u.deg,597*u.m)
        longitude = np.array([0.,90.,180.,270.])
        latitude = np.array([-60.,-30.,0.,60.])
        for frame in ('equatorial','ecliptic'):
            for reference in (False,True):
                vectors = sky_overlay_positions(longitude,latitude,None if reference else payload,frame)
                lon,lat = sky_angles(vectors)
                if reference:
                    recovered = SkyCoord(ra=lon*u.deg,dec=lat*u.deg,frame='icrs')
                    target = 'icrs' if frame=='equatorial' else BarycentricMeanEcliptic(equinox=Time('J2000'))
                else:
                    recovered = SkyCoord(az=lon*u.deg,alt=lat*u.deg,frame=AltAz(obstime=time,location=location,pressure=0*u.hPa))
                    target = (TETE(obstime=time,location=EarthLocation.from_geocentric(0,0,0,unit=u.m)) if frame=='equatorial'
                              else GeocentricTrueEcliptic(equinox=time,obstime=time))
                nominal = recovered.transform_to(target).spherical
                error = (nominal.lon.deg-longitude+180)%360-180
                np.testing.assert_allclose(error,0,atol=1e-6)
                np.testing.assert_allclose(nominal.lat.deg,latitude,atol=1e-6)

    def test_ac9_label_centres_wraparound_fallback_and_extents(self):
        geometry,_ = self.scene(request('PolarSky',reference=True))
        points = [dict(hip=1,constellation='UMI'),dict(hip=2,constellation='UMI')]
        vectors = sky_vectors([359,1],[80,80])
        entries = sky_label_centres(points,vectors,np.array([True,True]),geometry,request('PolarSky',reference=True),{'UMI'})
        lon,lat = sky_angles(entries[0]['centerVector'])
        self.assertLess(min(float(lon),360-float(lon)),1e-6)
        for value in (request('SkyView'),request('FullSky'),request('PolarSky',reference=True)):
            g,_ = self.scene(value)
            terms = {e['appCode']:e for e in catalogue()['constellations']}
            boxes = []
            for label in g['labels']:
                entry = terms[label['code']]
                approved = entry['status']=='approved' and entry.get('displayName') is not None
                self.assertEqual(label['text'],entry['displayName'] if approved else entry['internationalName'])
                self.assertEqual(label['nameStatus'],entry['status'])
                members = [p['vector'] for p in g['points'] if p['constellation']==label['code'] and p['visibility']=='visible']
                if len(members)>=2:
                    center = np.sum(members,axis=0)
                    center /= np.linalg.norm(center)
                    np.testing.assert_allclose(label['centerVector'],center,atol=1e-12)
            for label in g['starLabels']+g['labels']:
                if label['status']!='placed':
                    continue
                if 'code' in label:
                    self.assertLessEqual(label['offsetFraction'],.030000001)
                self.assertTrue(sky_domain(sky_inverse([label['position']],g['projection']),g)[0])
                a = label['extentPixels']
                for b in boxes:
                    self.assertFalse(a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1])
                boxes.append(a)

    def test_r1_polar_ra_handedness_against_catalogue_in_both_modes_and_poles(self):
        # Independent astronomical relationship: increasing RA is clockwise
        # looking up at NCP, counterclockwise at SCP, including observed places.
        stars = [s for s in CATALOG['stars'] if abs(s['decDeg'])>50 and s['magnitude']<=5]
        for pole,latitude in (('North',42.67272),('South',-33.87)):
            sign = 1 if pole == 'North' else -1
            for reference in (True,False):
                value = request('PolarSky',latitude,pole,reference)
                projection = sky_frame(value['skyChart'])[0]
                selected = [s for s in stars if sign*s['decDeg']>50]
                if reference:
                    ra = np.array([s['raDeg'] for s in selected])
                    vectors = sky_vectors(ra,[s['decDeg'] for s in selected])
                else:
                    alt,az,_ = observer_positions(selected,value['skyChart'])
                    vectors = sky_equatorial(sky_vectors(az,alt),latitude)
                    # H = local sidereal time - RA: of-date RA differences
                    # are negative H differences. J2000 RA is not of-date RA,
                    # especially near Polaris where precession changes it rapidly.
                    payload = value['skyChart']
                    t = Time(resolve_time(payload))
                    xp,yp = iers.earth_orientation_table.get().pm_xy(t)
                    cat_ra = np.radians([s['raDeg'] for s in selected])
                    cat_dec = np.radians([s['decDeg'] for s in selected])
                    pmra = np.radians(np.array([s['pmRaCosDecMasYr'] for s in selected])/3600000)/np.cos(cat_dec)
                    pmdec = np.radians(np.array([s['pmDecMasYr'] for s in selected])/3600000)
                    obs = payload['observer']
                    observed_hour_angle = erfa.atco13(cat_ra,cat_dec,pmra,pmdec,0,0,t.jd1,t.jd2,float(t.delta_ut1_utc),
                        math.radians(obs['longitude']),math.radians(latitude),obs['elevationMeters'],
                        xp.to_value(u.rad),yp.to_value(u.rad),0,0,0,.55)[2]
                    ra = -np.degrees(observed_hour_angle)
                xy = sky_project(vectors,projection)
                checked = 0
                for i,a in enumerate(selected):
                    for j,b in enumerate(selected[i+1:],start=i+1):
                        ra_delta = (ra[j]-ra[i]+180)%360-180
                        if not 1 < abs(ra_delta) < 179:
                            continue  # avoid nearly coincident/antipodal angle noise
                        cross = xy[i,0]*xy[j,1]-xy[i,1]*xy[j,0]
                        self.assertGreater(-sign*ra_delta*cross,0,(pole,reference,a['hip'],b['hip']))
                        checked += 1
                self.assertGreater(checked,100)

    def test_r1_cardinal_zenith_and_known_star_sides(self):
        for pole,latitude,east_side in (('North',42.67272,1),('South',-33.87,-1)):
            geometry,_ = self.scene(request('PolarSky',latitude,pole))
            # Cardinal anchors E/W are outside the default 90-degree cap by a
            # floating point epsilon at some latitudes: project exact anchors.
            horizontal = sky_vectors([0 if pole=='North' else 180,90,270,0],[0,0,0,90])
            xy = sky_project(sky_equatorial(horizontal,latitude),geometry['projection'])
            north_or_south,east,west,zenith = xy
            self.assertLess(north_or_south[1],0)
            self.assertGreater(zenith[1],0)
            self.assertGreater(east_side*(east[0]-north_or_south[0]),0)
            self.assertLess(east_side*(west[0]-north_or_south[0]),0)
            for marker in geometry['markers']:
                if marker['kind']=='cardinal' and marker['text']=='L':
                    self.assertGreater(east_side*marker['x'],0)
            if pole=='North':
                points = {p['hip']:p for p in geometry['points']}
                self.assertAlmostEqual(points[3179]['azimuthDeg'],316,delta=1)  # Schedar, Cassiopeia
                self.assertAlmostEqual(points[54061]['azimuthDeg'],39,delta=1)  # Dubhe, Big Dipper
                self.assertLess(points[3179]['x'],0)
                self.assertGreater(points[54061]['x'],0)

    def test_r1_circumpolar_angular_order_agrees_with_fullsky(self):
        for pole,latitude in (('North',42.67272),('South',-33.87)):
            polar,_ = self.scene(request('PolarSky',latitude,pole))
            full,_ = self.scene(request('FullSky',latitude))
            sign = 1 if pole=='North' else -1
            # Ten actual circumpolar stars nearest the pole, independently
            # projected in the zenith-centred FullSky plane.
            stars = sorted((p for p in polar['points'] if sign*p['declinationDegrees']>90-abs(latitude)),
                           key=lambda p:-sign*p['declinationDegrees'])[:10]
            self.assertEqual(len(stars),10)
            hips = {p['hip'] for p in stars}
            full_pole = sky_project(sky_horizontal([[0,0,sign]],latitude),full['projection'])[0]
            def order(points,center):
                result = sorted((math.atan2(p['y']-center[1],p['x']-center[0]),p['hip']) for p in points if p['hip'] in hips)
                ids = [hip for _,hip in result]
                index = ids.index(min(ids))
                return ids[index:]+ids[:index]
            self.assertEqual(order(stars,(0,0)),order(full['points'],full_pole))

    def test_r2_all_eligible_labels_placement_collisions_and_leaders(self):
        import matplotlib.pyplot as plt
        from matplotlib.path import Path as MplPath
        from matplotlib.transforms import Bbox
        terms = {s['hip'] for s in catalogue()['stars']}
        for path in sorted((ROOT/'examples/sky-views').glob('*.json')):
            value = json.loads(path.read_bytes())
            geometry,science = self.scene(value)
            points = geometry['points']
            eligible = {p['hip'] for p in points if p['visibility']=='visible' and
                        (p['hip'] in REQUIRED_LABEL_HIPS or (p['hip'] in terms and p['magnitude']<=AUTOMATIC_LABEL_MAGNITUDE))}
            self.assertEqual({label['hip'] for label in geometry['starLabels']},eligible)
            fig = draw_chart(geometry,science,value,dict(background='white',foreground='black',line='#555555'))
            try:
                fig.canvas.draw()
                ax = fig.axes[0]
                positions = ax.transData.transform([[p['x'],p['y']] for p in points])
                radii = np.array([math.sqrt(glyph_size(p['magnitude']))*fig.dpi/144+2+
                                  (.5*fig.dpi/144 if p['visibility']=='belowHorizon' else 0) for p in points])
                placed = {label['hip']:label for label in geometry['starLabels'] if label['status']=='placed'}
                if geometry['sceneType']=='SkyView':
                    self.assertIn(32349,placed,'Sirius must be labelled in the pilot')
                if geometry['sceneType']=='FullSky':
                    self.assertTrue({32349,24608,24436,27989,21421,37279}<=placed.keys())
                for label in geometry['starLabels']:
                    own = next(i for i,p in enumerate(points) if p['hip']==label['hip'])
                    if label['status']!='placed':
                        trials = label['rejectedCandidates']
                        self.assertTrue(trials)
                        for trial in trials:
                            self.assertTrue(trial['blockers'])
                            self.assertTrue(all(b['kind'] in ('glyph','label','marker','line','margin','leader') for b in trial['blockers']))
                            self.assertFalse(any(b['kind']=='glyph' and b['hip']==label['hip'] for b in trial['blockers']))
                        continue
                    box = np.array(label['extentPixels'])
                    distances = np.linalg.norm(np.maximum(np.maximum(box[:2]-positions,positions-box[2:]),0),axis=1)
                    self.assertIn('leader',label)
                    leader = label['leader']
                    if leader is None:
                        self.assertEqual(int(np.argmin(distances-radii)),own,label['text'])
                        # Adjacent labels clear their own glyph by <=3 pixels.
                        self.assertLessEqual(distances[own]-radii[own],3.00000001)
                    else:
                        start,end = np.array(leader['endpointsPixels'])
                        np.testing.assert_allclose(ax.transData.transform(leader['endpoints']),[start,end],atol=1e-9)
                        self.assertLessEqual(leader['lengthPoints'],40)
                        self.assertAlmostEqual(leader['lengthPoints'],np.linalg.norm(end-start)*72/fig.dpi)
                        self.assertTrue(box[0]-1e-9<=start[0]<=box[2]+1e-9 and box[1]-1e-9<=start[1]<=box[3]+1e-9)
                        self.assertLess(min(abs(start[0]-box[0]),abs(start[0]-box[2]),
                                            abs(start[1]-box[1]),abs(start[1]-box[3])),1e-8)
                        ink_radii = radii-2
                        self.assertAlmostEqual(np.linalg.norm(end-positions[own]),ink_radii[own],delta=1e-8)
                        endpoint_distances = np.linalg.norm(positions-end,axis=1)-ink_radii
                        self.assertGreaterEqual(np.min(np.delete(endpoint_distances,own)),-1e-9)
                        delta = end-start
                        t = np.clip(np.sum((positions-start)*delta,axis=1)/(delta@delta),0,1)
                        clearance = np.linalg.norm(positions-(start+t[:,None]*delta),axis=1)-ink_radii
                        self.assertTrue(np.all(np.delete(clearance,own)>=.8*fig.dpi/144-1e-9),label['text'])
                        # Check the actual exported connector, not just metadata.
                        self.assertTrue(any(np.allclose(ax.transData.transform(np.column_stack((line.get_xdata(),line.get_ydata()))),[start,end])
                                            for line in ax.lines),label['text'])
                        for other in geometry['starLabels']+geometry['labels']:
                            if other is label or other['status']!='placed':
                                continue
                            self.assertFalse(MplPath([start,end]).intersects_bbox(Bbox.from_extents(*other['extentPixels']),filled=False),
                                             (label['text'],other['text']))
                    self.assertTrue(np.all(distances>=radii-1e-9),label['text'])
                    self.assertTrue(box[0]>ax.bbox.x0 and box[2]<ax.bbox.x1 and box[1]>ax.bbox.y0 and box[3]<ax.bbox.y1)
                    for line in geometry['polylines']:
                        stroke = .8 if line['kind'] in ('constellation','horizon') else .4
                        pad = stroke*fig.dpi/144+.49
                        bounds = Bbox.from_extents(*(box+np.array([-pad,-pad,pad,pad])))
                        self.assertFalse(MplPath(ax.transData.transform(line['xy'])).intersects_bbox(bounds,filled=False),label['text'])
                    for text in ax.texts:
                        if text.get_text()==label['text']:
                            continue
                        other = text.get_window_extent(fig.canvas.get_renderer())
                        self.assertFalse(Bbox.from_extents(*box).overlaps(other),(label['text'],text.get_text()))
            finally:
                plt.close(fig)

    def test_r3_readable_projection_and_mode_in_both_language_fallbacks(self):
        import matplotlib.pyplot as plt
        for scene,reference in (('SkyView',False),('FullSky',False),('PolarSky',False),('PolarSky',True)):
            value = request(scene,reference=reference)
            geometry,science = self.scene(value)
            identifiers = (geometry['projection']['name'],geometry['mode'])
            for language in ('en','sq'):
                value['language'] = language
                fig = draw_chart(geometry,science,value,dict(background='white',foreground='black',line='#555555'))
                try:
                    captions = '\n'.join(t.get_text() for t in fig.texts)
                    words = labels(value)
                    expected = words['azimuthalEquidistantProjection' if scene=='PolarSky' else 'stereographicProjection']
                    self.assertIn(expected+' | '+words['referenceChart' if reference else 'observerView'],captions)
                    self.assertIn(words['method']+' '+expected,captions)
                    for internal in ('ObserverAware','AzimuthalEquidistant','Stereographic |'):
                        self.assertNotIn(internal,captions)
                    self.assertEqual((geometry['projection']['name'],geometry['mode']),identifiers)
                finally:
                    plt.close(fig)

    def test_ac9_frame_cut_and_outside_centre_omission(self):
        value = request('SkyView')
        geometry,_ = self.scene(value)
        stars = [dict(hip=i,constellation='ORI') for i in (1,2,3)]
        vectors = sky_vectors([175,185,0],[30,30,30])
        inside = sky_domain(vectors,geometry)
        self.assertEqual(inside.tolist(),[True,True,False])
        labels_out = sky_label_centres(stars,vectors,inside,geometry,value,{'ORI'})
        mean = vectors[:2].sum(axis=0)
        mean /= np.linalg.norm(mean)
        np.testing.assert_allclose(labels_out[0]['centerVector'],mean,atol=1e-12)
        # An outside centre must remain outside, with no trial displacement.
        outside = sky_vectors([5,355],[20,20])
        omitted = sky_label_centres(stars[:2],outside,np.array([True,True]),geometry,value,{'ORI'})[0]
        self.assertEqual(omitted['reason'],'centreOutsideDomain')
        self.assertNotIn('position',omitted)

    def test_ac9_print_minima_and_glyph_clearance(self):
        import matplotlib.pyplot as plt
        from matplotlib.text import Text
        for value in (request('SkyView'),request('FullSky'),request('PolarSky',reference=True)):
            geometry,science = self.scene(value)
            fig = draw_chart(geometry,science,value,dict(background='white',foreground='black',line='#555555'))
            try:
                fig.canvas.draw()
                self.assertGreaterEqual(min(t.get_fontsize() for t in fig.findobj(match=Text) if t.get_text()),7)
                positions = fig.axes[0].transData.transform([[p['x'],p['y']] for p in geometry['points']])
                radii = np.array([math.sqrt(glyph_size(p['magnitude']))*fig.dpi/144+2 for p in geometry['points']])
                for label in geometry['starLabels']+geometry['labels']:
                    if label['status']!='placed':
                        continue
                    box = label['extentPixels']
                    distances = np.linalg.norm(np.maximum(np.maximum(np.array(box[:2])-positions,
                                                                     positions-np.array(box[2:])),0),axis=1)
                    self.assertTrue(np.all(distances>=radii-1e-9),label['text'])
            finally:
                plt.close(fig)

    def test_ac10_fullsky_hemispheres_and_equatorial_poles(self):
        for latitude in (0,42.67272,-33.87):
            geometry,_ = self.scene(request(latitude=latitude))
            self.assertTrue(all(p['altitudeDeg']>=0 for p in geometry['points']))
            poles = sky_horizontal(sky_vectors([0,0],[90,-90]),latitude)
            alt = sky_angles(poles)[1]
            np.testing.assert_allclose(alt,[latitude,-latitude],atol=1e-6)
            if latitude==0:
                np.testing.assert_allclose(np.linalg.norm(sky_project(poles,geometry['projection']),axis=1),2,atol=1e-9)

    def test_ac11_repeatability_and_manifest_geometry_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            value = request('SkyView')
            for i in (0,1):
                render(value,Path(folder)/str(i),'svg,pdf')
            for filename in ('chart.svg','chart.pdf'):
                self.assertEqual((Path(folder)/'0'/filename).read_bytes(),(Path(folder)/'1'/filename).read_bytes())
            manifest = json.loads((Path(folder)/'0/manifest.json').read_bytes())
            encoded = json.dumps(manifest['geometry'],sort_keys=True,separators=(',',':'),allow_nan=False).encode()
            self.assertEqual(hashlib.sha256(encoded).hexdigest(),manifest['geometryHash'])

    def test_ac11_validation_and_existing_coverage_error(self):
        for key,bad in [('centerAzimuthDegrees',360),('centerAltitudeDegrees',-1),('horizontalFieldOfViewDegrees',181),('page','Square')]:
            value = request('SkyView')
            value['skyChart'][key] = bad
            with self.assertRaises(ScientificError):
                validate(value)
        for scene in ('SkyView','FullSky','PolarSky'):
            value = request(scene)
            value['skyChart']['timeUtc'] = '2030-01-01T00:00:00Z'
            with self.assertRaisesRegex(ScientificError,'outside the bundled IERS'):
                chart_scene(value,CATALOG,DEFINITIONS)
        value = request('PolarSky',reference=True)
        value['skyChart']['overlays'] = ['horizon']
        with self.assertRaises(ScientificError):
            validate(value)


if __name__ == '__main__':
    unittest.main()
