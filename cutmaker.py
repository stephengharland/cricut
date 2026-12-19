"""Makes and checks SVG files for a Cricut. All design sizes are millimetres.

  ./cricut make designs/card.json    writes card.svg and card-preview.png beside it, then checks them
  ./cricut check any-file.svg        checks an SVG from anywhere
  ./cricut fonts [word]              lists fonts on this Mac
"""
import json
import logging
import re
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict
from pathlib import Path as File

import pathops
import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTCollection, TTFont
from PIL import Image, ImageDraw, ImageFont
from shapely.affinity import affine_transform
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.ops import unary_union

MM_PER_INCH = 25.4
MAT_SHORT, MAT_LONG = 11.5 * MM_PER_INCH, 23.5 * MM_PER_INCH  # usable area of the 12x12 and 12x24 mats
MAX_PATHS = 5000          # Design Space refuses more
THIN_MM = 1.0             # card narrower than this tends to tear
UNITS = 1000              # skia works on 32-bit floats, so shapes are built in thousandths of a mm
TOOLS = {"pen": "#1a1a1a", "score": "#2f6fde", "cut": "#e4572e"}
CUT_COLOURS = ["#e4572e", "#3a9d7c", "#8458b3", "#e0a526", "#c2416c", "#4a7d9d"]
FONT_DIRS = ["/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts", "~/Library/Fonts"]
SVG_NS = "http://www.w3.org/2000/svg"


logging.getLogger("fontTools").setLevel(logging.ERROR)  # hide notes about quirks in installed fonts


class DesignError(Exception):
    pass


# ---------- fonts and text ----------

def list_fonts():
    found = {}
    for folder in FONT_DIRS:
        for path in sorted(File(folder).expanduser().glob("*.[toTO][tT][cfCF]")):
            try:
                faces = TTCollection(str(path), lazy=True).fonts if path.suffix.lower() == ".ttc" \
                    else [TTFont(str(path), lazy=True)]
                for index, face in enumerate(faces):
                    names = face["name"]
                    family = names.getDebugName(16) or names.getDebugName(1)
                    style = names.getDebugName(17) or names.getDebugName(2) or "Regular"
                    if family and not family.startswith("."):
                        found.setdefault((family, style), (str(path), index))
            except Exception:
                continue  # a font file this library cannot read is simply not offered
    return found


def find_font(family, style=None):
    fonts = {k: v for k, v in list_fonts().items() if k[0].lower() == family.lower()}
    if not fonts:
        raise DesignError(f'No font called "{family}" on this Mac. Try: ./cricut fonts')
    if style:
        for (_, s), where in fonts.items():
            if s.lower() == style.lower():
                return where
        raise DesignError(f'"{family}" has no "{style}" style. It has: {", ".join(sorted(s for _, s in fonts))}')
    for wanted in ("Regular", "Roman", "Book", "Medium"):
        if (family_key := next((k for k in fonts if k[1] == wanted), None)):
            return fonts[family_key]
    return fonts[sorted(fonts)[0]]


def text_path(text, family, style=None, tracking=0):
    """Text as welded outlines in font units, y pointing down."""
    file, index = find_font(family, style)
    font = TTFont(file, fontNumber=index)
    glyphs, order = font.getGlyphSet(), font.getGlyphOrder()
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb.Font(hb.Face(hb.Blob.from_file_path(file), index)), buf)
    path, x = pathops.Path(), 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        if info.codepoint == 0:
            raise DesignError(f'"{family}" has no shape for "{text[info.cluster]}". Pick another font.')
        pen = TransformPen(path.getPen(glyphSet=glyphs), (1, 0, 0, -1, x + pos.x_offset, -pos.y_offset))
        glyphs[order[info.codepoint]].draw(pen)
        x += pos.x_advance + tracking
    path.simplify(fix_winding=True)  # joins overlapping letters so script fonts cut as one piece
    return path


# ---------- building shapes ----------

def transformed(path, m):
    out = pathops.Path()
    path.draw(TransformPen(out.getPen(), m))
    return out


def rounded_rect(pen, x, y, w, h, r):
    r, k = min(r, w / 2, h / 2), 0.5522847498
    if r <= 0:
        pen.moveTo((x, y))
        for p in ((x + w, y), (x + w, y + h), (x, y + h)):
            pen.lineTo(p)
        return pen.closePath()
    c = r * (1 - k)
    pen.moveTo((x + r, y))
    pen.lineTo((x + w - r, y))
    pen.curveTo((x + w - c, y), (x + w, y + c), (x + w, y + r))
    pen.lineTo((x + w, y + h - r))
    pen.curveTo((x + w, y + h - c), (x + w - c, y + h), (x + w - r, y + h))
    pen.lineTo((x + r, y + h))
    pen.curveTo((x + c, y + h), (x, y + h - c), (x, y + h - r))
    pen.lineTo((x, y + r))
    pen.curveTo((x, y + c), (x + c, y), (x + r, y))
    pen.closePath()


def fitted(path, item):
    """Scale to fit_w / fit_h (mm) and centre on cx, cy (mm). Returns thousandths of a mm."""
    x0, y0, x1, y1 = path.bounds
    sizes = [item[k] / d for k, d in (("fit_w", x1 - x0), ("fit_h", y1 - y0)) if item.get(k)]
    if not sizes:
        raise DesignError(f'Give "{item.get("text", item["shape"])}" a fit_w or fit_h in mm.')
    s = min(sizes) * UNITS
    cx, cy = item["cx"] * UNITS, item["cy"] * UNITS
    return transformed(path, (s, 0, 0, s, cx - s * (x0 + x1) / 2, cy - s * (y0 + y1) / 2))


def item_path(item):
    shape = item["shape"]
    if shape == "text":
        path = fitted(text_path(item["text"], item["font"], item.get("style"), item.get("tracking", 0)), item)
    elif shape == "path":
        raw = pathops.Path()
        parse_path(item["d"], raw.getPen())
        path = fitted(raw, item) if "cx" in item else transformed(raw, (UNITS, 0, 0, UNITS, 0, 0))
    else:
        path = pathops.Path()
        pen = TransformPen(path.getPen(), (UNITS, 0, 0, UNITS, 0, 0))
        if shape == "rect":
            rounded_rect(pen, item["x"], item["y"], item["w"], item["h"], item.get("r", 0))
        elif shape == "circle":
            d = item["d"]
            rounded_rect(pen, item["cx"] - d / 2, item["cy"] - d / 2, d, d, d / 2)
        elif shape == "polygon":
            first, *rest = item["points"]
            pen.moveTo(tuple(first))
            for p in rest:
                pen.lineTo(tuple(p))
            pen.closePath()
        else:
            raise DesignError(f'Unknown shape "{shape}". Use rect, circle, polygon, path, text or line.')
    if item.get("grow"):  # a border around the shape, for backing layers and stickers
        grown = polygons(contours(path)).buffer(item["grow"] * UNITS, resolution=24).simplify(UNITS * 0.01)
        path = pathops.Path()
        for poly in getattr(grown, "geoms", [grown]):
            for ring in [poly.exterior] + ([] if item.get("fill_gaps", True) else list(poly.interiors)):
                pen = path.getPen()
                pts = list(ring.coords)[:-1]
                pen.moveTo(pts[0])
                for p in pts[1:]:
                    pen.lineTo(p)
                pen.closePath()
    return path


def build(design):
    """Returns layers: {name: (tool, colour, svg path data in mm)} and their overall bounds in mm."""
    layers, open_lines = OrderedDict(), {}
    for item in design["items"]:
        tool = item.get("tool", "cut")
        if tool not in TOOLS:
            raise DesignError(f'Unknown tool "{tool}". Use cut, score or pen.')
        is_line = item["shape"] == "line"
        if (tool == "cut" and is_line) or (tool == "score" and not is_line):
            raise DesignError("Cut needs a closed shape, and score needs a line.")
        key = (tool, item.get("layer", tool))
        if is_line:
            open_lines.setdefault(key, []).append(item["points"])
            layers.setdefault(key, None)
            continue
        path, base = item_path(item), layers.get(key)
        if item.get("hole"):
            if base is None:
                raise DesignError("A hole needs a shape before it in the same layer.")
            layers[key] = pathops.op(base, path, pathops.PathOp.DIFFERENCE)
        else:
            layers[key] = path if base is None else pathops.op(base, path, pathops.PathOp.UNION)

    boxes = [p.bounds for p in layers.values() if p] + [
        (min(x for x, _ in l) * UNITS, min(y for _, y in l) * UNITS,
         max(x for x, _ in l) * UNITS, max(y for _, y in l) * UNITS) for ls in open_lines.values() for l in ls]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)

    out, cut_n = [], 0
    for tool in ("cut", "score", "pen"):  # later layers sit on top, so the card must not hide its fold
        for (t, name), path in layers.items():
            if t != tool:
                continue
            pen = SVGPathPen(None, ntos=lambda v: f"{v:.3f}".rstrip("0").rstrip("."))
            to_mm = TransformPen(pen, (1 / UNITS, 0, 0, 1 / UNITS, -x0 / UNITS, -y0 / UNITS))
            if path:
                path.draw(to_mm)
            for line in open_lines.get((t, name), []):
                to_mm.moveTo(tuple(v * UNITS for v in line[0]))
                for p in line[1:]:
                    to_mm.lineTo(tuple(v * UNITS for v in p))
                to_mm.endPath()
            colour = TOOLS[tool]
            if tool == "cut":
                colour, cut_n = CUT_COLOURS[cut_n % len(CUT_COLOURS)], cut_n + 1
            lines_only = path is None
            out.append((f"{tool.upper()}-{re.sub('[^A-Za-z0-9]+', '-', name)}", colour, lines_only, pen.getCommands()))
    return out, ((x1 - x0) / UNITS, (y1 - y0) / UNITS)


def write_svg(design, file):
    layers, (w, h) = build(design)
    rows = [f'<svg xmlns="{SVG_NS}" width="{w / MM_PER_INCH:.4f}in" height="{h / MM_PER_INCH:.4f}in" '
            f'viewBox="0 0 {w:.3f} {h:.3f}">']
    for name, colour, lines_only, d in layers:
        paint = f'fill="none" stroke="{colour}" stroke-width="0.25"' if lines_only \
            else f'fill="{colour}" fill-rule="evenodd"'
        rows.append(f'  <path id="{name}" {paint} d="{d}"/>')
    file.write_text("\n".join(rows + ["</svg>", ""]))


# ---------- reading an SVG back and checking it ----------

class Flatten(BasePen):
    """Turns path data into point lists, remembering which ones were closed."""

    def __init__(self):
        super().__init__(None)
        self.lines = []

    def _moveTo(self, p):
        self.lines.append([[p], False])

    def _lineTo(self, p):
        self.lines[-1][0].append(p)

    def _curveToOne(self, a, b, c):
        s = self._getCurrentPoint()
        for i in range(1, 17):
            t = i / 16
            u = 1 - t
            self.lines[-1][0].append(tuple(
                u ** 3 * s[k] + 3 * u * u * t * a[k] + 3 * u * t * t * b[k] + t ** 3 * c[k] for k in (0, 1)))

    def _closePath(self):
        self.lines[-1][1] = True


def contours(path):
    pen = Flatten()
    path.draw(pen)
    return [pts for pts, _ in pen.lines]


def polygons(rings):
    """Overlapping rings as even-odd shapes, the way Design Space fills them."""
    shape = MultiPolygon()
    for ring in rings:
        if len(ring) > 2:
            shape = shape.symmetric_difference(Polygon(ring).buffer(0))
    return shape


def to_mm(value):
    m = re.fullmatch(r"\s*([\d.]+)\s*(mm|cm|in)\s*", value or "")
    return float(m[1]) * {"mm": 1, "cm": 10, "in": MM_PER_INCH}[m[2]] if m else None


def read_svg(file):
    """Returns (width_mm, height_mm, layers, problems). Layer points are in mm."""
    problems, layers = [], []
    root = ET.parse(str(file)).getroot()
    tag = lambda el: el.tag.split("}")[-1] if isinstance(el.tag, str) else "comment"
    bad = {"text": "live text (turn it into outlines)", "image": "a picture (it will not cut)",
           "clipPath": "a clipping path", "mask": "a mask", "pattern": "a pattern fill",
           "linearGradient": "a gradient", "radialGradient": "a gradient", "use": "a linked copy", "filter": "an effect"}
    for what in sorted({bad[tag(el)] for el in root.iter() if tag(el) in bad}):
        problems.append(f"The file has {what}, which Design Space does not accept.")
    w, h = to_mm(root.get("width")), to_mm(root.get("height"))
    box = [float(v) for v in re.split(r"[\s,]+", (root.get("viewBox") or "").strip()) if v]
    if not (w and h and len(box) == 4):
        problems.append("The file has no real-world size (width and height in mm, cm or in, plus a viewBox).")
        return None, None, layers, problems
    sx, sy = w / box[2], h / box[3]
    if abs(sx / sy - 1) > 0.002:
        problems.append("Width and height are scaled differently, so the design would come out stretched.")
    others = {"rect", "circle", "ellipse", "line", "polyline", "polygon"}
    if any(tag(el) in others for el in root.iter()):
        problems.append("The file has basic shapes this checker cannot measure. Convert them to paths.")
    if any(el.get("transform") for el in root.iter()):
        problems.append("The file has transforms this checker cannot measure. Flatten them first.")
    for el in root.iter():
        if tag(el) != "path":
            continue
        pen = Flatten()
        parse_path(el.get("d", ""), pen)
        name = el.get("id") or "unnamed"
        prefix = name.split("-")[0].lower()
        tool = prefix if prefix in TOOLS else ("cut" if el.get("fill") != "none" else "unknown")
        lines = [([((x - box[0]) * sx, (y - box[1]) * sy) for x, y in pts], closed) for pts, closed in pen.lines]
        layers.append({"name": name, "tool": tool, "lines": lines,
                       "colour": el.get("fill") if el.get("fill") not in (None, "none") else el.get("stroke", "#000000")})
    return w, h, layers, problems


def check(file):
    w, h, layers, problems = read_svg(file)
    warnings = []
    if not layers:
        problems.append("There is nothing to cut in the file.")
    if len(layers) > MAX_PATHS:
        problems.append(f"The file has {len(layers)} paths. Design Space stops at {MAX_PATHS}.")
    if w and (min(w, h) > MAT_SHORT or max(w, h) > MAT_LONG):
        problems.append(f"At {w:.0f} x {h:.0f} mm it is too big for a Cricut mat.")
    elif w and max(w, h) > MAT_SHORT:
        warnings.append("It needs the long 12 x 24 inch mat.")
    colours = [l["colour"] for l in layers]
    if len(set(colours)) < len(colours):
        warnings.append("Two layers share a colour, so they are harder to tell apart in Design Space.")
    cut_area = MultiPolygon()
    for layer in layers:
        name, tool = layer["name"], layer["tool"]
        still_open = [1 for pts, closed in layer["lines"] if not closed and pts[0] != pts[-1]]
        if tool == "unknown":
            problems.append(f'"{name}" does not say whether it is a cut, score or pen layer.')
        if tool == "cut":
            if still_open:
                problems.append(f'"{name}" has {len(still_open)} cut line(s) that do not join up.')
                continue
            shape = polygons([pts for pts, _ in layer["lines"]])
            cut_area = cut_area.union(shape)
            pieces = list(getattr(shape, "geoms", [shape]))
            loose = sum(1 for a in pieces for b in pieces
                        if a is not b and Polygon(b.exterior).contains(a) and not b.contains(a))
            if loose:
                warnings.append(f'"{name}" has {loose} piece(s) sitting inside a hole, such as the middle of an "o". '
                                "On card they fall out. On vinyl that is fine.")
            r = THIN_MM / 2
            lost = shape.difference(shape.buffer(-r).buffer(r * 1.001))
            if any(p.area > 4 * r * r for p in getattr(lost, "geoms", [lost])):
                warnings.append(f'"{name}" has parts thinner than {THIN_MM:g} mm, which can tear. Try it bigger or bolder.')
        if tool == "score" and len(still_open) < len(layer["lines"]):
            problems.append(f'"{name}" is a closed shape, so it is not a fold line.')
    if not cut_area.is_empty:
        edge = cut_area.buffer(0.1)
        for layer in layers:
            if layer["tool"] in ("score", "pen") and not all(
                    edge.contains(LineString(pts)) for pts, _ in layer["lines"] if len(pts) > 1):
                problems.append(f'"{layer["name"]}" runs off the edge of the cut shape or across a hole.')
    return w, h, layers, problems, warnings


def report(file):
    w, h, layers, problems, warnings = check(file)
    print(f"{file}")
    if w:
        print(f"Size: {w:.1f} x {h:.1f} mm  (Design Space should show {w / 25.4:.2f} x {h / 25.4:.2f} in, "
              f"or {w / 10:.2f} x {h / 10:.2f} cm)")
    does = {"cut": "Basic Cut", "score": "Score", "pen": "Pen", "unknown": "?"}
    for l in layers:
        xs = [x for pts, _ in l["lines"] for x, _ in pts]
        ys = [y for pts, _ in l["lines"] for _, y in pts]
        print(f'Layer: {l["name"]:<22} {l["colour"]}  set to {does[l["tool"]]:<9} '
              f'{max(xs) - min(xs):.1f} x {max(ys) - min(ys):.1f} mm, {len(l["lines"])} line(s)')
    for p in problems:
        print("PROBLEM:", p)
    for p in warnings:
        print("Worth knowing:", p)
    print("RESULT: fix the problems first" if problems else "RESULT: ready to upload")
    return not problems


def preview(file, png):
    """Drawn from the finished SVG, so it shows what Design Space will be given."""
    w, h, layers, _ = read_svg(file)
    margin, foot, s = 10, 14, 2 * min(12.0, 1500 / max(w, h))
    size = (int((w + 2 * margin) * s), int((h + 2 * margin + foot) * s))
    img = Image.new("RGB", size, "#e9f0ea")
    draw = ImageDraw.Draw(img)
    for i in range(0, int(max(size) / s) + 1, 10):
        for line in ([(i * s, 0), (i * s, size[1])], [(0, i * s), (size[0], i * s)]):
            draw.line(line, fill="#d3ded5", width=2)
    at = lambda pts: [((x + margin) * s, (y + margin) * s) for x, y in pts]
    for l in sorted(layers, key=lambda l: l["tool"] != "cut"):
        if l["tool"] == "cut":
            shape = affine_transform(polygons([p for p, _ in l["lines"]]), [s, 0, 0, s, margin * s, margin * s])
            mask = Image.new("L", size, 0)
            md = ImageDraw.Draw(mask)
            for poly in sorted(getattr(shape, "geoms", [shape]), key=lambda p: -Polygon(p.exterior).area):
                md.polygon(list(poly.exterior.coords), fill=255)
                for hole in poly.interiors:
                    md.polygon(list(hole.coords), fill=0)
            img.paste(Image.new("RGB", size, "#ffffff"), mask=mask)
        for pts, closed in l["lines"]:
            pts = at(pts + pts[:1] if closed else pts)
            if l["tool"] == "score":
                line = LineString(pts)
                for a in range(0, int(line.length), int(4 * s)):
                    seg = [line.interpolate(min(a + k * s, line.length)).coords[0] for k in (0, 2.5)]
                    draw.line(seg, fill=l["colour"], width=int(0.6 * s))
            else:
                draw.line(pts, fill=l["colour"], width=max(2, int(0.45 * s)), joint="curve")
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", int(size[0] / 38))
    x, y = margin * s, (h + 2 * margin) * s
    draw.text((x, y), f"{w:.0f} x {h:.0f} mm. Each square is 1 cm.", fill="#333333", font=font)
    y += font.size * 1.5
    for tool, does in (("cut", "cut"), ("score", "fold line"), ("pen", "pen")):
        for l in [l for l in layers if l["tool"] == tool]:
            draw.line([(x, y + font.size * 0.6), (x + font.size * 1.6, y + font.size * 0.6)],
                      fill=l["colour"], width=int(font.size / 4))
            label = f'{does}: {l["name"].split("-", 1)[-1].replace("-", " ")}'
            draw.text((x + font.size * 2, y), label, fill="#333333", font=font)
            x += font.size * 2 + draw.textlength(label, font=font) + font.size * 1.5
    img.resize((size[0] // 2, size[1] // 2), Image.LANCZOS).save(png)


def main(args):
    if args[:1] == ["fonts"]:
        word = " ".join(args[1:]).lower()
        families = OrderedDict()
        for family, style in sorted(list_fonts()):
            if word in family.lower():
                families.setdefault(family, []).append(style)
        for family, styles in families.items():
            print(f"{family}: {', '.join(styles)}")
        return 0
    if len(args) == 2 and args[0] == "check":
        return 0 if report(File(args[1])) else 1
    if len(args) == 2 and args[0] == "make":
        source = File(args[1])
        svg = source.with_suffix(".svg")
        write_svg(json.loads(source.read_text()), svg)
        ok = report(svg)
        png = source.with_name(source.stem + "-preview.png")
        preview(svg, png)
        print("Preview:", png)
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (DesignError, FileNotFoundError, KeyError) as e:
        sys.exit(f"Could not do that: {'missing ' + str(e) if isinstance(e, KeyError) else e}")
