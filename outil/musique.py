"""Musique originale pour les reels HYPROT, générée par calcul (aucun extrait, donc libre de droits).

Usage : python3 outil/musique.py <durée en secondes> <sortie.wav> [graine]
Dans un script : from musique import generer ; audio = generer(duree, graine)  -> tableau (n, 2) à 48 kHz.

Style : électro rythmée de salle de sport (122 à 128 battements par minute), grosse caisse
à chaque temps, claps, charleston, basse en contretemps, nappe qui « pompe » et arpège.
La graine change la tonalité, le tempo et les motifs : deux reels n'ont pas la même musique.
"""
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000


def _filtre(x, kind, f, ordre=2):
    sos = butter(ordre, f, btype=kind, fs=SR, output="sos")
    return sosfilt(sos, x)


def _hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _scie(f, n, detune=0.0, phase=0.0):
    t = np.arange(n) / SR
    ph = (t * f * 2 ** (detune / 1200) + phase) % 1.0
    return 2 * ph - 1


def _place(piste, son, debut, gain=1.0):
    i = int(debut * SR)
    if i >= len(piste):
        return
    j = min(len(piste), i + len(son))
    piste[i:j] += son[: j - i] * gain


def generer(duree, graine=0):
    rng = np.random.default_rng(graine)
    bpm = float(rng.choice([122, 124, 126, 128]))
    temps = 60.0 / bpm
    mesure = 4 * temps
    racine = int(rng.choice([45, 47, 48, 50, 52]))  # La, Si, Do, Ré, Mi (octave grave)
    grilles = [
        [0, -4, 3, -2],   # i  VI  III VII
        [0, 3, -2, -4],   # i  III VII VI
        [0, -4, -2, 0],   # i  VI  VII i
        [0, 5, 3, -2],    # i  iv  III VII
    ]
    grille = grilles[int(rng.integers(len(grilles)))]
    n = int((duree + 0.5) * SR)
    kick = np.zeros(n)
    perc = np.zeros(n)
    basse = np.zeros(n)
    nappe = np.zeros((n, 2))
    arp = np.zeros(n)

    # sons de base
    tk = np.arange(int(0.38 * SR)) / SR
    son_kick = np.sin(2 * np.pi * np.cumsum(46 + 110 * np.exp(-tk * 38)) / SR) * np.exp(-tk * 8.5)
    son_kick[: int(0.004 * SR)] += rng.normal(0, 0.35, int(0.004 * SR))
    tc = np.arange(int(0.22 * SR)) / SR
    bruit = rng.normal(0, 1, len(tc))
    env_clap = sum(np.where(tc >= d, np.exp(-(tc - d) * 70), 0) for d in (0, 0.011, 0.022)) * 0.5
    env_clap += np.where(tc >= 0.03, np.exp(-(tc - 0.03) * 16), 0)
    son_clap = _filtre(bruit, "bandpass", [900, 3200]) * env_clap
    th = np.arange(int(0.06 * SR)) / SR
    son_hat = _filtre(rng.normal(0, 1, len(th)), "highpass", 7500) * np.exp(-th * 75)
    to = np.arange(int(0.25 * SR)) / SR
    son_open = _filtre(rng.normal(0, 1, len(to)), "highpass", 6500) * np.exp(-to * 14)

    nb_mesures = int(np.ceil(duree / mesure)) + 1
    motif_arp = [0, 1, 2, 1, 2, 0, 1, 2] if rng.random() < 0.5 else [0, 2, 1, 2, 0, 2, 1, 2]
    for m in range(nb_mesures):
        t0 = m * mesure
        deg = grille[m % 4]
        r = racine + deg
        accord = [r + 24, r + 24 + 3, r + 24 + 7]  # accord mineur
        if deg in (-4, 3, 5):  # VI, III et iv majeurs ou mineurs selon la grille
            accord = [r + 24, r + 24 + (4 if deg != 5 else 3), r + 24 + 7]
        if deg == -2:
            accord = [r + 24, r + 24 + 4, r + 24 + 7]
        for b in range(4):
            tb = t0 + b * temps
            _place(kick, son_kick, tb)
            if b in (1, 3) and m >= 1:
                _place(perc, son_clap, tb, 0.55)
            _place(perc, son_hat, tb + temps / 2, 0.6)
            _place(perc, son_hat, tb + temps / 4, 0.22)
            _place(perc, son_hat, tb + 3 * temps / 4, 0.22)
            if m % 2 == 1 and b == 3:
                _place(perc, son_open, tb + temps / 2, 0.35)
            # basse en contretemps
            nb = int(temps / 2 * 0.85 * SR)
            tbn = np.arange(nb) / SR
            note = _scie(_hz(r + 12), nb) * np.minimum(1, tbn / 0.004) * (0.55 + 0.45 * np.exp(-tbn * 9))
            _place(basse, note, tb + temps / 2)
        # nappe sur toute la mesure
        nn = int(mesure * SR)
        for k, note in enumerate(accord):
            for c, dt in enumerate((-7, 7)):
                nappe[:, c][int(t0 * SR): int(t0 * SR) + nn] += _scie(_hz(note), nn, dt, k * 0.13)[: max(0, min(nn, n - int(t0 * SR)))] * 0.22
        # arpège en doubles croches dès la 2e mesure
        if m >= 1:
            ns = int(temps / 4 * SR)
            tsn = np.arange(ns) / SR
            for s in range(16):
                note = accord[motif_arp[s % 8]] + 12
                p = np.sign(np.sin(2 * np.pi * _hz(note) * tsn)) * np.exp(-tsn * 22)
                _place(arp, p, t0 + s * temps / 4, 0.24)

    # mise en forme : filtres et « pompe » de la nappe sur la grosse caisse
    basse = _filtre(basse, "lowpass", 520, 4) * 0.42
    arp = _filtre(arp, "lowpass", 3200, 2)
    t = np.arange(n) / SR
    pompe = 1 - 0.75 * np.exp(-((t % temps) * 9))
    ouverture = np.clip(t / (2 * mesure), 0, 1)  # la nappe s'ouvre sur les 2 premières mesures
    for c in range(2):
        lp_bas = _filtre(nappe[:, c], "lowpass", 700, 2)
        lp_haut = _filtre(nappe[:, c], "lowpass", 2600, 2)
        nappe[:, c] = (lp_bas * (1 - ouverture) + lp_haut * ouverture) * pompe
    basse *= 0.35 + 0.65 * (1 - np.exp(-((t % temps) * 14)))
    mono = kick * 0.8 + basse + perc + arp
    mix = np.stack([mono + nappe[:, 0] * 1.2, mono + nappe[:, 1] * 1.2], axis=1)
    mix = np.tanh(mix * 1.1)
    mix = mix[: int(duree * SR)]
    fin = min(len(mix), int(1.2 * SR))
    mix[-fin:] *= np.linspace(1, 0, fin)[:, None]
    debut = int(0.01 * SR)
    mix[:debut] *= np.linspace(0, 1, debut)[:, None]
    return (mix / (np.abs(mix).max() + 1e-9) * 0.89).astype(np.float32)


def ecrire_wav(chemin, audio, sr=SR):
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    if pcm.ndim == 1:
        pcm = pcm[:, None]
    with wave.open(chemin, "wb") as w:
        w.setnchannels(pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    d = float(sys.argv[1])
    g = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    ecrire_wav(sys.argv[2], generer(d, g))
    print(sys.argv[2])
