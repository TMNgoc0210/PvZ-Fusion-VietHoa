"""Add the full Vietnamese alphabet to the PvZ2 display font used by the English patch.

New glyphs are composites of the font's own letters and marks, so the style stays identical.
Marks the font lacks (hook above, dot below, horn, d-bar) are drawn from its own '?', '.', ','
and '-' outlines.
"""
import io
import sys
import unicodedata

import common  # noqa: F401  (sets sys.path)
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

VIETNAMESE = ("aàáảãạăằắẳẵặâầấẩẫậbcdđeèéẻẽẹêềếểễệghiìíỉĩịklmnoòóỏõọôồốổỗộơờớởỡợpqrstuùúủũụưừứửữựvxyỳýỷỹỵ")
VIETNAMESE = VIETNAMESE + VIETNAMESE.upper()

TONE = {"̀": "grave", "́": "acute", "̉": "hookabove", "̃": "tilde", "̣": "dotbelow"}
SHAPE = {"̂": "circumflex", "̆": "breve", "̛": "horn"}


def bounds(font, name):
    glyf = font["glyf"]
    glyph = glyf[name]
    glyph.recalcBounds(glyf)
    if not hasattr(glyph, "xMin"):
        return (0, 0, 0, 0)
    return glyph.xMin, glyph.yMin, glyph.xMax, glyph.yMax


def contours(font, name):
    pen = RecordingPen()
    font["glyf"][name].draw(pen, font["glyf"])
    groups, current = [], []
    for op in pen.value:
        current.append(op)
        if op[0] in ("closePath", "endPath"):
            groups.append(current)
            current = []
    return groups


def simple_glyph(font, ops_groups, matrix):
    pen = TTGlyphPen(font.getGlyphSet())
    tpen = TransformPen(pen, matrix)
    for group in ops_groups:
        for op, args in group:
            getattr(tpen, op)(*args)
    return pen.glyph()


class Builder:
    def __init__(self, data):
        self.font = TTFont(io.BytesIO(data), recalcBBoxes=True)
        self.cmap = self.font.getBestCmap()
        self.order = list(self.font.getGlyphOrder())
        self.added = {}

    def name_of(self, char):
        return self.cmap.get(ord(char))

    def add_glyph(self, name, glyph, advance, lsb=None):
        glyf = self.font["glyf"]
        glyf[name] = glyph
        glyph.recalcBounds(glyf)
        if name not in self.order:
            self.order.append(name)
            self.font.setGlyphOrder(self.order)
        self.font["hmtx"][name] = (advance, getattr(glyph, "xMin", 0) if lsb is None else lsb)

    def map_char(self, char, name):
        for table in self.font["cmap"].tables:
            if table.isUnicode():
                table.cmap[ord(char)] = name
        self.cmap[ord(char)] = name
        self.added[char] = name

    # ---- new marks drawn from the font's own outlines ----
    def make_marks(self):
        f = self.font
        ax0, ay0, ax1, ay1 = bounds(f, "acute")
        # hook above: the upper contour of '?', scaled to the size of the font's marks
        q = contours(f, "question")
        q.sort(key=lambda grp: max(pt[1] for op, args in grp for pt in args if op != "closePath"), reverse=True)
        hook_ops = [q[0]]
        tmp = simple_glyph(f, hook_ops, (1, 0, 0, 1, 0, 0))
        tmp.recalcBounds(f["glyf"])
        scale = 0.30
        height = (tmp.yMax - tmp.yMin) * scale
        dx = (ax0 + ax1) / 2 - (tmp.xMin + tmp.xMax) / 2 * scale
        dy = ay0 - tmp.yMin * scale
        self.add_glyph("hookabove", simple_glyph(f, hook_ops, (scale, 0, 0, scale, dx, dy)), self.font["hmtx"]["acute"][0])
        self.hook_height = height
        # dot below: '.' scaled
        p = contours(f, "period")
        px0, py0, px1, py1 = bounds(f, "period")
        s = 0.80
        cx = (ax0 + ax1) / 2
        self.add_glyph("dotbelow", simple_glyph(f, p, (s, 0, 0, s, cx - (px0 + px1) / 2 * s, -70 - py1 * s)),
                       self.font["hmtx"]["acute"][0])
        # horn: ',' rotated by 180 degrees
        c = contours(f, "comma")
        cx0, cy0, cx1, cy1 = bounds(f, "comma")
        s = 0.80
        # after rotation the bbox is (-cx1*s, -cy1*s) .. (-cx0*s, -cy0*s); place its lower-left at (0, 0)
        self.add_glyph("horn", simple_glyph(f, c, (-s, 0, 0, -s, cx1 * s, cy1 * s)), 0, 0)
        # d bar: '-' made thinner
        h = contours(f, "hyphen")
        hx0, hy0, hx1, hy1 = bounds(f, "hyphen")
        sx, sy = 0.80, 0.55
        self.add_glyph("dbar", simple_glyph(f, h, (sx, 0, 0, sy, -hx0 * sx, -hy0 * sy)), 0, 0)
        # smaller tone marks used next to a circumflex (ấ ầ ẩ), anchored at their lower-left corner
        for mark in ("acute", "grave", "hookabove"):
            mx0, my0, mx1, my1 = bounds(f, mark)
            s = 0.72
            self.add_glyph(mark + ".stack", simple_glyph(f, contours(f, mark), (s, 0, 0, s, -mx0 * s, -my0 * s)), 0, 0)

    # ---- placement helpers ----
    def ref_offset(self, base, mark):
        """Offset of an existing composite (e.g. aacute = a + acute) for this base/mark pair."""
        for char in self.chars_for(base):
            composed = unicodedata.normalize("NFC", char + {"grave": "̀", "acute": "́", "circumflex": "̂",
                                                             "tilde": "̃"}.get(mark, ""))
            name = self.name_of(composed) if len(composed) == 1 else None
            if name and name not in self.added.values():
                glyph = self.font["glyf"][name]
                if glyph.isComposite():
                    for comp in glyph.components:
                        if comp.glyphName == mark:
                            return comp.x, comp.y
        return None

    def chars_for(self, base):
        return [chr(code) for code, name in self.cmap.items() if name == base]

    def centered(self, base, mark, upper):
        bx0, by0, bx1, by1 = bounds(self.font, base)
        mx0, my0, mx1, my1 = bounds(self.font, mark)
        dx = (bx0 + bx1) / 2 - (mx0 + mx1) / 2
        lift = 430 if upper else 10
        return round(dx), lift

    def top_offset(self, base, mark, upper):
        found = self.ref_offset(base, mark)
        if found:
            return found
        # use the base's circumflex/acute reference to keep its optical centre
        for other in ("circumflex", "acute", "grave", "tilde"):
            ref = self.ref_offset(base, other)
            if ref:
                cdx, _ = self.centered(base, other, upper)
                mdx, lift = self.centered(base, mark, upper)
                return round(mdx + (ref[0] - cdx)), ref[1] if other != "tilde" else lift
        return self.centered(base, mark, upper)

    def compose(self, char):
        decomposed = unicodedata.normalize("NFD", char)
        base_char, marks = decomposed[0], decomposed[1:]
        upper = base_char.isupper()
        base_name = self.name_of("ı" if base_char == "i" and any(m in TONE and m != "̣" for m in marks) else base_char)
        if base_char == "i" and not any(m in TONE and m != "̣" for m in marks):
            base_name = self.name_of("i")
        shape = next((SHAPE[m] for m in marks if m in SHAPE), None)
        tone = next((TONE[m] for m in marks if m in TONE), None)
        components = [(base_name, 0, 0)]
        advance = self.font["hmtx"][base_name][0]
        bx0, by0, bx1, by1 = bounds(self.font, base_name)
        top = by1  # current top of ink, used for stacking
        stack_x = None
        if shape in ("circumflex", "breve"):
            dx, dy = self.top_offset(base_name, shape, upper)
            components.append((shape, dx, dy))
            mx0, my0, mx1, my1 = bounds(self.font, shape)
            top = my1 + dy
            stack_x = (mx0 + dx, mx1 + dx, my0 + dy)
        elif shape == "horn":
            hx0, hy0, hx1, hy1 = bounds(self.font, "horn")
            if base_char in "oO":
                ax = bx1 - 150 if upper else bx1 - 130
                ay = (by1 - 170) if upper else (by1 - 150)
            else:  # u / U
                ax = bx1 - 95
                ay = by1 - 120
            components.append(("horn", round(ax), round(ay)))
            advance = max(advance, round(ax + hx1 + 20))
            top = max(top, ay + hy1)
        if tone == "dotbelow":
            mx0, my0, mx1, my1 = bounds(self.font, "dotbelow")
            cx = (bx0 + bx1) / 2
            if base_char in "yY":
                cx = (bx0 + bx1) / 2 + (bx1 - bx0) * (0.10 if base_char == "y" else 0)
            dx = cx - (mx0 + mx1) / 2
            dy = 0 if base_char != "y" else -330
            components.append(("dotbelow", round(dx), dy))
        elif tone:
            mx0, my0, mx1, my1 = bounds(self.font, tone)
            if shape == "circumflex" and tone != "tilde":
                # Vietnamese convention: acute/grave/hook sit to the right of the circumflex
                sx0, sx1, sy0 = stack_x
                small = tone + ".stack"
                wx0, wy0, wx1, wy1 = bounds(self.font, small)
                circ_height = top - sy0
                dx = sx1 - (wx1 - wx0) * 0.30
                dy = sy0 + circ_height * 0.55
                components.append((small, round(dx), round(dy)))
                advance = max(advance, round(dx + wx1 - 140))
            elif shape in ("circumflex", "breve"):
                sx0, sx1, sy0 = stack_x
                dx = (sx0 + sx1) / 2 - (mx0 + mx1) / 2
                dy = top - my0 + 25
                components.append((tone, round(dx), round(dy)))
            else:
                dx, dy = self.top_offset(base_name, tone, upper)
                if tone == "hookabove" and not self.ref_offset(base_name, "hookabove"):
                    ref = self.ref_offset(base_name, "acute") or self.top_offset(base_name, "acute", upper)
                    cdx, _ = self.centered(base_name, "acute", upper)
                    hdx, _ = self.centered(base_name, "hookabove", upper)
                    dx, dy = hdx + (ref[0] - cdx) * 0.5, ref[1]
                if shape == "horn" and base_char in "uU":
                    dx -= 40
                components.append((tone, round(dx), round(dy)))
        pen = TTGlyphPen(self.font.getGlyphSet())
        for name, dx, dy in components:
            pen.addComponent(name, (1, 0, 0, 1, dx, dy))
        glyph_name = "uni%04X" % ord(char)
        self.add_glyph(glyph_name, pen.glyph(), advance, None)
        self.map_char(char, glyph_name)

    def build(self):
        self.make_marks()
        # đ and Đ
        if not self.name_of("đ"):
            dx0, dy0, dx1, dy1 = bounds(self.font, "d")
            bx0, by0, bx1, by1 = bounds(self.font, "dbar")
            stem = dx1 - 115
            pen = TTGlyphPen(self.font.getGlyphSet())
            pen.addComponent("d", (1, 0, 0, 1, 0, 0))
            pen.addComponent("dbar", (1, 0, 0, 1, round(stem - (bx1 - bx0) / 2), 1080))
            advance = max(self.font["hmtx"]["d"][0], round(stem + (bx1 - bx0) / 2 + 10))
            self.add_glyph("dcroat", pen.glyph(), advance)
            self.map_char("đ", "dcroat")
        if not self.name_of("Đ"):
            self.map_char("Đ", self.name_of("Ð"))
        # horned bases first, then everything else
        ordered = sorted(set(VIETNAMESE), key=lambda ch: len(unicodedata.normalize("NFD", ch)))
        for char in ordered:
            if self.name_of(char):
                continue
            self.compose(char)
        # combining marks too, in case text arrives decomposed
        for code, name in ((0x0300, "grave"), (0x0301, "acute"), (0x0303, "tilde"), (0x0309, "hookabove"),
                           (0x0323, "dotbelow")):
            if code not in self.cmap:
                self.map_char(chr(code), name)
        missing = [c for c in VIETNAMESE if ord(c) not in self.cmap]
        if missing:
            raise ValueError(f"Still missing: {''.join(missing)}")
        self.font["maxp"].maxComponentDepth = max(self.font["maxp"].maxComponentDepth, 1)
        out = io.BytesIO()
        self.font.save(out)
        return out.getvalue()


def augment(data):
    return Builder(data).build()


if __name__ == "__main__":
    source, target = sys.argv[1], sys.argv[2]
    with open(source, "rb") as stream:
        result = augment(stream.read())
    with open(target, "wb") as stream:
        stream.write(result)
    check = TTFont(io.BytesIO(result)).getBestCmap()
    print("missing", [c for c in VIETNAMESE if ord(c) not in check])
