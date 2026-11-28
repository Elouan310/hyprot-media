"""Générateur de visuels HYPROT (charte « Performance »).

Usage : python3 render.py spec.json dossier_sortie
spec.json = {"format": "post"|"story", "slides": [ {...}, ... ]}
Types de slide :
  cover : title, subtitle
  slide : num, title, text
  cta   : title, text, button
Dans title, entourer un mot de [[ ]] pour le passer en vert fluo, de {{ }} pour le rouge.
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "polices")
ANTON = os.path.join(FONTS, "Anton_400Regular.ttf")
INTER4 = os.path.join(FONTS, "Inter_400Regular.ttf")
INTER6 = os.path.join(FONTS, "Inter_600SemiBold.ttf")
INTER8 = os.path.join(FONTS, "Inter_800ExtraBold.ttf")

NOIR = "#0A0A0A"
CARBONE = "#161616"
FILET = "#2B2B2B"
BLANC = "#FFFFFF"
GRIS = "#A3A3A3"
VERT = "#B8FF00"
ROUGE = "#FF3B30"

M = 72  # marge
PONCT = re.compile(r"^[?!:;»%]+$")  # ponctuation isolée par une espace (typographie française)
UNITE = re.compile(r"^(g|kg|mg|kcal|kJ|min)[.,;:]?$")  # unité qui ne quitte jamais son nombre


def colle(w):
    """Vrai si le mot ne doit jamais commencer une ligne (« ? », « : », « g », « kcal »…)."""
    return bool(PONCT.match(w) or UNITE.match(w))


def font(path, size):
    return ImageFont.truetype(path, size)


def tokens(text):
    """Découpe un titre en mots colorés : [[vert]], {{rouge}}."""
    out = []
    for part in re.split(r"(\[\[.*?\]\]|\{\{.*?\}\})", text):
        if not part:
            continue
        if part.startswith("[["):
            color, part = VERT, part[2:-2]
        elif part.startswith("{{"):
            color, part = ROUGE, part[2:-2]
        else:
            color = BLANC
        for line_i, line in enumerate(part.split("\n")):
            if line_i:
                out.append(("\n", color))
            for w in line.split(" "):
                if w:
                    out.append((w, color))
    return out


def wrap_title(draw, text, f, max_w):
    lines, cur = [], []
    space = draw.textlength(" ", font=f)
    for w, c in tokens(text):
        if w == "\n":
            lines.append(cur)
            cur = []
            continue
        trial = sum(draw.textlength(x, font=f) for x, _ in cur) + space * len(cur) + draw.textlength(w, font=f)
        if cur and trial > max_w:
            # « ? », « ! », « : »… ne commencent jamais une ligne : le mot d'avant descend avec.
            carry = [cur.pop()] if colle(w) and len(cur) > 1 else []
            lines.append(cur)
            cur = carry
        cur.append((w, c))
    if cur:
        lines.append(cur)
    return lines


def line_extent(f, line):
    """Haut et bas réels des glyphes d'une ligne (accents, cédilles compris)."""
    if not line:
        return None
    boxes = [f.getbbox(w) for w, _ in line]
    return min(b[1] for b in boxes), max(b[3] for b in boxes)


def title_layout(draw, text, f, size, max_w):
    """Position verticale de chaque ligne du titre.

    Interlignage serré (0,98) par défaut ; si une majuscule accentuée (É, È, À…)
    ou une cédille risque de toucher la ligne voisine, on ajoute juste l'espace
    nécessaire pour garder un écart minimal entre les deux lignes.
    """
    lines = wrap_title(draw, text, f, max_w)
    base = int(size * 0.98)
    gap = int(size * 0.10)
    ys = [0]
    for prev, cur in zip(lines, lines[1:]):
        step = base
        e_prev, e_cur = line_extent(f, prev), line_extent(f, cur)
        if e_prev and e_cur:
            step = max(base, e_prev[1] - e_cur[0] + gap)
        ys.append(ys[-1] + step)
    return lines, ys, ys[-1] + base


def draw_title(draw, text, top, max_w, size, max_h, align="left", W=1080):
    """Titre Anton en majuscules ; réduit la taille jusqu'à ce que ça tienne."""
    text = text.upper()
    while size > 40:
        f = font(ANTON, size)
        lines, ys, height = title_layout(draw, text, f, size, max_w)
        if height <= max_h:
            break
        size -= 6
    space = draw.textlength(" ", font=f)
    for line, dy in zip(lines, ys):
        lw = sum(draw.textlength(w, font=f) for w, _ in line) + space * (len(line) - 1)
        x = M if align == "left" else (W - lw) / 2
        for w, c in line:
            draw.text((x, top + dy), w, font=f, fill=c)
            x += draw.textlength(w, font=f) + space
    return top + height


def wrap_text(draw, text, f, max_w):
    """Texte courant. Comme pour les titres, « ? », « ! », « : » et les unités
    (g, kcal…) ne commencent jamais une ligne : le mot d'avant descend avec."""
    lines = []
    for para in text.split("\n"):
        cur = []
        for w in para.split(" "):
            if not w:
                continue
            if cur and draw.textlength(" ".join(cur + [w]), font=f) > max_w:
                carry = [cur.pop()] if colle(w) and len(cur) > 1 else []
                lines.append(" ".join(cur))
                cur = carry
            cur.append(w)
        lines.append(" ".join(cur))
    return lines


def draw_text(draw, text, top, max_w, size, color=BLANC, path=INTER4, align="left", W=1080):
    f = font(path, size)
    y = top
    for line in wrap_text(draw, text, f, max_w):
        x = M if align == "left" else (W - draw.textlength(line, font=f)) / 2
        draw.text((x, y), line, font=f, fill=color)
        y += int(size * 1.35)
    return y


def header(draw, W, idx, total):
    f = font(ANTON, 46)
    draw.text((M, 58), "HY", font=f, fill=BLANC)
    draw.text((M + draw.textlength("HY", font=f), 58), "PROT", font=f, fill=VERT)
    f2 = font(INTER6, 24)
    t = "FORMULE HYROX"
    draw.text((W - M - draw.textlength(t, font=f2), 72), t, font=f2, fill=GRIS)
    draw.rectangle([M, 136, W - M, 137], fill=FILET)


def footer(draw, W, H, idx, total):
    if total <= 1:
        return
    draw.rectangle([M, H - 110, W - M, H - 109], fill=FILET)
    f = font(INTER8, 24)
    t = f"{idx:02d} / {total:02d}"
    draw.text((W - M - draw.textlength(t, font=f), H - 86), t, font=f, fill=GRIS)
    # barre de progression façon chrono
    seg = (W - 2 * M - 220) / total
    for i in range(total):
        x0 = M + i * seg
        draw.rectangle([x0, H - 75, x0 + seg - 8, H - 70], fill=VERT if i < idx else FILET)


def button(draw, text, top, W, align="left"):
    f = font(INTER8, 40)
    t = text.upper() + "  →"
    tw = draw.textlength(t, font=f)
    w, h = tw + 80, 104
    x = M if align == "left" else (W - w) / 2
    draw.rectangle([x, top, x + w, top + h], fill=VERT)
    draw.text((x + 40, top + 27), t, font=f, fill=NOIR)
    return top + h


def content(d, s, top, W, H, idx):
    """Dessine le bloc central à partir de `top` ; renvoie le bas du bloc."""
    kind = s.get("type", "slide")
    max_w = W - 2 * M
    big = H > 1500
    y = top
    if kind == "cover":
        y = draw_title(d, s["title"], y, max_w, 200, 900 if big else 700)
        if s.get("subtitle"):
            y = draw_text(d, s["subtitle"], y + 70, max_w - 40, 46, GRIS, INTER6)
    elif kind == "slide":
        f = font(INTER8, 72)
        d.text((M, y), s.get("num", f"{idx:02d}"), font=f, fill=VERT)
        y = draw_title(d, s["title"], y + 120, max_w, 140, 560 if big else 460)
        if s.get("text"):
            y = draw_text(d, s["text"], y + 60, max_w - 20, 48)
    elif kind == "cta":
        y = draw_title(d, s["title"], y, max_w, 180, 700 if big else 520)
        if s.get("text"):
            y = draw_text(d, s["text"], y + 60, max_w - 40, 46, GRIS, INTER6)
        if s.get("button"):
            y = button(d, s["button"], y + 70, W)
    return y


def render_slide(s, idx, total, W, H):
    img = Image.new("RGB", (W, H), NOIR)
    d = ImageDraw.Draw(img)
    header(d, W, idx, total)
    # mesure à blanc puis centrage vertical entre l'en-tête et le pied
    scratch = ImageDraw.Draw(Image.new("RGB", (W, H)))
    h = content(scratch, s, 0, W, H, idx)
    zone_top, zone_bottom = 170, H - 150
    top = max(zone_top, zone_top + (zone_bottom - zone_top - h) / 2 - 20)
    content(d, s, top, W, H, idx)
    if s.get("ai_note"):
        f = font(INTER4, 20)
        d.text((M, H - 40), "Image générée par IA", font=f, fill=GRIS)
    footer(d, W, H, idx, total)
    return img


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    W, H = (1080, 1920) if spec.get("format") == "story" else (1080, 1350)
    slides = spec["slides"]
    paths = []
    for i, s in enumerate(slides, 1):
        img = render_slide(s, i, len(slides), W, H)
        p = os.path.join(out, f"{spec.get('prefix', 'slide')}-{i:02d}.jpg")
        img.save(p, "JPEG", quality=92, optimize=True)
        paths.append(p)
    print("\n".join(paths))


if __name__ == "__main__":
    main()
