"""Générateur de reels HYPROT (vidéo 9:16, 1080×1920, MP4 H.264 + AAC, prêt pour Instagram).

Usage : python3 outil/reel.py spec.json dossier_sortie
Sortie : <prefix>.mp4, <prefix>-couverture.jpg et <prefix>-scene-NN.jpg (une image par scène,
         à ouvrir avec Read pour vérifier chaque texte), plus <prefix>-son.txt (résumé du son).

JAMAIS DE REEL MUET (consigne de GLENAT Elouan du 01/12) : chaque reel a une musique, et une voix off
dès qu'il y a quelque chose à expliquer.

spec.json = {"format": "reel", "prefix": "reel", "musique": "auto", "graine": 0, "voix_vitesse": 0.9,
             "slides": [ {...}, ... ]}
Chaque scène prend une durée "duree" en secondes (facultative : calculée d'après le texte affiché ;
allongée automatiquement si la voix off de la scène est plus longue).
Types de scène :
  cover, slide, cta, photo : mêmes champs que dans render.py (texte fixe à l'écran).
  video : "video" (chemin relatif à la spec : MP4, MOV… ; vidéo d'Elouan déposée dans le Drive),
          "debut" (secondes, défaut 0), "duree" (défaut : jusqu'à la fin), "title" et "text"
          facultatifs (posés sur un voile noir), "position" : "bas" (défaut) | "haut",
          "son" : true pour garder le son du clip (voix d'Elouan, bruit d'ambiance ; jamais une musique).
Toute scène peut avoir "voix" : le texte dit par la voix off (voix de synthèse française Piper
« siwis », licence CC BY 4.0). Écris-le comme on le dit à l'oral, phrases courtes ; chiffres en
toutes lettres si besoin (« 115 grammes »). HYROX, HYPROT, kcal et « g » après un nombre sont
prononcés correctement. Quand un reel a une voix off, écris « Voix de synthèse (Piper, voix SIWIS,
CC BY 4.0). » à la fin de la légende, avant les hashtags.
"musique" : "auto" (défaut) = musique originale générée par outil/musique.py (libre de droits ;
            "graine" change le morceau : prends par exemple le numéro du jour) ;
            ou chemin d'un fichier audio libre de droits déposé par Elouan (relatif à la spec).
            La musique baisse automatiquement sous la voix off et sous le son des clips.
Le texte reste hors des zones couvertes par l'interface Instagram (haut, bas, icônes à droite).
Les métadonnées (dont la position GPS) des vidéos d'origine ne sont pas recopiées.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import resample_poly

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render  # noqa: E402
import musique  # noqa: E402

SR = musique.SR
VOIX = "fr-siwis-medium"
VOIX_URL = "https://github.com/rhasspy/piper/releases/download/v0.0.2/voice-fr-siwis-medium.tar.gz"
VOIX_DIR = os.path.expanduser("~/.cache/hyprot/voix")

W, H, FPS = 1080, 1920, 30
ENC_V = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-profile:v", "high", "-r", str(FPS), "-g", str(FPS * 2)]
ENC_A = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]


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

PRONONCE = [
    (r"\bHYROX\b", "Haïrox"), (r"\bhyrox\b", "haïrox"), (r"\bHYPROT\b", "Haïprot"),
    (r"\bTESTEUR\b", "testeur"), (r"\bkcal\b", "kilocalories"),
    (r"(\d)\s?g\b", r"\1 grammes"), (r"(\d)\s?kg\b", r"\1 kilos"), (r"(\d)\s?km\b", r"\1 kilomètres"),
]


def texte_oral(t):
    for motif, rempl in PRONONCE:
        t = re.sub(motif, rempl, t)
    return t


_voix = None


def charge_voix():
    global _voix
    if _voix is None:
        import logging
        logging.disable(logging.WARNING)  # « Missing phoneme » : normal avec ce modèle (nasales)
        try:
            from piper import PiperVoice
        except ImportError:
            subprocess.run([sys.executable, "-m", "pip", "install", "--break-system-packages", "-q", "piper-tts"], check=True)
            from piper import PiperVoice
        modele = os.path.join(VOIX_DIR, VOIX, f"{VOIX}.onnx")
        if not os.path.exists(modele):
            os.makedirs(os.path.join(VOIX_DIR, VOIX), exist_ok=True)
            subprocess.run(f"curl -sL {VOIX_URL} | tar xz -C {os.path.join(VOIX_DIR, VOIX)}", shell=True, check=True)
        _voix = PiperVoice.load(modele)
    return _voix


def synthese(texte, vitesse):
    """Voix off d'une scène : tableau mono à 48 kHz."""
    v = charge_voix()  # installe piper-tts au premier usage, avant l'import ci-dessous
    from piper import SynthesisConfig
    morceaux = [c for c in v.synthesize(texte_oral(texte), SynthesisConfig(length_scale=vitesse))]
    a = np.concatenate([c.audio_float_array for c in morceaux]).astype(np.float64)
    sr = morceaux[0].sample_rate
    a = resample_poly(a, SR, sr)
    a = a / (np.abs(a).max() + 1e-9) * 0.9
    return a


def lit_audio(path, debut=0.0, duree=None):
    """Son d'un fichier (clip ou musique) en tableau stéréo 48 kHz."""
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(debut)]
    if duree:
        args += ["-t", str(duree)]
    args += ["-i", path, "-vn", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    out = subprocess.run(args, capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def enveloppe(presence, lissage=0.15):
    """Courbe lisse (0 à 1) de présence de la voix, pour baisser la musique dessous."""
    n = max(1, int(lissage * SR))
    noyau = np.ones(n) / n
    return np.clip(np.convolve(presence, noyau, mode="same") * 1.5, 0, 1)


def main():
    spec_path = sys.argv[1]
    spec = json.load(open(spec_path, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(spec_path))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    prefix = spec.get("prefix", "reel")
    scenes = spec["slides"]
    vitesse = float(spec.get("voix_vitesse", 0.9))
    choix_musique = spec.get("musique") or spec.get("audio") or "auto"
    tmp = tempfile.mkdtemp(prefix="reel-")
    segs, durees, voix, clips = [], [], [], []
    try:
        # 1) durées et voix off
        for s in scenes:
            v = synthese(s["voix"], vitesse) if s.get("voix") else None
            if s.get("type") == "video":
                src = os.path.join(base, s["video"])
                d = float(s.get("duree") or (duree_clip(src) - float(s.get("debut", 0))))
            else:
                d = float(s.get("duree") or duree_auto(s))
            if v is not None:
                d = max(d, len(v) / SR + 0.45)
            durees.append(round(d, 2))
            voix.append(v)
        total = sum(durees)
        # 2) images (sans son)
        for i, (s, d) in enumerate(zip(scenes, durees), 1):
            seg = os.path.join(tmp, f"seg-{i:02d}.mp4")
            apercu = os.path.join(out, f"{prefix}-scene-{i:02d}.jpg")
            if s.get("type") == "video":
                src = os.path.join(base, s["video"])
                debut = float(s.get("debut", 0))
                calque = os.path.join(tmp, f"calque-{i:02d}.png")
                calque_texte(s, calque)
                vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                      f"fps={FPS},setsar=1,tpad=stop_mode=clone:stop_duration={d}[v];"
                      f"[v][1:v]overlay=0:0,format=yuv420p[vo]")
                ff("-ss", str(debut), "-i", src, "-i", calque, "-filter_complex", vf, "-map", "[vo]",
                   "-an", "-map_metadata", "-1", "-t", str(d), *ENC_V, seg)
                ff("-ss", str(d / 2), "-i", seg, "-frames:v", "1", "-q:v", "3", apercu)
                if s.get("son") and a_du_son(src):
                    clips.append((sum(durees[: i - 1]), lit_audio(src, debut, d)))
            else:
                img = render.render_slide(s, i, len(scenes), W, H, base, reel=True)
                png = os.path.join(tmp, f"img-{i:02d}.png")
                img.save(png)
                img.save(apercu, "JPEG", quality=90)
                ff("-loop", "1", "-framerate", str(FPS), "-t", str(d), "-i", png,
                   "-vf", f"scale={W}:{H},setsar=1,format=yuv420p", "-an", "-t", str(d), *ENC_V, seg)
            segs.append(seg)
        liste = os.path.join(tmp, "liste.txt")
        with open(liste, "w") as f:
            f.writelines(f"file '{p}'\n" for p in segs)
        video = os.path.join(tmp, "video.mp4")
        ff("-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", video)
        # 3) son : musique + voix off + son des clips
        n = int(total * SR)
        piste_voix = np.zeros((n, 2))
        presence = np.zeros(n)
        t0 = 0.0
        for d, v in zip(durees, voix):
            if v is not None:
                i0 = int((t0 + 0.2) * SR)
                j = min(n, i0 + len(v))
                piste_voix[i0:j] += v[: j - i0, None]
                presence[i0:j] = 1
            t0 += d
        for debut, a in clips:
            i0 = int(debut * SR)
            j = min(n, i0 + len(a))
            piste_voix[i0:j] += a[: j - i0]
            presence[i0:j] = np.maximum(presence[i0:j], 0.8)
        if choix_musique == "auto":
            graine = int(spec.get("graine", 0))
            mus = musique.generer(total, graine).astype(np.float64)
            source = f"musique originale générée (outil/musique.py, graine {graine})"
        else:
            mus = lit_audio(os.path.join(base, choix_musique))
            if len(mus) < n:
                mus = np.tile(mus, (n // max(1, len(mus)) + 1, 1))
            fin = min(n, int(1.2 * SR))
            mus = mus[:n]
            mus[-fin:] *= np.linspace(1, 0, fin)[:, None]
            source = f"fichier {choix_musique}"
        mus = np.pad(mus, ((0, max(0, n - len(mus))), (0, 0)))[:n]
        env = enveloppe(presence)
        gain_mus = 0.55 * (1 - env) + 0.16 * env  # la musique baisse sous la voix
        mix = mus * gain_mus[:, None] + piste_voix
        mix = np.tanh(mix * 1.05)
        mix = mix / (np.abs(mix).max() + 1e-9) * 0.9
        son = os.path.join(tmp, "son.wav")
        musique.ecrire_wav(son, mix.astype(np.float32))
        final = os.path.join(out, f"{prefix}.mp4")
        ff("-i", video, "-i", son, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", *ENC_A, "-shortest",
           "-map_metadata", "-1", "-movflags", "+faststart", final)
        shutil.copy(os.path.join(out, f"{prefix}-scene-01.jpg"), os.path.join(out, f"{prefix}-couverture.jpg"))
        nb_voix = sum(v is not None for v in voix)
        resume = (f"Musique : {source}\n"
                  f"Voix off : {nb_voix} scène(s) sur {len(scenes)}"
                  + (f" (voix de synthèse Piper « siwis », CC BY 4.0)" if nb_voix else "") + "\n"
                  f"Son des clips gardé : {len(clips)} scène(s)\n")
        with open(os.path.join(out, f"{prefix}-son.txt"), "w", encoding="utf-8") as f:
            f.write(resume)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    taille = os.path.getsize(final) / 1e6
    print(final)
    print(f"durée {total:.1f} s, {taille:.1f} Mo")
    print(resume.strip())
    if not 3 <= total <= 90:
        print("ATTENTION : un reel doit durer entre 3 et 90 secondes.")


if __name__ == "__main__":
    main()
