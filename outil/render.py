"""Générateur de visuels HYPROT (charte « Performance »).

Usage : python3 render.py spec.json dossier_sortie
spec.json = {"format": "post"|"story", "slides": [ {...}, ... ]}
Types de slide :
  cover : title, subtitle
  slide : num, title, text
  cta   : title, text, button
  photo : "photo" (chemin relatif au fichier spec ; JPG, PNG ou HEIC), "title" et "text" facultatifs,
          "cadrage" : "haut" | "centre" (défaut) | "bas" (partie de la photo gardée),
          "position" : "bas" (défaut) | "haut" (place du texte).
          La photo remplit tout le visuel ; un voile noir garde le texte lisible.
          Les données EXIF (dont la position GPS) ne sont pas recopiées dans le JPG final.
  compare : comparatif en colonnes côte à côte. "kicker" (petite ligne verte, facultative),
          "title", "colonnes" : [{"titre": "...", "couleur": "vert"|"rouge"|"gris",
          "items": ["...", ...], "barre": true pour barrer les éléments}, ...] (2 colonnes),
          "note" (petit texte gris, facultatif), "bas" (phrase en Anton, facultative,
          [[ ]] permis), "button" (facultatif), "taille" / "taille_bas" (corps des titres).
Dans title, entourer un mot de [[ ]] pour le passer en vert fluo, de {{ }} pour le rouge.
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont, ImageOps

try:  # photos d'iPhone (.heic) : pip install --break-system-packages pillow-heif
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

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


def report(cur, w, mot):
    """Mots à faire descendre avec w quand w ne peut pas commencer une ligne.
    Remonte toute la chaîne collée : dans « 40 g ? », « g » et « 40 » descendent avec « ? »."""
    carry = []
    if colle(w):
        while len(cur) > 1:
            carry.insert(0, cur.pop())
            if not colle(mot(carry[0])):
                break
    return carry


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
            carry = report(cur, w, lambda t: t[0])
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
                carry = report(cur, w, lambda t: t)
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


def header(draw, W, idx, total, dy=0):
    f = font(ANTON, 46)
    draw.text((M, 58 + dy), "HY", font=f, fill=BLANC)
    draw.text((M + draw.textlength("HY", font=f), 58 + dy), "PROT", font=f, fill=VERT)
    f2 = font(INTER6, 24)
    t = "FORMULE HYROX"
    draw.text((W - M - draw.textlength(t, font=f2), 72 + dy), t, font=f2, fill=GRIS)
    draw.rectangle([M, 136 + dy, W - M, 137 + dy], fill=FILET)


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


def content(d, s, top, W, H, idx, max_w=None):
    """Dessine le bloc central à partir de `top` ; renvoie le bas du bloc."""
    kind = s.get("type", "slide")
    max_w = max_w or W - 2 * M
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
    elif kind == "photo":
        if s.get("title"):
            y = draw_title(d, s["title"], y, max_w, 150, 520 if big else 400)
        if s.get("text"):
            y = draw_text(d, s["text"], y + 40, max_w - 20, 44, BLANC, INTER6)
    elif kind == "compare":
        if s.get("kicker"):
            d.text((M, y), s["kicker"].upper(), font=font(INTER8, 30), fill=VERT)
            y += 62
        y = draw_title(d, s["title"], y, max_w, s.get("taille", 130), 420 if big else 300)
        y = colonnes(d, s["colonnes"], y + 72, max_w)
        if s.get("note"):
            y = draw_text(d, s["note"], y + 26, max_w, 28, GRIS, INTER4)
        if s.get("bas"):
            y = draw_title(d, s["bas"], y + 34, max_w, s.get("taille_bas", 84), 200)
        if s.get("button"):
            y = button(d, s["button"], y + 40, W)
    return y


COULEURS = {"vert": VERT, "rouge": ROUGE, "gris": GRIS, "blanc": BLANC}


def colonnes(d, cols, top, max_w, gap=48):
    """Colonnes côte à côte (type « compare ») : titre coloré, filet, puis une ligne
    par élément. "barre": true = éléments en gris barrés de la couleur de la colonne."""
    n = len(cols)
    cw = (max_w - gap * (n - 1)) / n
    fh, fi = font(INTER8, 32), font(INTER6, 40)
    xb = fi.getbbox("x")
    mid = (xb[1] + xb[3]) / 2  # milieu des minuscules, pour la barre
    bas = top
    for i, c in enumerate(cols):
        x = M + i * (cw + gap)
        coul = COULEURS.get(c.get("couleur", "vert"), VERT)
        d.text((x, top), c["titre"].upper(), font=fh, fill=coul)
        y = top + 52
        d.rectangle([x, y, x + cw, y + 3], fill=coul)
        y += 30
        for it in c["items"]:
            for line in wrap_text(d, it, fi, cw):
                d.text((x, y), line, font=fi, fill=GRIS if c.get("barre") else BLANC)
                if c.get("barre"):
                    lw = d.textlength(line, font=fi)
                    d.rectangle([x - 4, y + mid - 1, x + lw + 4, y + mid + 2], fill=coul)
                y += 50
            y += 4
        bas = max(bas, y)
    return bas


def photo_fond(path, W, H, cadrage="centre"):
    """Ouvre la photo (sens EXIF corrigé) et la recadre pour remplir W×H."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    k = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    x = (img.width - W) // 2
    y = {"haut": 0, "bas": img.height - H}.get(cadrage, (img.height - H) // 2)
    return img.crop((x, y, x + W, y + H))


def voile(img, y0, y1, a, fondu=260):
    """Pose un voile noir d'opacité a (sur 255) entre y0 et y1, qui s'efface
    progressivement sur `fondu` pixels au-dessus et au-dessous."""
    W, H = img.size
    masque = Image.new("L", (W, H), 0)
    dm = ImageDraw.Draw(masque)
    dm.rectangle([0, max(0, y0), W, min(H, y1)], fill=a)
    for i in range(1, fondu + 1):
        v = round(a * (1 - i / fondu) ** 1.6)
        if y0 - i >= 0:
            dm.line([(0, y0 - i), (W, y0 - i)], fill=v)
        if y1 + i < H:
            dm.line([(0, y1 + i), (W, y1 + i)], fill=v)
    return Image.composite(Image.new("RGB", (W, H), NOIR), img, masque)


def render_slide(s, idx, total, W, H, base=".", reel=False):
    """reel=True (vidéo 9:16) : en-tête descendu, pas de pied, et texte gardé hors
    des zones couvertes par l'interface Instagram (haut, bas et icônes à droite)."""
    zone_top, zone_bottom = (300, H - 520) if reel else (170, H - 150)
    dy = 110 if reel else 0
    max_w = W - 2 * M - (70 if reel else 0)
    if reel:
        total = 1  # pas de numéro ni de barre de progression dans une vidéo
    scratch = ImageDraw.Draw(Image.new("RGB", (W, H)))
    if s.get("type") == "photo":
        img = photo_fond(os.path.join(base, s["photo"]), W, H, s.get("cadrage", "centre"))
        img = voile(img, 0, 150 + dy, 190, 180)  # en-tête lisible
        if total > 1:
            img = voile(img, H - 120, H, 200, 140)  # pied lisible
        h = content(scratch, s, 0, W, H, idx, max_w) if (s.get("title") or s.get("text")) else 0
        top = zone_top + 10 if s.get("position") == "haut" else zone_bottom - h - 10
        if h:
            img = voile(img, int(top - 40), int(top + h + 40), 205, 300)
        d = ImageDraw.Draw(img)
        header(d, W, idx, total, dy)
        if h:
            content(d, s, top, W, H, idx, max_w)
        footer(d, W, H, idx, total)
        return img
    img = Image.new("RGB", (W, H), NOIR)
    d = ImageDraw.Draw(img)
    header(d, W, idx, total, dy)
    # mesure à blanc puis centrage vertical entre l'en-tête et le pied
    h = content(scratch, s, 0, W, H, idx, max_w)
    top = max(zone_top, zone_top + (zone_bottom - zone_top - h) / 2 - 20)
    content(d, s, top, W, H, idx, max_w)
    if s.get("ai_note"):
        f = font(INTER4, 20)
        d.text((M, H - 40), "Image générée par IA", font=f, fill=GRIS)
    footer(d, W, H, idx, total)
    return img


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    W, H = (1080, 1920) if spec.get("format") == "story" else (1080, 1350)
    slides = spec["slides"]
    paths = []
    for i, s in enumerate(slides, 1):
        img = render_slide(s, i, len(slides), W, H, base)
        p = os.path.join(out, f"{spec.get('prefix', 'slide')}-{i:02d}.jpg")
        img.save(p, "JPEG", quality=92, optimize=True)
        paths.append(p)
    print("\n".join(paths))


if __name__ == "__main__":
    main()
