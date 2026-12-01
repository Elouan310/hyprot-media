"""Générateur de reels HYPROT (vidéo 9:16, 1080×1920, MP4 H.264 + AAC, prêt pour Instagram).

Usage : python3 outil/reel.py spec.json dossier_sortie
Sortie : <prefix>.mp4 et <prefix>-couverture.jpg (première scène, pour vérifier le rendu avec Read)
         + <prefix>-scene-NN.jpg (une image par scène, pour vérifier chaque texte avec Read).

spec.json = {"format": "reel", "prefix": "reel", "audio": null, "slides": [ {...}, ... ]}
Chaque scène prend une durée "duree" en secondes (facultative : calculée d'après la longueur du texte).
Types de scène :
  cover, slide, cta, photo : mêmes champs que dans render.py (texte fixe à l'écran pendant "duree").
  video : "video" (chemin relatif à la spec : MP4, MOV… ; vidéo d'Elouan déposée dans le Drive),
          "debut" (secondes, défaut 0), "duree" (défaut : jusqu'à la fin), "title" et "text"
          facultatifs (posés sur un voile noir), "position" : "bas" (défaut) | "haut",
          "son" : true pour garder le son du clip (défaut false : silence).
"audio" : null (défaut) = son des clips vidéo gardés avec "son": true, silence ailleurs ;
          sinon chemin d'un fichier audio libre de droits (relatif à la spec) qui remplace tout le son.
Le texte reste hors des zones couvertes par l'interface Instagram (haut, bas, icônes à droite).
Les métadonnées (dont la position GPS) des vidéos d'origine ne sont pas recopiées.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render  # noqa: E402

W, H, FPS = 1080, 1920, 30
ENC_V = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-profile:v", "high", "-r", str(FPS), "-g", str(FPS * 2)]
ENC_A = ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]


def ff(*args):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args]
    subprocess.run(cmd, check=True)


def duree_auto(s):
    mots = len(" ".join(str(s.get(k, "")) for k in ("title", "subtitle", "text", "button")).split())
    return round(min(6.0, max(2.2, 1.6 + mots / 3.2)), 1)


def calque_texte(s, path):
    """Calque PNG transparent : en-tête HYPROT + titre/texte sur voile noir, pour une scène vidéo."""
    s = dict(s, type="photo")  # même mise en page que le texte posé sur une photo
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    scratch = ImageDraw.Draw(Image.new("RGB", (W, H)))
    max_w = W - 2 * render.M - 70
    h = render.content(scratch, s, 0, W, H, 1, max_w) if (s.get("title") or s.get("text")) else 0
    top = 310 if s.get("position") == "haut" else H - 520 - h - 10
    masque = Image.new("L", (W, H), 0)
    dm = ImageDraw.Draw(masque)
    zones = [(0, 260, 170)]
    if h:
        zones.append((int(top - 40), int(top + h + 40), 205))
    for y0, y1, a in zones:
        dm.rectangle([0, max(0, y0), W, min(H, y1)], fill=a)
        for i in range(1, 241):
            v = round(a * (1 - i / 240) ** 1.6)
            for y in (y0 - i, y1 + i):
                if 0 <= y < H:
                    cur = masque.getpixel((0, y))
                    if v > cur:
                        dm.line([(0, y), (W, y)], fill=v)
    noir = Image.new("RGBA", (W, H), (10, 10, 10, 255))
    noir.putalpha(masque)
    img = Image.alpha_composite(img, noir)
    d = ImageDraw.Draw(img)
    render.header(d, W, 1, 1, 110)
    if h:
        render.content(d, s, top, W, H, 1, max_w)
    img.save(path)
    return img


def duree_clip(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def a_du_son(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                          "stream=index", "-of", "csv=p=0", path], capture_output=True, text=True)
    return bool(out.stdout.strip())


def main():
    spec_path = sys.argv[1]
    spec = json.load(open(spec_path, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(spec_path))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    prefix = spec.get("prefix", "reel")
    scenes = spec["slides"]
    tmp = tempfile.mkdtemp(prefix="reel-")
    segs, total = [], 0.0
    try:
        for i, s in enumerate(scenes, 1):
            seg = os.path.join(tmp, f"seg-{i:02d}.mp4")
            apercu = os.path.join(out, f"{prefix}-scene-{i:02d}.jpg")
            if s.get("type") == "video":
                src = os.path.join(base, s["video"])
                debut = float(s.get("debut", 0))
                d = float(s.get("duree") or (duree_clip(src) - debut))
                calque = os.path.join(tmp, f"calque-{i:02d}.png")
                calque_texte(s, calque)
                vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                      f"fps={FPS},setsar=1[v];[v][1:v]overlay=0:0,format=yuv420p[vo]")
                son = s.get("son") and a_du_son(src)
                args = ["-ss", str(debut), "-t", str(d), "-i", src, "-i", calque]
                if not son:
                    args += ["-f", "lavfi", "-t", str(d), "-i", "anullsrc=r=48000:cl=stereo"]
                args += ["-filter_complex", vf, "-map", "[vo]", "-map", "0:a:0" if son else "2:a:0",
                         "-map_metadata", "-1", "-t", str(d), *ENC_V, *ENC_A, seg]
                ff(*args)
                # image d'aperçu : image du milieu du clip avec le calque
                ff("-ss", str(d / 2), "-i", seg, "-frames:v", "1", "-q:v", "3", apercu)
            else:
                d = float(s.get("duree") or duree_auto(s))
                img = render.render_slide(s, i, len(scenes), W, H, base, reel=True)
                png = os.path.join(tmp, f"img-{i:02d}.png")
                img.save(png)
                img.save(apercu, "JPEG", quality=90)
                ff("-loop", "1", "-framerate", str(FPS), "-t", str(d), "-i", png,
                   "-f", "lavfi", "-t", str(d), "-i", "anullsrc=r=48000:cl=stereo",
                   "-vf", f"scale={W}:{H},setsar=1,format=yuv420p", "-map", "0:v", "-map", "1:a",
                   "-t", str(d), *ENC_V, *ENC_A, seg)
            segs.append(seg)
            total += d
        liste = os.path.join(tmp, "liste.txt")
        with open(liste, "w") as f:
            f.writelines(f"file '{p}'\n" for p in segs)
        final = os.path.join(out, f"{prefix}.mp4")
        if spec.get("audio"):
            joint = os.path.join(tmp, "joint.mp4")
            ff("-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", joint)
            audio = os.path.join(base, spec["audio"])
            ff("-i", joint, "-stream_loop", "-1", "-i", audio, "-map", "0:v", "-map", "1:a",
               "-af", f"afade=t=out:st={max(0, total - 1):.2f}:d=1", "-c:v", "copy", *ENC_A,
               "-t", f"{total:.2f}", "-map_metadata", "-1", "-movflags", "+faststart", final)
        else:
            ff("-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", "-map_metadata", "-1",
               "-movflags", "+faststart", final)
        shutil.copy(os.path.join(out, f"{prefix}-scene-01.jpg"), os.path.join(out, f"{prefix}-couverture.jpg"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    taille = os.path.getsize(final) / 1e6
    print(final)
    print(f"durée {total:.1f} s, {taille:.1f} Mo")
    if not 3 <= total <= 90:
        print("ATTENTION : un reel doit durer entre 3 et 90 secondes.")


if __name__ == "__main__":
    main()
