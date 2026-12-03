import math
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import ConnectionPatch
from matplotlib.transforms import Bbox
from astropy.wcs import WCS

from .astronomy import observer_positions
from .contracts import ScientificError, selected_codes
from .registry import get_registry
from .localization import labels, catalogue, entity_name, star_label, angle, decimal, coordinate_note, time_note, attribution

AUTOMATIC_LABEL_MAGNITUDE = 1.5
REQUIRED_LABEL_HIPS = {27989, 24436, 25336, 27366, 26727, 26311, 25930,
                       11767, 72607, 75097, 91262, 102098, 97649}

def glyph_size(magnitude):
    return max(2, 38 * 10 ** (-0.28 * magnitude))

def project(stars, center=(83.8, -1.2)):
    wcs = WCS(naxis=2)
    wcs.wcs.crpix = [1, 1]
    wcs.wcs.cdelt = [-1, 1]
    wcs.wcs.crval = center
    wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    xy = wcs.wcs_world2pix([[s["raDeg"], s["decDeg"]] for s in stars], 0)
    if not np.isfinite(xy).all() or np.max(np.abs(xy)) > 1000:
        raise ScientificError("Selected constellations cannot share a bounded TAN chart; choose a smaller region")
    return xy

def chart_scene(request, catalog, definitions):
    chart = request["skyChart"]
    if chart["sceneType"] in SKY_SCENES:
        return sky_scene(request, catalog, definitions)
    registry = get_registry()
    asterism = registry.resolve("asterism", chart["asterismCode"]) if chart.get("asterismCode") else None
    codes = asterism["constellationCodes"] if chart["sceneType"] == "Asterism" else selected_codes(chart)
    horizon = chart["sceneType"] == "HorizonView"
    all_sky = horizon and chart.get("constellationCode") is None and chart.get("constellationCodes") is None
    stars = [s for s in catalog["stars"] if s["magnitude"] <= chart["magnitudeLimit"] and
             (all_sky or s["constellation"] in codes or (asterism and s["hip"] in asterism["starHipIds"]))]
    if not stars:
        raise ScientificError("No catalog stars satisfy the request")
    ids = {s["hip"] for s in catalog["stars"]}
    edges = [edge for c in registry.definitions("constellation")
             if (c["code"] in registry.codes("HorizonView") if all_sky else c["code"] in codes) for edge in c["edges"]]
    asterism_edges = asterism["edges"] if asterism else []
    if any(a not in ids or b not in ids for a, b in edges + asterism_edges):
        raise ScientificError("Line definition references an unavailable catalog identity")
    science = dict(epoch=catalog["epoch"], warnings=[])
    if horizon:
        altitudes, azimuths, provenance = observer_positions(stars, chart)
        center = chart.get("azimuthCenterDegrees", 180)
        fov = chart.get("fieldOfViewDegrees", 100)
        offsets = (azimuths - center + 180) % 360 - 180
        mask = (altitudes >= 0) & (np.abs(offsets) <= fov/2)
        xy = np.column_stack((offsets, altitudes))
        science.update(provenance)
        science.update(belowHorizonCount=int(np.sum(altitudes < 0)), outsideFieldCount=int(np.sum((altitudes >= 0) & ~mask)))
        if provenance["earthOrientationPredicted"]:
            science["warnings"].append("Bundled IERS Earth-orientation values include predictions.")
        if not np.any(mask):
            science["warnings"].append("No selected stars are above the horizon inside this field of view.")
        points = [dict(hip=s["hip"], name=s["name"], magnitude=s["magnitude"], x=round(float(p[0]),10), y=round(float(p[1]),10),
                       altitudeDeg=round(float(alt),10), azimuthDeg=round(float(az),10))
                  for s,p,alt,az,visible in zip(stars,xy,altitudes,azimuths,mask) if visible]
        projection = dict(name="AltitudeAzimuth", azimuthCenterDegrees=center, fieldOfViewDegrees=fov,
                          convention="Rectilinear azimuth offset vs altitude, not an equal-angle sky projection")
        bounds = [-fov/2, fov/2, 0, 90]
        title = "Horizon / Horizonti"
    else:
        ra, dec = np.radians([s["raDeg"] for s in stars]), np.radians([s["decDeg"] for s in stars])
        mean = np.mean(np.array([np.cos(dec)*np.cos(ra),np.cos(dec)*np.sin(ra),np.sin(dec)]), axis=1)
        if np.linalg.norm(mean) < 0.1:
            raise ScientificError("The selected sky region is too wide for TAN projection")
        center = (math.degrees(math.atan2(mean[1],mean[0])) % 360, math.degrees(math.atan2(mean[2],math.hypot(mean[0],mean[1]))))
        xy = project(stars, center)
        points = [dict(hip=s["hip"],name=s["name"],magnitude=s["magnitude"], x=round(float(p[0]),10),y=round(float(p[1]),10)) for s,p in zip(stars,xy)]
        low, high = np.min(xy,axis=0),np.max(xy,axis=0)
        padding = max(float(np.max(high-low))*0.12,1)
        bounds = [float(low[0]-padding),float(high[0]+padding),float(low[1]-padding),float(high[1]+padding)]
        projection = dict(name="FITS TAN", centerRaDeg=center[0],centerDecDeg=center[1],east="left",north="up")
        title = asterism["name"] if chart["sceneType"] == "Asterism" else " + ".join(codes)
        science["warnings"].append("Static J2000 catalog positions; not an observer-specific current sky.")
    visible_ids = {p["hip"] for p in points}
    geometry = dict(sceneType=chart["sceneType"], projection=projection, bounds=bounds,
        points=sorted(points,key=lambda p:p["hip"]), edges=sorted([e for e in edges if set(e)<=visible_ids]),
        asterismEdges=sorted([e for e in asterism_edges if set(e)<=visible_ids]))
    science.update(title=title, selectedConstellations=codes if not all_sky else "All bright catalog stars", plottedStarCount=len(points),
                   lineConvention=definitions["source"])
    return geometry, science

def draw_chart(geometry, science, request, palette):
    if geometry["sceneType"] in SKY_SCENES:
        return draw_sky_chart(geometry, science, request, palette)
    language = request["language"]
    terms = catalogue()
    text = labels(request, terms)
    chart = request["skyChart"]
    fig, ax = plt.subplots(figsize=(170 / 25.4, 247 / 25.4), facecolor=palette["background"])
    fig.label_sources = []
    ax.set_facecolor(palette["background"])
    ax.set_position([0.10, 0.31, 0.80, 0.55])
    points = {p["hip"]: p for p in geometry["points"]}
    for kind, style in [("edges", "-"), ("asterismEdges", "--")]:
        for a, b in geometry[kind]:
            ax.plot([points[a]["x"], points[b]["x"]], [points[a]["y"], points[b]["y"]], style,
                    color=palette["line"], linewidth=1.5 if kind == "asterismEdges" else 0.8, zorder=1)
    x0, x1, y0, y1 = geometry["bounds"]
    ax.set(xlim=(x0, x1), ylim=(y0, y1), aspect="equal")
    if points:
        values = list(points.values())
        registry = get_registry()
        required_label_hips = set(REQUIRED_LABEL_HIPS)
        for kind, code in registry.used(request):
            required_label_hips.update(registry.entry(kind, code).get("principalStars", []) if kind == "constellation"
                                       else registry.resolve(kind, code)["starHipIds"])
        ax.scatter([p["x"] for p in values], [p["y"] for p in values],
                   s=[glyph_size(p["magnitude"]) for p in values], c=palette["foreground"], linewidths=0, zorder=2)
        catalogued_stars = {entry["hip"] for entry in terms["stars"]}
        labelled = [p for p in values if p["hip"] in required_label_hips or
                    (p["hip"] in catalogued_stars and p["magnitude"] <= AUTOMATIC_LABEL_MAGNITUDE)]
        # Larger glyphs get first placement; test candidate extents in display coordinates.
        labelled.sort(key=lambda p: (p["magnitude"], p["hip"]))
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        # Scatter sizes are marker areas in points squared. Reserve every glyph's
        # display extent so a name cannot cover a different star (or its own glyph).
        occupied = np.empty((len(values) + len(labelled), 4))
        occupied_count = 0
        bright_stars = []
        for star in values:
            px, py = ax.transData.transform((star["x"], star["y"]))
            radius = math.sqrt(glyph_size(star["magnitude"])) * fig.dpi / 144 + 2
            occupied[occupied_count] = Bbox.from_bounds(px - radius, py - radius, 2 * radius, 2 * radius).extents
            occupied_count += 1
            if star["magnitude"] <= 4:
                bright_stars.append((star["hip"], px, py))
        offsets = [(7, 7), (7, -13), (-7, 7), (-7, -13), (15, 0), (-15, 0), (0, 17), (0, -18)]
        offsets += [(distance * sx, distance * sy) for distance in (10, 15, 20, 25, 35, 50, 70)
                    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1))]
        belt_offsets = {25930: (18, 18), 26311: (-18, -7), 26727: (-18, -18)}
        for p in labelled:
            name, source = star_label(p["hip"], p["name"], terms)
            if source is not None:
                fig.label_sources.append(source)
            candidates = [belt_offsets[p["hip"]]] + offsets if p["hip"] in belt_offsets else offsets
            star_x, star_y = ax.transData.transform((p["x"], p["y"]))
            base_boxes = {}
            for ha, va in dict.fromkeys(("left" if dx >= 0 else "right", "bottom" if dy >= 0 else "top")
                                       for dx, dy in candidates):
                annotation = ax.annotate(name, (p["x"], p["y"]), xytext=(0, 0), textcoords="offset points",
                                         ha=ha, va=va, color=palette["foreground"], fontsize=8, zorder=3)
                base_boxes[ha, va] = annotation.get_window_extent(renderer)
                annotation.remove()
            other_x0, other_y0, other_x1, other_y1 = occupied[:occupied_count].T
            pixels_per_point = fig.dpi / 72
            best = None
            for dx, dy in candidates:
                ha, va = ("left" if dx >= 0 else "right"), ("bottom" if dy >= 0 else "top")
                box = base_boxes[ha, va].translated(dx * pixels_per_point, dy * pixels_per_point)
                if (box.x0 < ax.bbox.x0 or box.x1 > ax.bbox.x1 or
                        box.y0 < ax.bbox.y0 or box.y1 > ax.bbox.y1):
                    continue
                nearest_x = min(max(star_x, box.x0), box.x1)
                nearest_y = min(max(star_y, box.y0), box.y1)
                distance = math.hypot(star_x - nearest_x, star_y - nearest_y) * 72 / fig.dpi
                areas = (np.maximum(0, np.minimum(box.x1, other_x1) - np.maximum(box.x0, other_x0)) *
                         np.maximum(0, np.minimum(box.y1, other_y1) - np.maximum(box.y0, other_y0)))
                # Accumulate in reservation order, as Python's sum did, to retain rounding and ties.
                overlap = np.add.accumulate(areas)[-1]
                # Nearby clear labels win first. A nearby crowded position with a
                # leader is preferable to a detached label in an empty region.
                rank = (0 if overlap == 0 and distance <= 20 else
                        1 if overlap == 0 and distance <= 35 else
                        2 if distance <= 35 else 3 if overlap == 0 else 4)
                score = (rank, overlap, distance)
                if best is None or score < best[0]:
                    best = (score, dx, dy, box)
            if best is None:
                # Clamp a nearby trial into the plot when every preset offset
                # crosses an edge. This keeps the bounded fallback renderable.
                dx, dy = 7, 7
                trial = ax.annotate(name, (p["x"], p["y"]), xytext=(dx, dy), textcoords="offset points",
                                    ha="left", va="bottom", color=palette["foreground"], fontsize=8, zorder=3)
                box = trial.get_window_extent(renderer)
                shift_x = max(ax.bbox.x0 - box.x0, min(0, ax.bbox.x1 - box.x1))
                shift_y = max(ax.bbox.y0 - box.y0, min(0, ax.bbox.y1 - box.y1))
                trial.remove()
                dx += shift_x * 72 / fig.dpi
                dy += shift_y * 72 / fig.dpi
                trial = ax.annotate(name, (p["x"], p["y"]), xytext=(dx, dy), textcoords="offset points",
                                    ha="left", va="bottom", color=palette["foreground"], fontsize=8, zorder=3)
                box = trial.get_window_extent(renderer)
                trial.remove()
                ha, va = "left", "bottom"
            else:
                _, dx, dy, box = best
                ha, va = ("left" if dx >= 0 else "right"), ("bottom" if dy >= 0 else "top")
            nearest_x = min(max(star_x, box.x0), box.x1)
            nearest_y = min(max(star_y, box.y0), box.y1)
            distance_pixels = math.hypot(star_x - nearest_x, star_y - nearest_y)
            ambiguous = any(math.hypot(other_x - min(max(other_x, box.x0), box.x1),
                                       other_y - min(max(other_y, box.y0), box.y1)) <= distance_pixels
                            for hip, other_x, other_y in bright_stars if hip != p["hip"])
            distant = distance_pixels * 72 / fig.dpi > 20
            leader = (dict(arrowstyle="-", color=palette["foreground"], linewidth=0.8,
                           shrinkA=0, shrinkB=0) if distant else None)
            annotation = ax.annotate(name, (p["x"], p["y"]), xytext=(dx, dy), textcoords="offset points",
                                     ha=ha, va=va, color=palette["foreground"], fontsize=8,
                                     arrowprops=leader, zorder=3)
            if ambiguous and not distant:
                endpoint = ax.transData.inverted().transform((nearest_x, nearest_y))
                connector = ConnectionPatch((p["x"], p["y"]), endpoint, "data", "data",
                                            axesA=ax, axesB=ax, arrowstyle="-",
                                            color=palette["foreground"], linewidth=0.8,
                                            shrinkA=0, shrinkB=0, zorder=2.9)
                ax.add_artist(connector)
                annotation.leader_patch = connector
            occupied[occupied_count] = box.expanded(1.08, 1.2).extents
            occupied_count += 1
    if geometry["sceneType"] == "HorizonView":
        center = geometry["projection"]["azimuthCenterDegrees"]
        ticks = np.linspace(x0, x1, 5)
        tick_labels = []
        for tick in ticks:
            azimuth = (tick + center) % 360
            cardinal = next((letter for letter, bearing in zip(text["cardinals"], (0, 90, 180, 270))
                             if abs((azimuth - bearing + 180) % 360 - 180) < 1e-8), None)
            tick_labels.append((cardinal + " " if cardinal else "") + angle(azimuth, language))
        ax.set_xticks(ticks, tick_labels)
        ax.set_xlabel(text["azimuth"], color=palette["foreground"], fontsize=9)
        ax.set_ylabel(text["altitude"] + " (°)", color=palette["foreground"], fontsize=9)
        ax.tick_params(colors=palette["foreground"], labelsize=8)
        for spine in ax.spines.values():
            spine.set_color(palette["line"])
        ax.grid(alpha=0.2, color=palette["line"])
        note = time_note(science, chart, language) + "\n" + coordinate_note(chart["observer"], language, text)
        note += "\n" + text["geometric"]
        fig.text(0.5, 0.235, note, ha="center", va="top", fontsize=8, color=palette["foreground"], linespacing=1.5)
        cardinal_line = "   |   ".join(f"{letter} {az}°" for letter, az in zip(text["cardinals"], (0, 90, 180, 270)))
        fig.text(0.5, 0.275, cardinal_line, ha="center", fontsize=8, color=palette["foreground"])
        title = text["horizon"]
        projection = f"{text['azimuth']} / {text['altitude']}"
    else:
        ax.axis("off")
        if geometry["sceneType"] == "Asterism":
            term_id = get_registry().entry("asterism", chart["asterismCode"])["termId"]
            entry = next(e for e in terms["asterisms"] if e["id"] == term_id)
            title = entity_name(entry, language)
        else:
            names = {e["appCode"]: e for e in terms["constellations"]}
            title = ", ".join(entity_name(names[code], language) for code in science["selectedConstellations"])
        fig.text(0.5, 0.265, text["static"], ha="center", fontsize=8, color=palette["foreground"])
        # The tangent-plane axes use projected degrees at the projection centre.
        width = x1 - x0
        bar_degrees = next(value for value in (10, 5, 2, 1, 0.5, 0.2) if value < width * 0.35)
        bar_length = bar_degrees
        bar_x, bar_y = x0 + width * 0.08, y0 + (y1 - y0) * 0.08
        ax.plot([bar_x, bar_x + bar_length], [bar_y, bar_y], color=palette["foreground"], linewidth=1.0)
        ax.plot([bar_x, bar_x], [bar_y - 0.1, bar_y + 0.1], color=palette["foreground"], linewidth=1.0)
        ax.plot([bar_x + bar_length, bar_x + bar_length], [bar_y - 0.1, bar_y + 0.1], color=palette["foreground"], linewidth=1.0)
        fig.text(0.10, 0.285, f"{text['angularScale']} {angle(bar_degrees, language)}",
                 color=palette["foreground"], fontsize=8)
        fig.text(0.84, 0.88, f"{text['northCompass']} ↑\n{text['eastCompass']} ←", ha="center",
                 fontsize=9, color=palette["foreground"])
        legend_values = tuple(value for value in (0, 2, 4, 6) if value <= chart["magnitudeLimit"])
        fig.text(0.10, 0.230, text["apparentMagnitude"], fontsize=8, color=palette["foreground"])
        for index, value in enumerate(legend_values):
            x = 0.14 + 0.15 * index
            ax.scatter([x], [0.205], s=[glyph_size(value)], color=palette["foreground"],
                       transform=fig.transFigure, clip_on=False)
            fig.text(x + 0.018, 0.205, str(value), va="center", fontsize=8, color=palette["foreground"])
        fig.text(0.10, 0.175, f"{text['limitingMagnitude']}: {decimal(chart['magnitudeLimit'], language)}",
                 fontsize=8, color=palette["foreground"])
        projection = text["static"].split("|")[-1].strip()
    fig.suptitle(title, color=palette["foreground"], fontsize=14, y=0.93)
    lines = attribution(science, text, projection,
                        j2000_positions=geometry["sceneType"] != "HorizonView")
    for index, line in enumerate(lines):
        fig.text(0.5, 0.125 - index * 0.018, line, ha="center", fontsize=7, color=palette["foreground"])
    # Retain the HYG attribution and licence verbatim.
    fig.text(0.5, 0.025, "HYG v4.1: David Nash / Astronexus (CC BY-SA 4.0)",
             ha="center", fontsize=8, color=palette["foreground"])
    return fig

# CLI-only observer charts. Existing scene construction and drawing above are
# deliberately kept separate so their scientific and artifact bytes stay stable.
SKY_SCENES = {"SkyView", "FullSky", "PolarSky"}


def sky_vectors(longitude, latitude):
    """Unit vectors: north/equator at longitude zero, east at +90 degrees."""
    lon, lat = np.radians(longitude), np.radians(latitude)
    return np.stack((np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)), axis=-1)


def sky_angles(vectors):
    vectors = np.asarray(vectors)
    return (np.degrees(np.arctan2(vectors[..., 1], vectors[..., 0])) % 360,
            np.degrees(np.arctan2(vectors[..., 2], np.hypot(vectors[..., 0], vectors[..., 1]))))


def sky_equatorial(horizontal, latitude):
    """Airless spherical hour angle and declination of date, from observed AltAz.

    Hour angle increases westward. These coordinates intentionally reproduce the
    observed horizon, including the existing pipeline's observer corrections.
    """
    north, east, up = np.asarray(horizontal).T
    phi = math.radians(latitude)
    return np.column_stack((math.cos(phi) * up - math.sin(phi) * north,
                            -east, math.cos(phi) * north + math.sin(phi) * up))


def sky_horizontal(equatorial, latitude):
    meridian, west, pole = np.asarray(equatorial).T
    phi = math.radians(latitude)
    return np.column_stack((math.cos(phi) * pole - math.sin(phi) * meridian,
                            -west, math.cos(phi) * meridian + math.sin(phi) * pole))


def sky_basis(azimuth, altitude):
    az, alt = math.radians(azimuth), math.radians(altitude)
    return np.array([sky_vectors(azimuth, altitude),
                     [-math.sin(az), math.cos(az), 0],
                     [-math.sin(alt) * math.cos(az), -math.sin(alt) * math.sin(az), math.cos(alt)]])


def sky_project(vectors, projection):
    vectors = np.atleast_2d(vectors)
    if projection["name"] == "Stereographic":
        center, right, up = sky_basis(projection["centerAzimuthDegrees"], projection["centerAltitudeDegrees"])
        denominator = 1 + vectors @ center
        return np.column_stack((2 * (vectors @ right), 2 * (vectors @ up))) / np.maximum(denominator[:, None], 1e-15)
    sign = 1 if projection["pole"] == "North" else -1
    longitude, latitude = sky_angles(vectors)
    theta = np.radians(90 - sign * latitude)
    longitude = np.radians(longitude)
    # Inside the celestial sphere: RA runs clockwise at North, anticlockwise
    # at South. Observer coordinates use westward hour angle, opposite to RA.
    orientation = 1 if projection["mode"] == "Reference" else -1
    return np.column_stack((orientation * sign * theta * np.sin(longitude), theta * np.cos(longitude)))


def sky_inverse(xy, projection):
    xy = np.atleast_2d(xy)
    x, y = xy.T
    r = np.hypot(x, y)
    if projection["name"] == "Stereographic":
        center, right, up = sky_basis(projection["centerAzimuthDegrees"], projection["centerAltitudeDegrees"])
        # Stable at the centre; inverse of r = 2 tan(theta / 2).
        denominator = 1 + r*r/4
        return ((1-r*r/4)[:, None] * center + x[:, None] * right + y[:, None] * up) / denominator[:, None]
    sign = 1 if projection["pole"] == "North" else -1
    orientation = 1 if projection["mode"] == "Reference" else -1
    longitude = np.arctan2(orientation * sign * x, y)
    return sky_vectors(np.degrees(longitude), 90*sign - sign*np.degrees(r))


def sky_arc(a, b, step=0.5):
    """Minor great-circle arc, including both ends, sampled at most step degrees."""
    theta = math.atan2(float(np.linalg.norm(np.cross(a, b))), float(np.dot(a, b)))
    count = max(1, math.ceil(math.degrees(theta) / step))
    t = np.linspace(0, 1, count + 1)
    if theta < 1e-12:
        return np.array([a, b])
    if abs(math.sin(theta)) < 1e-12:
        raise ScientificError("Antipodal line endpoints do not define a unique great-circle arc")
    return (np.sin((1-t)*theta)[:, None]*a + np.sin(t*theta)[:, None]*b) / math.sin(theta)


def sky_frame(chart):
    scene = chart["sceneType"]
    mode = "ObserverAware" if chart.get("observer") is not None else "Reference"
    if scene == "PolarSky":
        radius = math.radians(chart.get("maxPolarDistanceDegrees", 90))
        projection = dict(name="AzimuthalEquidistant", pole=chart["pole"], k=1, mode=mode,
                          centerDeclinationDegrees=90 if chart["pole"] == "North" else -90,
                          maxPolarDistanceDegrees=chart.get("maxPolarDistanceDegrees", 90),
                          horizontalFieldOfViewDegrees=None, verticalFieldOfViewDegrees=None,
                          fieldOfViewConvention="Circular polar-distance cap; stereographic hFOV/vFOV do not apply",
                          orientation=("Inside view; RA clockwise at North, counterclockwise at South; " +
                                       ("RA 0h up" if mode == "Reference" else "Local meridian vertical; H=0 up")))
        samples = [(-radius,-radius),(0,-radius),(radius,-radius),(radius,0),
                   (radius,radius),(0,radius),(-radius,radius),(-radius,0)]
        vectors = sky_inverse(samples,projection)
        longitude,declination = sky_angles(vectors)
        if mode == "ObserverAware":
            azimuth,altitude = sky_angles(sky_horizontal(vectors,chart["observer"]["latitude"]))
        projection["frameSamples"] = [dict(x=x,y=y,declinationDegrees=float(dec),
            **{"hourAngleDegrees" if mode == "ObserverAware" else "rightAscensionDegrees":float(lon)},
            azimuthDegrees=float(azimuth[i]) if mode == "ObserverAware" else None,
            altitudeDegrees=float(altitude[i]) if mode == "ObserverAware" else None,
            insidePolarCap=math.hypot(x,y)<=radius+1e-12)
            for i,((x,y),lon,dec) in enumerate(zip(samples,longitude,declination))]
        return projection, [-radius, radius, -radius, radius], (170, 247), (136, 136)
    az = chart.get("centerAzimuthDegrees", 180) if scene == "SkyView" else 180
    alt = chart.get("centerAltitudeDegrees", 30) if scene == "SkyView" else 90
    page = (247, 170) if scene == "SkyView" and chart.get("page", "Portrait") == "Landscape" else (170, 247)
    plot = (page[0] * 0.80, page[1] * 0.55) if scene == "SkyView" else (136, 136)
    hfov = chart.get("horizontalFieldOfViewDegrees", 120) if scene == "SkyView" else 180
    radius = 2 * math.tan(math.radians(hfov)/4)
    halfheight = radius * plot[1]/plot[0]
    vfov = math.degrees(4 * math.atan(math.tan(math.radians(hfov)/4) * plot[1]/plot[0]))
    projection = dict(name="Stereographic", centerAzimuthDegrees=az, centerAltitudeDegrees=alt,
                      k=1, horizontalFieldOfViewDegrees=hfov, verticalFieldOfViewDegrees=vfov,
                      mode="ObserverAware", page="Landscape" if page[0] > page[1] else "Portrait")
    bounds = [-radius, radius, -halfheight, halfheight]
    samples = [(x,y) for x,y in ((-radius,-halfheight), (0,-halfheight), (radius,-halfheight),
                                (radius,0), (radius,halfheight), (0,halfheight), (-radius,halfheight), (-radius,0))]
    azimuths, altitudes = sky_angles(sky_inverse(samples, projection))
    projection["frameSamples"] = [dict(x=x, y=y, azimuthDegrees=float(az), altitudeDegrees=float(alt))
                                  for (x,y), az,alt in zip(samples,azimuths,altitudes)]
    return projection, bounds, page, plot


def sky_domain(vectors, geometry, *, visibility=True):
    vectors = np.atleast_2d(vectors)
    xy = sky_project(vectors, geometry["projection"])
    x0,x1,y0,y1 = geometry["bounds"]
    inside = (xy[:,0] >= x0-1e-12) & (xy[:,0] <= x1+1e-12) & (xy[:,1] >= y0-1e-12) & (xy[:,1] <= y1+1e-12)
    if geometry["projection"]["name"] == "Stereographic":
        p = geometry["projection"]
        center = sky_basis(p["centerAzimuthDegrees"],p["centerAltitudeDegrees"])[0]
        # At the antipode the projection is undefined, even when floating-point
        # cancellation makes both numerators zero. It can never enter the frame.
        inside &= (vectors @ center) > -1+1e-14
    scene = geometry["sceneType"]
    if scene == "FullSky":
        inside &= np.linalg.norm(xy, axis=1) <= 2+1e-12
    elif scene == "PolarSky":
        inside &= np.linalg.norm(xy, axis=1) <= x1+1e-12
    if visibility and scene != "PolarSky":
        inside &= vectors[:,2] >= -1e-14
    return inside


def sky_altitudes(vectors, geometry):
    horizontal = (sky_horizontal(vectors, geometry["latitudeDegrees"])
                  if geometry["sceneType"] == "PolarSky" and geometry["mode"] == "ObserverAware" else vectors)
    return sky_angles(horizontal)[1]


def sky_clip(vectors, geometry, kind, identity=None):
    """Split each sampled spherical arc at domain and horizon boundaries.

    Every transition is bisected on the sphere. Runs are never joined across a
    rejected sample. Both classifications share the exact horizon intersection.
    """
    vectors = np.asarray(vectors)
    polar_observer = geometry["sceneType"] == "PolarSky" and geometry["mode"] == "ObserverAware"
    hide = geometry.get("belowHorizon") == "Hide"
    def categories(v):
        v = np.atleast_2d(v)
        result = np.full(len(v), "visible", dtype=object)
        result[~sky_domain(v,geometry)] = None
        if polar_observer:
            below = sky_altitudes(v,geometry) < -1e-10
            result[below & (result != None)] = None if hide else "belowHorizon"
        return result
    runs, current = [], None
    def emit(a, b, style):
        nonlocal current
        if style is None:
            current = None
            return
        if current is None or current["visibility"] != style or np.linalg.norm(np.array(current["vectors"][-1])-a) > 1e-10:
            current = dict(kind=kind, identity=identity, visibility=style, vectors=[a.tolist()])
            runs.append(current)
        current["vectors"].append(b.tolist())
    midpoints = vectors[:-1]+vectors[1:]
    midpoints /= np.linalg.norm(midpoints,axis=1)[:,None]
    endpoints,midstyles = categories(vectors),categories(midpoints)
    stats = geometry.setdefault("clipping",dict(sampledSegments=0,outsideDomain=0,belowHorizon=0,boundarySplits=0))
    stats["sampledSegments"] += len(midpoints)
    stats["outsideDomain"] += int(np.sum(~sky_domain(midpoints,geometry,visibility=False)))
    if geometry["mode"] == "ObserverAware":
        stats["belowHorizon"] += int(np.sum(sky_altitudes(midpoints,geometry) < 0))
    # Bisect all transitions together. The boundary rule and 36 spherical
    # iterations are unchanged; batching avoids repeated scalar projections
    # along horizon/grid curves in the new scenes.
    half_lo = np.stack((vectors[:-1],midpoints),axis=1).reshape(-1,3)
    half_hi = np.stack((midpoints,vectors[1:]),axis=1).reshape(-1,3)
    styles_lo = np.column_stack((endpoints[:-1],midstyles)).ravel()
    styles_hi = np.column_stack((midstyles,endpoints[1:])).ravel()
    crossings = np.flatnonzero(styles_lo!=styles_hi)
    boundaries = {}
    if len(crossings):
        left,right = half_lo[crossings].copy(),half_hi[crossings].copy()
        for _ in range(36):
            boundary = left+right
            boundary /= np.linalg.norm(boundary,axis=1)[:,None]
            same = categories(boundary)==styles_lo[crossings]
            left[same],right[~same] = boundary[same],boundary[~same]
        boundary = left+right
        boundary /= np.linalg.norm(boundary,axis=1)[:,None]
        boundaries = dict(zip(crossings,boundary))
        stats["boundarySplits"] += len(crossings)
    for index,(a,b,mid,ca,cb,cm) in enumerate(zip(vectors[:-1],vectors[1:],midpoints,endpoints[:-1],endpoints[1:],midstyles)):
        if ca == cb == cm:
            emit(a,b,cm)
            continue
        # Splitting first at the midpoint also detects a small in-domain island.
        for half,(lo,hi,cl,ch) in enumerate(((a,mid,ca,cm),(mid,b,cm,cb))):
            if cl == ch:
                emit(lo,hi,cl)
                continue
            boundary = boundaries[2*index+half]
            emit(lo,boundary,cl)
            emit(boundary,hi,ch)
    for run in runs:
        run["xy"] = sky_project(run["vectors"], geometry["projection"]).tolist()
    return runs


def sky_label_centres(stars, vectors, mask, geometry, request, line_codes):
    terms = catalogue()
    names = {e["appCode"]: e for e in terms["constellations"]}
    labels_out = []
    selected = request["skyChart"].get("constellationLabels", "all")
    if selected == "none":
        return []
    for code in sorted({s["constellation"] for s in stars}):
        if selected == "withLines" and code not in line_codes:
            continue
        entry = names[code]
        use_sq = request["language"] == "sq" and entry.get("status") == "approved" and entry.get("displayName") is not None
        label = dict(code=code, text=entity_name(entry, request["language"]), language="sq" if use_sq else "international",
                     nameStatus=entry["status"], status="omitted")
        members = [v for s,v,visible in zip(stars,vectors,mask) if visible and s["constellation"] == code]
        if len(members) < 2:
            label["reason"] = "fewerThanTwoVisibleMembers"
        else:
            center = np.sum(members, axis=0)
            if np.linalg.norm(center) < 1e-12:
                label["reason"] = "undefinedSphericalCentre"
            else:
                center /= np.linalg.norm(center)
                label["centerVector"] = center.tolist()
                label["center"] = sky_project([center], geometry["projection"])[0].tolist()
                if not sky_domain([center], geometry)[0] or (geometry["mode"] == "ObserverAware" and sky_altitudes([center],geometry)[0] < 0):
                    label["reason"] = "centreOutsideDomain"
                else:
                    label["status"] = "candidate"
        labels_out.append(label)
    return labels_out


def sky_scene(request, catalog, definitions):
    chart = request["skyChart"]
    scene = chart["sceneType"]
    projection,bounds,page,plot = sky_frame(chart)
    mode = projection["mode"]
    stars = [s for s in catalog["stars"] if s["magnitude"] <= chart["magnitudeLimit"]]
    science = dict(epoch=catalog["epoch"], warnings=[], solarSystemNotice="Sun, Moon and planets not shown")
    if mode == "ObserverAware":
        alt,az,provenance = observer_positions(stars, chart)
        horizontal = sky_vectors(az,alt)
        vectors = sky_equatorial(horizontal, chart["observer"]["latitude"]) if scene == "PolarSky" else horizontal
        science.update(provenance)
        if provenance["earthOrientationPredicted"]:
            science["warnings"].append("Bundled IERS Earth-orientation values include predictions.")
    else:
        vectors = sky_vectors([s["raDeg"] for s in stars], [s["decDeg"] for s in stars])
        alt,az = np.zeros(len(stars)),np.zeros(len(stars))
    overlays = chart.get("overlays", ["horizon", "cardinals", "zenith"] + (["equatorialGrid"] if scene == "PolarSky" else []))
    if mode == "Reference":
        overlays = chart.get("overlays", ["equatorialGrid"])
    geometry = dict(sceneType=scene, projection=projection, bounds=bounds, pageMillimeters=list(page),
                    plotMillimeters=list(plot), mode=mode, domain="altitude >= 0 and frame" if scene == "SkyView" else
                    "altitude >= 0; horizon circle r=2" if scene == "FullSky" else "polar distance <= maximum",
                    overlays=overlays, points=[], polylines=[], markers=[],
                    belowHorizon=chart.get("belowHorizon", "Distinguish"), latitudeDegrees=chart.get("observer", {}).get("latitude", 0))
    inside = sky_domain(vectors,geometry,visibility=False)
    visible = (alt >= 0) if mode == "ObserverAware" else np.ones(len(stars), dtype=bool)
    plotted = inside & (visible | ((scene == "PolarSky") & (geometry["belowHorizon"] == "Distinguish")))
    xy = sky_project(vectors,projection)
    for s,v,p,a,z,included,above in zip(stars,vectors,xy,alt,az,plotted,visible):
        if not included:
            continue
        point = dict(hip=s["hip"], name=s["name"], magnitude=s["magnitude"], constellation=s["constellation"],
                     x=float(p[0]), y=float(p[1]), vector=v.tolist(), visibility="visible" if above else "belowHorizon")
        if mode == "ObserverAware":
            point.update(altitudeDeg=float(a),azimuthDeg=float(z))
        if scene == "PolarSky":
            lon,dec = sky_angles(v)
            point.update(declinationDegrees=float(dec), **{"hourAngleDegrees" if mode == "ObserverAware" else "rightAscensionDegrees": float(lon)})
        geometry["points"].append(point)
    geometry["points"].sort(key=lambda p:p["hip"])
    by_hip = {s["hip"]:v for s,v in zip(stars,vectors)}
    registry = get_registry()
    lines = registry.definitions("constellation")
    for definition in lines:
        for a,b in definition["edges"]:
            if a in by_hip and b in by_hip:
                geometry["polylines"].extend(sky_clip(sky_arc(by_hip[a],by_hip[b]),geometry,"constellation",[a,b]))
    geometry["labels"] = sky_label_centres(stars,vectors,inside & visible,geometry,request,{c["code"] for c in lines})
    sky_overlays(geometry,chart,request)
    science.update(plottedStarCount=len(geometry["points"]), selectedConstellations="All bright catalog stars",
                   lineConvention=definitions["source"], coordinateFrame="ICRS J2000" if mode == "Reference" else "Observed airless positions of date",
                   visibilityCounts=dict(catalogue=len(catalog["stars"]), aboveMagnitudeLimit=len(catalog["stars"])-len(stars),
                       withinMagnitudeLimit=len(stars), outsideDomain=int(np.sum(~inside)),
                       visibleTotal=int(np.sum(visible)), belowHorizonTotal=int(np.sum(~visible)),
                       outsideDomainVisible=int(np.sum(~inside & visible)),
                       visibleInDomain=int(np.sum(inside & visible)), belowHorizonInDomain=int(np.sum(inside & ~visible)),
                       belowHorizonExcluded=int(np.sum(inside & ~visible & ~plotted)), plotted=len(geometry["points"])),
                   clippingCounts=dict(**geometry.get("clipping",{}),drawnRuns=len(geometry["polylines"]), visibleRuns=sum(p["visibility"] == "visible" for p in geometry["polylines"]),
                                       belowHorizonRuns=sum(p["visibility"] == "belowHorizon" for p in geometry["polylines"])),
                   solarSystemNotice="Sun, Moon and planets not shown")
    # Finalize extent-dependent placement before the CLI hashes geometry. The
    # export draw reuses these recorded decisions without mutating geometry.
    mono = request["preset"] == "PrintMonochrome"
    palette = dict(background="white" if mono else "#071426",foreground="black" if mono else "white",line="#555555" if mono else "#79aabb")
    with plt.rc_context({"font.family":"DejaVu Sans"}):
        fig = draw_sky_chart(geometry,science,request,palette,layout_only=True)
        plt.close(fig)
    return geometry,science


def sky_overlays(geometry, chart, request):
    from .astronomy import sky_overlay_positions
    scene,mode = geometry["sceneType"],geometry["mode"]
    observer = mode == "ObserverAware"
    latitude = geometry["latitudeDegrees"]
    def from_horizontal(v):
        return sky_equatorial(v,latitude) if scene == "PolarSky" else v
    def curve(v,kind,identity=None):
        geometry["polylines"].extend(sky_clip(v,geometry,kind,identity))
    def marker(v,kind,text):
        if sky_domain([v],geometry)[0]:
            xy = sky_project([v],geometry["projection"])[0]
            geometry["markers"].append(dict(kind=kind,text=text,vector=v.tolist(),x=float(xy[0]),y=float(xy[1])))
    t = np.linspace(0,360,1441)
    words = labels(request)
    if observer:
        if "horizon" in geometry["overlays"]:
            curve(from_horizontal(sky_vectors(t,np.zeros_like(t))),"horizon")
        if "cardinals" in geometry["overlays"]:
            for az,text in zip((0,90,180,270),words["cardinals"]):
                marker(from_horizontal(sky_vectors([az],[0]))[0],"cardinal",text)
        if "zenith" in geometry["overlays"]:
            marker(from_horizontal(sky_vectors([0],[90]))[0],"zenith",words["zenith"])
        if "altAzGrid" in geometry["overlays"]:
            for alt in (15,30,45,60,75):
                curve(from_horizontal(sky_vectors(t,np.full_like(t,alt))),"altAzGrid",dict(altitudeDegrees=alt))
            for az in range(0,360,30):
                alts = np.linspace(0,90,361)
                curve(from_horizontal(sky_vectors(np.full_like(alts,az),alts)),"altAzGrid",dict(azimuthDegrees=az))
    # Transform all celestial overlay samples together, using the same offline
    # observer configuration as the catalogue. No per-point Astropy calls.
    celestial = []
    if "equatorialGrid" in geometry["overlays"]:
        for dec in range(-60,90,30):
            celestial.append(("equatorialGrid",dict(declinationDegrees=dec),t,np.full_like(t,dec),"equatorial"))
        for ra in range(0,360,30):
            decs = np.linspace(-90,90,721)
            celestial.append(("equatorialGrid",dict(rightAscensionDegrees=ra),np.full_like(decs,ra),decs,"equatorial"))
    if "ecliptic" in geometry["overlays"]:
        celestial.append(("ecliptic",None,t,np.zeros_like(t),"ecliptic"))
    for frame in ("equatorial","ecliptic"):
        batch = [item for item in celestial if item[-1] == frame]
        if not batch:
            continue
        lon = np.concatenate([item[2] for item in batch])
        lat = np.concatenate([item[3] for item in batch])
        vectors = sky_overlay_positions(lon,lat,chart if observer else None,frame)
        vectors = from_horizontal(vectors) if observer else vectors
        index = 0
        for kind,identity,longitudes,_,_ in batch:
            curve(vectors[index:index+len(longitudes)],kind,identity)
            index += len(longitudes)
    if scene == "PolarSky":
        sign = 1 if chart["pole"] == "North" else -1
        if observer:
            limit = abs(latitude)
            geometry["circumpolarLimit"] = dict(polarDistanceDegrees=limit, declinationDegrees=sign*(90-limit),
                 region="neverSetting" if sign*latitude > 0 else "neverRising" if sign*latitude < 0 else "onHorizon")
            curve(sky_vectors(t,np.full_like(t,sign*(90-limit))),"circumpolarLimit")
        else:
            # RA-hour labels belong to the reference chart, independently of
            # whether the optional equatorial grid is enabled.
            distance = chart.get("maxPolarDistanceDegrees",90)*0.93
            for hour in range(0,24,2):
                marker(sky_vectors(hour*15,sign*(90-distance)),"rightAscension",f"{hour}h")


def draw_sky_chart(geometry, science, request, palette, *, layout_only=False):
    from matplotlib.patches import Circle
    from matplotlib.collections import LineCollection
    page = geometry["pageMillimeters"]
    plot = geometry["plotMillimeters"]
    fig = plt.figure(figsize=(page[0]/25.4,page[1]/25.4),facecolor=palette["background"])
    ax = fig.add_axes([(1-plot[0]/page[0])/2,0.31,plot[0]/page[0],plot[1]/page[1]])
    ax.set_facecolor(palette["background"])
    x0,x1,y0,y1 = geometry["bounds"]
    ax.set(xlim=(x0,x1),ylim=(y0,y1),aspect="equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color(palette["line"])
    circle = None
    if geometry["sceneType"] != "SkyView":
        ax.axis("off")
        circle = Circle((0,0),x1,facecolor=palette["background"],edgecolor=palette["line"],linewidth=0.8)
        ax.add_patch(circle)
    def clipped(artist):
        artist.set_clip_on(True)
        if circle is not None:
            artist.set_clip_path(circle)
        return artist
    # Raster-like vector mesh gives the exact curved horizon a neutral ground
    # band; the contour calculation uses the inverse projection, not a chord.
    if not layout_only and geometry["mode"] == "ObserverAware" and (geometry["sceneType"] == "SkyView" or
            (geometry["sceneType"] == "PolarSky" and geometry["belowHorizon"] == "Distinguish")):
        xx,yy = np.meshgrid(np.linspace(x0,x1,241),np.linspace(y0,y1,241))
        v = sky_inverse(np.column_stack((xx.ravel(),yy.ravel())),geometry["projection"])
        alt = sky_altitudes(v,geometry).reshape(xx.shape)
        shade = ax.contourf(xx,yy,alt,levels=[-90.001,0],colors=["#dddddd" if request["preset"] == "PrintMonochrome" else "#293440"],zorder=0)
        clipped(shade)
    for kind in dict.fromkeys(p["kind"] for p in geometry["polylines"]) if not layout_only else []:
        for visibility in ("visible","belowHorizon"):
            runs = [p["xy"] for p in geometry["polylines"] if p["kind"] == kind and p["visibility"] == visibility]
            if not runs:
                continue
            width = 0.8 if kind in ("constellation","horizon") else 0.4
            color = palette["foreground"] if kind == "horizon" else palette["line"]
            artist = LineCollection(runs,colors=color,linewidths=width,
                linestyles="dashed" if visibility == "belowHorizon" or kind == "circumpolarLimit" else "solid",
                alpha=0.45 if visibility == "belowHorizon" else 0.5 if "Grid" in kind else 1,zorder=1)
            clipped(ax.add_collection(artist))
    points = geometry["points"]
    for visibility in ("visible","belowHorizon") if not layout_only else []:
        subset = [p for p in points if p["visibility"] == visibility]
        if subset:
            clipped(ax.scatter([p["x"] for p in subset],[p["y"] for p in subset],
                s=[glyph_size(p["magnitude"]) for p in subset],
                facecolors=palette["foreground"] if visibility == "visible" else "none",
                edgecolors="none" if visibility == "visible" else palette["line"],
                linewidths=0 if visibility == "visible" else 0.5,zorder=2))
    if layout_only:
        ax.apply_aspect()
    else:
        fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    layout_done = "starLabels" in geometry
    occupied = []
    obstacle_ids = []
    glyph_positions = ax.transData.transform(np.array([[p["x"],p["y"]] for p in points]).reshape(-1,2)) if not layout_done else np.empty((0,2))
    glyph_radii = np.array([math.sqrt(glyph_size(p["magnitude"]))*fig.dpi/144+2+
                          (0.5*fig.dpi/144 if p["visibility"] == "belowHorizon" else 0)
                          for p in points]) if not layout_done else np.empty(0)
    occupied.extend(np.column_stack((glyph_positions-glyph_radii[:,None],glyph_positions+glyph_radii[:,None])).tolist())
    obstacle_ids.extend(dict(kind="glyph",hip=p["hip"]) for p in points if not layout_done)
    # Reserve the exact inset marker lettering as well as previously placed names.
    for marker in geometry["markers"] if not layout_done else []:
        trial = ax.text(*(np.array([marker["x"],marker["y"]])*0.94),marker["text"],
                        ha="center",va="center",fontsize=7)
        occupied.append(trial.get_window_extent(renderer).extents.tolist())
        obstacle_ids.append(dict(kind="marker",text=marker["text"]))
        trial.remove()
    line_starts, line_ends, line_padding, line_ids = [], [], [], []
    for index,path in enumerate(geometry["polylines"]) if not layout_done else []:
        pixels = ax.transData.transform(path["xy"])
        line_starts.extend(pixels[:-1])
        line_ends.extend(pixels[1:])
        width = 0.8 if path["kind"] in ("constellation","horizon") else 0.4
        line_padding.extend([width*fig.dpi/144+0.5]*(len(pixels)-1))
        line_ids.extend([index]*(len(pixels)-1))
    line_starts, line_ends = np.array(line_starts).reshape(-1,2), np.array(line_ends).reshape(-1,2)
    line_padding, line_ids = np.array(line_padding), np.array(line_ids)
    line_low = np.minimum(line_starts,line_ends)-line_padding[:,None]
    line_high = np.maximum(line_starts,line_ends)+line_padding[:,None]
    leaders = []  # Display-coordinate segments, reserved against later labels.

    def segment_boxes(start, end, boxes, padding=0):
        """Exact closed segment/rectangle intersection, including parallel axes."""
        boxes = np.asarray(boxes).reshape(-1,4)
        lo,hi = boxes[:,:2]-padding,boxes[:,2:]+padding
        delta = end-start
        parallel = np.abs(delta)<1e-12
        outside = np.any(parallel & ((start<lo)|(start>hi)),axis=1)
        t0 = np.divide(lo-start,delta,out=np.full_like(lo,-np.inf),where=~parallel)
        t1 = np.divide(hi-start,delta,out=np.full_like(hi,np.inf),where=~parallel)
        return (np.maximum(0,np.minimum(t0,t1).max(axis=1)) <=
                np.minimum(1,np.maximum(t0,t1).min(axis=1))) & ~outside

    def draw_leader(leader):
        if leader is not None:
            # Same plain, foreground 0.8 pt connector as draw_chart.
            clipped(ax.plot(*np.array(leader["endpoints"]).T,color=palette["foreground"],
                            linewidth=0.8,zorder=2.9)[0])

    def leader_to(candidate, star_index, occupied_array):
        own = glyph_positions[star_index]
        anchors = [np.clip(own,candidate.p0,candidate.p1)]
        # Try the closest point first, then the facing box edges. A leader may
        # meet any exposed point on its own circular glyph, not just the point
        # on the ray to its centre. Every candidate is a straight connector.
        for fraction in (0,.25,.5,.75,1):
            if own[0] < candidate.x0:
                anchors.append([candidate.x0,candidate.y0+fraction*candidate.height])
            if own[0] > candidate.x1:
                anchors.append([candidate.x1,candidate.y0+fraction*candidate.height])
            if own[1] < candidate.y0:
                anchors.append([candidate.x0+fraction*candidate.width,candidate.y0])
            if own[1] > candidate.y1:
                anchors.append([candidate.x0+fraction*candidate.width,candidate.y1])
        ink_radii = glyph_radii-2
        # Only glyphs inside the connector's bounding reach can intersect it.
        nearby = np.linalg.norm(glyph_positions-own,axis=1) <= 40*fig.dpi/72+2*ink_radii.max()
        nearby[star_index] = False
        positions,radii = glyph_positions[nearby],ink_radii[nearby]
        angles = np.radians([0,10,-10,20,-20,30,-30,40,-40,50,-50,60,-60,70,-70,80,-80])
        starts = np.repeat(np.array(anchors),len(angles),axis=0)
        directions = starts-own
        directions /= np.linalg.norm(directions,axis=1)[:,None]
        angles = np.tile(angles,len(anchors))
        ends = own+ink_radii[star_index]*np.column_stack((
            directions[:,0]*np.cos(angles)-directions[:,1]*np.sin(angles),
            directions[:,0]*np.sin(angles)+directions[:,1]*np.cos(angles)))
        deltas = ends-starts
        lengths = np.linalg.norm(deltas,axis=1)
        valid = (lengths<=40*fig.dpi/72) & (np.sum((starts-ends)*(ends-own),axis=1)>=0)
        # Include half the 0.8 pt connector stroke, and test all other glyphs.
        # The two-pixel label clearance is not part of a glyph's drawn edge.
        t = np.clip(np.sum((positions[None,:,:]-starts[:,None,:])*deltas[:,None,:],axis=2)/
                    lengths[:,None]**2,0,1)
        clearance = np.linalg.norm(positions[None,:,:]-(starts[:,None,:]+t[:,:,None]*deltas[:,None,:]),axis=2)
        hits = clearance < radii[None,:]+0.8*fig.dpi/144
        valid &= ~hits.any(axis=1)
        end_clearance = np.linalg.norm(positions[None,:,:]-ends[:,None,:],axis=2)-radii[None,:]
        valid &= (end_clearance>=-1e-9).all(axis=1)
        for i in np.flatnonzero(valid):
            if segment_boxes(starts[i],ends[i],occupied_array[len(points):],0.8*fig.dpi/144+0.5).any():
                continue
            return dict(endpoints=ax.transData.inverted().transform([starts[i],ends[i]]).tolist(),
                        endpointsPixels=np.array([starts[i],ends[i]]).tolist(),lengthPoints=lengths[i]*72/fig.dpi), []
        return None, [dict(kind="leader",reason="noClearGlyphEdgeRoute")]

    fig.label_sources = []
    if not layout_done:
        geometry["starLabels"] = []
    def place(text,center,fontsize,italic=False,star_index=None):
        px,py = ax.transData.transform(center)
        trial = ax.text(*center,text,ha="center",va="center",fontsize=fontsize,fontstyle="italic" if italic else "normal")
        box = trial.get_window_extent(renderer)
        trial.remove()
        width = ax.bbox.width
        if star_index is None:
            offsets = [(0,0)] + [(width*f*dx,width*f*dy) for f in (.01,.02,.03)
                                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(.707,.707),(-.707,.707),(.707,-.707),(-.707,-.707))]
            adjacent_count = len(offsets)
        else:
            # Text centres sit just beyond the labelled glyph's reserved radius.
            # The 3% constellation-centre rule does not apply to star names.
            radius = glyph_radii[star_index]
            offsets = []
            for gap in (0.75,1.5,3):
                sx,sy = radius+gap+box.width/2, radius+gap+box.height/2
                offsets.extend([(sx,0),(-sx,0),(0,sy),(0,-sy)])
                # Slide along each side: a long name can clear a neighbour
                # without increasing its distance from the labelled glyph.
                for fraction in (.25,-.25,.5,-.5,.75,-.75,1,-1):
                    offsets.extend([(sx,fraction*box.height/2),(-sx,fraction*box.height/2),
                                    (fraction*box.width/2,sy),(fraction*box.width/2,-sy)])
                for degrees in range(5,360,5):
                    a = math.radians(degrees)
                    cx,cy = math.cos(a),math.sin(a)
                    offsets.append(((radius+gap)*cx+math.copysign(box.width/2,cx),
                                    (radius+gap)*cy+math.copysign(box.height/2,cy)))
            adjacent_count = len(offsets)
            # Exhaust adjacent candidates first, then search nearby free space.
            # The connector, rather than nearest-glyph proximity, identifies
            # the star in this second pass. Bound its length to 40 points.
            # A two-pixel lattice searches free space around the glyph, ordered
            # by distance to the label box. The bound is a 40 pt leader; a
            # candidate's centre can be farther away by half the text extent.
            reach = radius+40*fig.dpi/72
            xx,yy = np.meshgrid(np.arange(-reach-box.width/2,reach+box.width/2,2),
                               np.arange(-reach-box.height/2,reach+box.height/2,2))
            grid = np.column_stack((xx.ravel(),yy.ravel()))
            gaps = np.linalg.norm(np.maximum(np.abs(grid)-[box.width/2,box.height/2],0),axis=1)
            grid = grid[(gaps>=radius+0.75)&(gaps<=reach)]
            gaps = np.linalg.norm(np.maximum(np.abs(grid)-[box.width/2,box.height/2],0),axis=1)
            offsets.extend(grid[np.argsort(gaps,kind="stable")].tolist())
        occupied_array = np.array(occupied).reshape(-1,4)
        all_boxes = box.extents+np.tile(np.array(offsets),(1,2))
        # Restrict collision work to obstacles within the union of candidates.
        possible = ((occupied_array[:,2]>=all_boxes[:,0].min()) & (occupied_array[:,0]<=all_boxes[:,2].max()) &
                    (occupied_array[:,3]>=all_boxes[:,1].min()) & (occupied_array[:,1]<=all_boxes[:,3].max()))
        if star_index is not None:
            possible[star_index] = True
        obstacle_indices = np.flatnonzero(possible)
        test_obstacles = occupied_array[possible]
        test_glyphs = obstacle_indices[obstacle_indices<len(points)]
        positions,radii = glyph_positions[test_glyphs],glyph_radii[test_glyphs]
        glyph_blockers = np.full(len(all_boxes),-1,dtype=int)
        dense_rows = len(positions)>=256
        def glyph_rejections(begin,end,adjacent=False):
            boxes = all_boxes[begin:end]
            groups = ([np.arange(len(boxes))] if adjacent or not dense_rows else
                      [np.flatnonzero(boxes[:,1]==y) for y in np.unique(boxes[:,1])])
            for indices in groups:
                candidates = boxes[indices]
                near = (np.arange(len(positions)) if adjacent or not dense_rows else np.flatnonzero(
                    (positions[:,1]+radii>=candidates[0,1]) & (positions[:,1]-radii<=candidates[0,3])))
                if not len(near):
                    continue
                if adjacent or not dense_rows:
                    dx = np.maximum(np.maximum(candidates[:,None,0]-positions[None,near,0],
                                               positions[None,near,0]-candidates[:,None,2]),0)
                    dy = np.maximum(np.maximum(candidates[:,None,1]-positions[None,near,1],
                                               positions[None,near,1]-candidates[:,None,3]),0)
                    squared = dx*dx+dy*dy
                    hits = squared<radii[None,near]**2
                    if adjacent:
                        own_distance = np.linalg.norm(np.maximum(np.maximum(candidates[:,:2]-glyph_positions[star_index],
                            glyph_positions[star_index]-candidates[:,2:]),0),axis=1)-glyph_radii[star_index]
                        hits |= np.sqrt(squared)-radii[None,near] < own_distance[:,None]-1e-9
                else:
                    # Within one row the vertical distance is constant. The
                    # circular exclusion therefore becomes an exact horizontal
                    # interval; calculate its half-width once per glyph.
                    dy = np.maximum(np.maximum(candidates[0,1]-positions[near,1],
                                               positions[near,1]-candidates[0,3]),0)
                    half = np.sqrt(np.maximum(radii[near]**2-dy*dy,0))
                    hits = ((candidates[:,None,0]<positions[None,near,0]+half) &
                            (candidates[:,None,2]>positions[None,near,0]-half) & (dy<radii[near]))
                # Its own reservation never rejects a label: all generated
                # boxes already start outside its padded circular extent.
                hits[:,test_glyphs[near]==star_index] = False
                blocked = hits.any(axis=1)
                glyph_blockers[begin+indices[blocked]] = test_glyphs[near[np.argmax(hits[blocked],axis=1)]]
        if star_index is not None:
            glyph_rejections(0,adjacent_count,adjacent=True)
        rejection_counts = {}

        def reject(extent, blockers, count=1):
            # Keep exact obstacle examples and counts without putting thousands
            # of duplicate rectangles into the hashed/exported manifest.
            key = tuple(tuple(sorted(b.items())) for b in blockers)
            if key not in rejection_counts:
                rejection_counts[key] = dict(extentPixels=list(extent),blockers=blockers,count=0)
            rejection_counts[key]["count"] += count

        # Test cheap box/glyph collisions in batches, so dense scenes do not
        # repeat transforms and array allocation for thousands of blocked boxes.
        batches = list(range(0,adjacent_count,256))+list(range(adjacent_count,len(offsets),256))
        for first in batches:
            last = min(first+256,adjacent_count if first<adjacent_count else len(offsets))
            if star_index is not None and first>=adjacent_count:
                # Only search the free-space lattice after every adjacent
                # candidate fails. Group its rows to omit vertically disjoint
                # glyphs in dense fields. For short glyph lists, direct small
                # batches avoid the grouping overhead with the same predicate.
                if dense_rows and first==adjacent_count:
                    glyph_rejections(adjacent_count,len(offsets))
                elif not dense_rows:
                    glyph_rejections(first,last)
            shifts = np.array(offsets[first:last])
            boxes = all_boxes[first:first+len(shifts)]
            lo,hi = boxes[:,:2],boxes[:,2:]
            if star_index is not None:
                rectangles = test_obstacles[len(test_glyphs):]
                rectangle_indices = obstacle_indices[len(test_glyphs):]
                first_obstacle = glyph_blockers[first:first+len(shifts)].copy()
            else:
                rectangles,rectangle_indices = test_obstacles,obstacle_indices
                first_obstacle = np.full(len(shifts),-1,dtype=int)
            hits = ((lo[:,None,0]<rectangles[None,:,2])&(hi[:,None,0]>rectangles[None,:,0])&
                    (lo[:,None,1]<rectangles[None,:,3])&(hi[:,None,1]>rectangles[None,:,1]))
            rectangular = hits.any(axis=1)&(first_obstacle<0)
            if rectangular.any():
                first_obstacle[rectangular] = rectangle_indices[np.argmax(hits[rectangular],axis=1)]
            blocked = first_obstacle>=0
            if blocked.any():
                for index in np.unique(first_obstacle[blocked]):
                    matches = np.flatnonzero(first_obstacle==index)
                    reject(boxes[matches[0]],[obstacle_ids[int(index)]],len(matches))
            for j in np.flatnonzero(~blocked):
                dx,dy = shifts[j]
                candidate = Bbox.from_extents(*boxes[j])
                blockers = []
                leader = None
                with_leader = first+j>=adjacent_count
                if (candidate.x0<ax.bbox.x0+1 or candidate.x1>ax.bbox.x1-1 or
                      candidate.y0<ax.bbox.y0+1 or candidate.y1>ax.bbox.y1-1):
                    blockers.append(dict(kind="margin"))
                else:
                    corners = ax.transData.inverted().transform(candidate.corners())
                    vectors = sky_inverse(corners,geometry["projection"])
                    if not sky_domain(vectors,geometry).all():
                        blockers.append(dict(kind="margin",boundary="domain"))
                    elif geometry["mode"]=="ObserverAware" and np.any(sky_altitudes(vectors,geometry)<0):
                        blockers.append(dict(kind="margin",boundary="horizon"))
                if not blockers:
                    nearby = np.all((candidate.p0<=line_high)&(candidate.p1>=line_low),axis=1)
                    starts,ends = line_starts[nearby],line_ends[nearby]
                    low,high = candidate.p0-line_padding[nearby,None],candidate.p1+line_padding[nearby,None]
                    delta = ends-starts
                    parallel = np.abs(delta)<1e-12
                    outside = np.any(parallel & ((starts<low)|(starts>high)),axis=1)
                    t0 = np.divide(low-starts,delta,out=np.full_like(delta,-np.inf),where=~parallel)
                    t1 = np.divide(high-starts,delta,out=np.full_like(delta,np.inf),where=~parallel)
                    enter = np.maximum(0,np.minimum(t0,t1).max(axis=1))
                    leave = np.minimum(1,np.maximum(t0,t1).min(axis=1))
                    blockers.extend(dict(kind="line",index=int(i)) for i in np.unique(line_ids[nearby][(enter<=leave)&~outside]))
                if not blockers:
                    for index,(start,end) in enumerate(leaders):
                        if segment_boxes(start,end,[candidate.extents],0.8*fig.dpi/144+0.5)[0]:
                            blockers.append(dict(kind="leader",index=index))
                if with_leader and not blockers:
                    leader,blockers = leader_to(candidate,star_index,occupied_array)
                if blockers:
                    reject(candidate.extents.tolist(),blockers)
                    continue
                position = ax.transData.inverted().transform((px+dx,py+dy))
                clipped(ax.text(*position,text,ha="center",va="center",fontsize=fontsize,
                                fontstyle="italic" if italic else "normal",color=palette["foreground"],zorder=4))
                occupied.append(candidate.expanded(1.02,1.05).extents.tolist())
                obstacle_ids.append(dict(kind="label",text=text))
                if leader is not None:
                    leaders.append(np.array(leader["endpointsPixels"]))
                    draw_leader(leader)
                return dict(position=position.tolist(),extentPixels=candidate.extents.tolist(),
                            offsetFraction=math.hypot(dx,dy)/width,**({"leader":leader} if star_index is not None else {})), []
        return None, list(rejection_counts.values())
    terms = catalogue()
    term_hips = {e["hip"] for e in terms["stars"]}
    for saved in geometry["starLabels"] + geometry["labels"] if layout_done else []:
        if saved["status"] == "placed":
            draw_leader(saved.get("leader"))
            clipped(ax.text(*saved["position"],saved["text"],ha="center",va="center",
                            fontsize=8 if "code" in saved else 7,fontstyle="italic" if "code" in saved else "normal",
                            color=palette["foreground"],zorder=4))
    # Longer names need a wider uninterrupted gap in crowded fields. Reserve
    # those first, then use brightness and HIP for deterministic tie breaking.
    def label_order(p):
        name,_ = star_label(p["hip"],p["name"],terms)
        return (-len(name),p["magnitude"],p["hip"])
    eligible = [p for p in points if p["visibility"] == "visible" and
                (p["hip"] in REQUIRED_LABEL_HIPS or (p["hip"] in term_hips and p["magnitude"] <= AUTOMATIC_LABEL_MAGNITUDE))]
    for p in sorted(eligible,key=label_order) if not layout_done else []:
        name,source = star_label(p["hip"],p["name"],terms)
        placement,rejections = place(name,(p["x"],p["y"]),7,star_index=points.index(p))
        geometry["starLabels"].append(dict(hip=p["hip"],text=name,status="placed" if placement else "omitted",
            **(placement or {"leader":None,"reason":"noAdjacentOrLeaderPosition","rejectedCandidates":rejections})))
        if placement and source:
            fig.label_sources.append(source)
    if layout_done:
        for saved in geometry["starLabels"]:
            if saved["status"] == "placed":
                p = next(p for p in points if p["hip"] == saved["hip"])
                _,source = star_label(p["hip"],p["name"],terms)
                if source:
                    fig.label_sources.append(source)
    for label in geometry["labels"] if not layout_done else []:
        if label["status"] != "candidate":
            continue
        placement,_ = place(label["text"],label["center"],8,italic=True)
        label.update(status="placed" if placement else "omitted",**(placement or {"reason":"collisionOrMargin"}))
    if layout_only:
        return fig
    # Cardinal/horizon anchors stay exact in the manifest. Text is inset towards
    # the plot centre so no lettering is cropped at the boundary circle/frame.
    for marker in geometry["markers"]:
        position = np.array([marker["x"],marker["y"]])*0.94
        clipped(ax.text(*position,marker["text"],ha="center",va="center",fontsize=7,
                        color=palette["foreground"],zorder=5))
    words = labels(request)
    title = words[{"SkyView":"skyView","FullSky":"fullSky","PolarSky":"polarSky"}[geometry["sceneType"]]]
    if geometry["sceneType"] == "PolarSky":
        title += " — " + words["northPole" if request["skyChart"]["pole"] == "North" else "southPole"]
    fig.suptitle(title,fontsize=14,color=palette["foreground"],y=.95)
    projection_text = words["stereographicProjection" if geometry["projection"]["name"] == "Stereographic" else "azimuthalEquidistantProjection"]
    details = projection_text + " | " + words["observerView" if geometry["mode"] == "ObserverAware" else "referenceChart"]
    if geometry["mode"] == "ObserverAware":
        details = time_note(science,request["skyChart"],request["language"]) + "\n" + coordinate_note(request["skyChart"]["observer"],request["language"],words) + "\n" + details
    fig.text(.5,.255,details,ha="center",va="top",fontsize=8,color=palette["foreground"],linespacing=1.5)
    fig.text(.5,.16,words["limitingMagnitude"]+": "+decimal(request["skyChart"]["magnitudeLimit"],request["language"])+" | "+words["noRefraction"],ha="center",fontsize=8,color=palette["foreground"])
    fig.text(.5,.135,words["solarSystemNotice"],ha="center",fontsize=8,color=palette["foreground"])
    for i,line in enumerate(attribution(science,words,projection_text,j2000_positions=geometry["mode"] == "Reference")):
        fig.text(.5,.105-i*.018,line,ha="center",fontsize=7,color=palette["foreground"])
    fig.text(.5,.02,"HYG v4.1: David Nash / Astronexus (CC BY-SA 4.0)",ha="center",fontsize=7,color=palette["foreground"])
    return fig
