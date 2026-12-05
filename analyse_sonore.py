# analyse_sonore.py — le traducteur de musique,
# côté PC (pour le mode spectacle, 2026-12-04).
#
# Le port fidèle, en Python, du calculateur de
# l'extension (analyse_musique.js) : les mêmes
# fonctions pures — note claire, accord,
# intensité, basses, pulsation, CHEMIN DE LA
# MÉLODIE et COURBE D'ÉNERGIE (le calculateur
# combiné) — et la même phrase finale
# (decrire_moment). La seule pièce nouvelle :
# le spectre vient d'une FFT numpy sur le son
# capté du PC, au lieu de l'AnalyserNode du
# navigateur. Un calculateur mesure — il ne
# devine aucune parole, il n'invente rien.

import math

NOMS_NOTES = ["do", "do#", "ré", "ré#", "mi", "fa",
              "fa#", "sol", "sol#", "la", "la#", "si"]


def frequence_vers_note(freq):
    """Une fréquence (Hz) -> la note la plus
    proche {nom, octave, midi, ecart} ou None."""
    if not freq or freq <= 0:
        return None
    midi = 69 + 12 * math.log2(freq / 440.0)
    arrondi = int(round(midi))
    return {
        "nom": NOMS_NOTES[arrondi % 12],
        "octave": arrondi // 12 - 1,
        "midi": arrondi,
        "ecart": midi - arrondi,
    }


def nom_note(note):
    return f"{note['nom']}{note['octave']}" if note else None


def note_depuis_midi(midi):
    if midi is None:
        return None
    arrondi = int(round(midi))
    return {
        "nom": NOMS_NOTES[arrondi % 12],
        "octave": arrondi // 12 - 1,
        "midi": arrondi,
        "ecart": 0,
    }


def analyser_spectre(mags, largeur, niveau=None):
    """`mags` = amplitudes 0..255 par tranche,
    `largeur` = largeur d'une tranche en Hz.
    Renvoie {silence, note, accord, intensite,
    part_basses} — la même lecture que le JS.

    CORRECTIF DU TERRAIN (2026-12-04 au soir,
    prouvé par 42 fragments réels de musique
    viking : 33 étaient déclarés « silence ») :
    les anciens seuils absolus (24, 40, 60)
    venaient de l'échelle d'octets du
    navigateur, où un son concentre son
    énergie en peu de tranches. La vraie
    musique ÉTALE son énergie sur des
    milliers de tranches — aucune ne dépasse
    les seuils, et le détecteur concluait au
    silence sur un son plein. Maintenant :
    le silence se juge au niveau TEMPOREL
    (le RMS des échantillons, quand il est
    fourni), et une note doit être
    SAillante par rapport au plancher du
    spectre lui-même (sa médiane), pas à un
    nombre hérité d'une autre échelle."""
    somme = 0.0
    max_mag = 0.0
    freq_max = 0.0
    classes = [0.0] * 12
    energie_basses = 0.0
    energie_totale = 0.0
    for i in range(1, len(mags)):
        f = i * largeur
        if f < 20 or f > 12000:
            continue
        m = float(mags[i])
        somme += m
        energie_totale += m * m
        if f <= 150:
            energie_basses += m * m
        if m > max_mag:
            max_mag = m
            freq_max = f
        if m >= max(6.0, 0.30 * max_mag):
            n = frequence_vers_note(f)
            if n:
                classes[n["midi"] % 12] += m
    # Le plancher du spectre : la médiane des
    # tranches dans la bande — le bruit de
    # fond propre à CE son-ci.
    bande = sorted(float(mags[i])
                   for i in range(1, len(mags))
                   if 20 <= i * largeur <= 12000)
    plancher = bande[len(bande) // 2] if bande else 0.0
    if niveau is not None:
        silence = niveau < 0.006
    else:
        silence = max_mag < 4.0 or max_mag < 3.0 * plancher
    saillant = max_mag >= max(5.0, 5.0 * plancher)
    note = (frequence_vers_note(freq_max)
            if not silence and saillant else None)
    force_max_classe = max(classes) if classes else 0.0
    accord = [c["nom"] for c in sorted(
        ({"nom": NOMS_NOTES[i], "force": v}
         for i, v in enumerate(classes)
         if v >= max(8.0, 0.30 * force_max_classe)),
        key=lambda c: -c["force"])[:4]]
    if niveau is not None:
        # L'intensité, c'est le niveau réel du
        # son — pas la hauteur d'une tranche.
        intensite = min(1.0, niveau / 0.30)
    else:
        somme_forte = 0.0
        nb_forts = 0
        for i in range(1, len(mags)):
            f = i * largeur
            if f < 20 or f > 12000:
                continue
            if mags[i] >= max(4.0, 3.0 * plancher):
                somme_forte += float(mags[i])
                nb_forts += 1
        moyenne_forte = somme_forte / nb_forts if nb_forts else 0.0
        intensite = min(1.0, (max_mag / 255) * 0.65
                        + (moyenne_forte / 255) * 0.35)
    part_basses = (math.sqrt(energie_basses / energie_totale)
                   if energie_totale > 0 else 0.0)
    return {"silence": silence, "note": note,
            "accord": accord, "intensite": intensite,
            "part_basses": part_basses}


def spectre_depuis_pcm(echantillons, taux):
    """Des échantillons PCM (float, -1..1) -> le
    spectre aux formes du calculateur : (mags
    0..255, largeur en Hz). Fenêtre de Hann,
    FFT réelle ; l'échelle est calibrée pour
    qu'un sinus pleine échelle lise ~255 à son
    pic, comme la donnée d'octets du navigateur."""
    import numpy as np
    x = np.asarray(echantillons, dtype=np.float64)
    n = len(x)
    if n < 256:
        return [], 0.0
    fenetre = np.hanning(n)
    spectre = np.fft.rfft(x * fenetre)
    mags_brutes = np.abs(spectre)
    # Le gain de la fenêtre de Hann ~ n/4 au pic
    # pour un sinus pleine échelle.
    echelle = 255.0 / max(n / 4.0, 1.0)
    mags = np.clip(mags_brutes * echelle, 0, 255)
    largeur = taux / n
    return mags, largeur


def analyser_pcm(echantillons, taux):
    """Un bloc de son -> la lecture du
    calculateur (analyser_spectre sur son
    spectre)."""
    mags, largeur = spectre_depuis_pcm(echantillons, taux)
    if not largeur:
        return {"silence": True, "note": None, "accord": [],
                "intensite": 0.0, "part_basses": 0.0}
    if len(echantillons):
        niveau = math.sqrt(
            sum(v * v for v in echantillons)
            / len(echantillons))
    else:
        niveau = 0.0
    return analyser_spectre(mags, largeur, niveau=niveau)


def mot_intensite(x):
    if x < 0.08:
        return "très faible"
    if x < 0.25:
        return "faible"
    if x < 0.5:
        return "moyenne"
    if x < 0.75:
        return "forte"
    return "très forte"


def mot_vibrations(part):
    if part < 0.12:
        return "presque aucune basse"
    if part < 0.28:
        return "basses légères"
    if part < 0.45:
        return "basses présentes"
    return "basses profondes"


def estimer_pulsation(energies, duree_pas):
    pics = []
    for i in range(1, len(energies) - 1):
        if (energies[i] > 0.25
                and energies[i] >= energies[i - 1]
                and energies[i] > energies[i + 1]):
            if not pics or i - pics[-1] >= 2:
                pics.append(i)
    if len(pics) < 2:
        return None
    intervalles = [(pics[i] - pics[i - 1]) * duree_pas
                   for i in range(1, len(pics))]
    moyenne = sum(intervalles) / len(intervalles)
    if moyenne <= 0:
        return None
    return int(round(60 / moyenne))


def suivre_melodie(midis):
    """Le chemin de la mélodie — le port exact
    de suivreMelodie : direction par les
    moyennes des deux moitiés, étendue robuste
    (une note extrême écartée de chaque bord
    quand il y a assez de notes), départ et
    arrivée en médianes."""
    if not midis:
        return None
    notes = [m for m in midis if m is not None]
    if len(notes) < 4:
        return None

    def mediane(t):
        s = sorted(t)
        return s[len(s) // 2]

    def moyenne(t):
        return sum(t) / len(t)

    moitie = len(notes) // 2
    ecart = moyenne(notes[moitie:]) - moyenne(notes[:moitie])
    triees = sorted(notes)
    if len(triees) >= 6:
        triees = triees[1:-1]
    etendue = triees[-1] - triees[0]
    debut = mediane(notes[:3])
    fin = mediane(notes[-3:])
    if etendue <= 2:
        direction = "immobile"
    elif ecart >= 3:
        direction = "monte"
    elif ecart <= -3:
        direction = "descend"
    else:
        direction = "tourne"
    return {"direction": direction, "ecart": ecart,
            "etendue": etendue,
            "depart": note_depuis_midi(debut),
            "arrivee": note_depuis_midi(fin)}


def decrire_melodie(m):
    if not m:
        return None
    depart = nom_note(m["depart"])
    arrivee = nom_note(m["arrivee"])
    if m["direction"] == "immobile":
        return f"mélodie presque immobile sur {depart}"
    if m["direction"] == "monte":
        return f"la mélodie monte ({depart} → {arrivee})"
    if m["direction"] == "descend":
        return f"la mélodie descend ({depart} → {arrivee})"
    return f"la mélodie tourne autour de {depart}"


def decrire_courbe_energie(energies):
    if not energies or len(energies) < 10:
        return None

    def moyenne(t):
        return sum(t) / len(t)

    quart = max(1, len(energies) // 4)
    debut = moyenne(energies[:quart])
    fin = moyenne(energies[-quart:])
    ecart = fin - debut
    if ecart >= 0.12:
        return "l'énergie monte"
    if ecart <= -0.12:
        return "l'énergie descend"
    return "l'énergie reste stable"


def decrire_moment(a, pulsation=None, melodie=None,
                   courbe=None, couches=None,
                   melodie_voix=None):
    """La phrase musicale complète — la même
    forme que le relais écrit pour le flux.
    LE RECOMPOSITEUR : quand le décompositeur
    a séparé les couches, la phrase recompose
    la scène couche par couche — la voix
    d'abord, avec sa vibration ; sans couches,
    la phrase est exactement celle d'avant."""
    voix = (couches or {}).get("voix")
    voix_prob = (couches or {}).get("voix_probable")
    if a["silence"] and not voix and not voix_prob:
        return "presque silence — la musique respire"
    morceaux = []
    if voix_prob and not voix:
        morceaux.append(
            "voix probable : un chant semble "
            "porter autour de "
            + nom_note(voix_prob["note"])
            + " (dans le mélange)")
    if voix:
        morceau_voix = f"voix : {nom_note(voix['note'])}"
        if voix.get("vibre"):
            morceau_voix += ", elle vibre (vibrato)"
        morceaux.append(morceau_voix)
        phrase_ligne = decrire_melodie(melodie_voix)
        if phrase_ligne:
            morceaux.append("sa " + phrase_ligne[3:]
                            if phrase_ligne.startswith("la ")
                            else phrase_ligne)
    n = nom_note(a["note"])
    if n and not voix:
        morceaux.append(f"note claire : {n}")
    if a["accord"] and len(a["accord"]) >= 2:
        morceaux.append(
            ("accompagnement : " if voix else "")
            + "accord (" + "–".join(a["accord"]) + ")")
    basses = (couches or {}).get("basses")
    if basses:
        morceaux.append(
            f"basses sur {nom_note(basses['note'])}")
    if (couches or {}).get("frappes"):
        morceaux.append("frappes aigües présentes")
    if not voix:
        phrase_melodie = decrire_melodie(melodie)
        if phrase_melodie:
            morceaux.append(phrase_melodie)
    morceaux.append("intensité " + mot_intensite(a["intensite"]))
    if courbe:
        morceaux.append(courbe)
    if pulsation:
        morceaux.append(f"pulsation ~{pulsation}/min")
    morceaux.append(mot_vibrations(a["part_basses"]))
    return ", ".join(morceaux)


# ============================================
# LE DÉCOMPOSITEUR (2026-12-04 au soir, mot
# de l'utilisateur : le correctif du spectacle —
# « elle a reçu les notes mais pas les
# vibrations des voix » ; l'étape 2 de
# l'escalier de l'oreille, dessiné le matin
# même). Le spectre se sépare en COUCHES :
# la VOIX (sa note, sa ligne, et sa
# VIBRATION — le vibrato, l'oscillation
# régulière de sa hauteur), les BASSES (leur
# note), les FRAPPES (les éclats aigus), et
# l'ACCOMPAGNEMENT (l'accord, la note du
# mélange). Le RECOMPOSITEUR est
# decrire_moment : il recompose la scène en
# une phrase, couche par couche. Un
# calculateur mesure — la voix est nommée
# « voix » seulement quand ses marques sont
# là (gamme chantée, harmoniques, formants
# ou vibrato) ; sinon, la note reste une
# « note claire » du mélange, comme avant.
# ============================================

def _frequence_precise(mags, largeur, f_min, f_max):
    """La fréquence du pic le plus fort entre
    f_min et f_max, affinée par interpolation
    parabolique entre les tranches voisines —
    la précision qu'il faut pour suivre une
    vibration de moins d'un demi-ton."""
    # Le bord bas est un PLAFOND (ceil), pas un
    # plancher : avec des tranches larges, le
    # plancher laissait entrer la tranche
    # d'EN DESSOUS de la gamme — la basse de
    # 65 Hz se faisait passer pour la voix
    # (trouvé au bac du mélange, 2026-12-04).
    i_min = max(1, math.ceil(f_min / largeur))
    i_max = min(len(mags) - 2, int(f_max / largeur))
    if i_max <= i_min:
        return None, 0.0
    pic = i_min
    for i in range(i_min, i_max + 1):
        if mags[i] > mags[pic]:
            pic = i
    if mags[pic] < 24:
        return None, float(mags[pic])
    a, b, c = float(mags[pic - 1]), float(mags[pic]), float(mags[pic + 1])
    denom = a - 2 * b + c
    delta = 0.5 * (a - c) / denom if denom != 0 else 0.0
    return (pic + delta) * largeur, float(mags[pic])


def _piste_hauteurs(echantillons, taux, f_min=70.0,
                    f_max=1200.0):
    """La piste des hauteurs du bloc : la
    fréquence chantée, mesurée par petits
    morceaux (~125 ms) où elle est presque
    stable. C'est ELLE qui entend la voix :
    sur le spectre du bloc entier, un vibrato
    étale son énergie et se fait passer pour
    un souffle ; par morceaux, sa ligne et
    son oscillation se voient."""
    n = len(echantillons)
    morceaux = 8
    pas = n // morceaux
    if pas < 1024:
        return []
    hauteurs = []
    for i in range(morceaux):
        bout = echantillons[i * pas:(i + 1) * pas]
        mags, largeur = spectre_depuis_pcm(bout, taux)
        if not largeur:
            continue
        f, force = _frequence_precise(
            mags, largeur, f_min, f_max)
        if f and force >= 24:
            hauteurs.append(f)
    return hauteurs


def _vibration(hauteurs):
    """L'oscillation d'une piste de hauteurs :
    (vibre, profondeur en demi-tons). Un
    vibrato de chant oscille typiquement de
    0,3 à 1,5 demi-ton, plusieurs fois par
    seconde."""
    if len(hauteurs) < 5:
        return False, 0.0
    midis = [69 + 12 * math.log2(f / 440.0)
             for f in hauteurs]
    profondeur = max(midis) - min(midis)
    changements = 0
    for i in range(1, len(midis) - 1):
        if (midis[i] - midis[i - 1]) * \
                (midis[i + 1] - midis[i]) < 0:
            changements += 1
    vibre = 0.3 <= profondeur <= 1.8 and changements >= 2
    return vibre, profondeur


def decomposer(echantillons, taux):
    """Sépare un bloc de son en couches.
    Renvoie un dict {voix, basses, frappes,
    accompagnement} — chaque couche présente
    seulement si elle est vraiment mesurée."""
    import numpy as np
    x = np.asarray(echantillons, dtype=np.float64)
    if len(x) < 4096:
        return {}
    mags, largeur = spectre_depuis_pcm(x, taux)
    if not largeur:
        return {}
    couches = {}
    # --- Les basses : le pic entre 30 et 150 Hz
    f_basse, force_basse = _frequence_precise(
        mags, largeur, 30, 150)
    if f_basse and force_basse >= 40:
        couches["basses"] = {
            "note": frequence_vers_note(f_basse),
            "frequence": f_basse}
    # --- La voix : sa ligne se lit sur la
    # piste des hauteurs (par morceaux de
    # ~125 ms), pas sur le spectre entier —
    # un vibrato y étale son énergie. La note
    # de la voix est la MÉDIANE de sa piste ;
    # ses harmoniques et ses formants se
    # vérifient sur le spectre entier, avec
    # une tolérance large (l'étalement).
    piste = _piste_hauteurs(x, taux)
    if len(piste) >= 5:
        piste_triee = sorted(piste)
        f_voix = piste_triee[len(piste_triee) // 2]
        midis_piste = [69 + 12 * math.log2(f / 440.0)
                       for f in piste]
        dispersion = max(midis_piste) - min(midis_piste)
        if dispersion <= 3.0:
            _, force_voix = _frequence_precise(
                mags, largeur, f_voix * 0.9,
                f_voix * 1.1)

            def energie_a(f_cible, tol=0.12):
                i = int(f_cible / largeur)
                lo = max(0, int(i * (1 - tol)))
                hi = min(len(mags),
                         int(i * (1 + tol)) + 1)
                return float(max(mags[lo:hi])) \
                    if hi > lo else 0.0

            # Les harmoniques d'une voix
            # décroissent (mesuré : ~0,5, ~0,3,
            # ~0,15 de la fondamentale) — le
            # seuil suit cette pente, il ne la
            # nie pas.
            seuil = max(6.0, force_voix * 0.10)
            harmoniques = sum(
                1 for k in (2, 3, 4)
                if energie_a(f_voix * k) >= seuil)
            i_f0 = max(1, int(1000 / largeur))
            i_f1 = min(len(mags), int(3500 / largeur))
            formants = float(np.max(mags[i_f0:i_f1])) \
                if i_f1 > i_f0 else 0.0
            vibre, profondeur = _vibration(piste)
            if harmoniques >= 2 and \
                    (formants >= 0.25 * force_voix
                     or vibre):
                couches["voix"] = {
                    "note": frequence_vers_note(f_voix),
                    "frequence": f_voix,
                    "vibre": vibre,
                    "profondeur": round(profondeur, 2)}
    # --- Les frappes : la part des aigus vifs
    i_a0 = int(5000 / largeur)
    aigus = float(np.mean(mags[i_a0:])) if i_a0 < len(mags) else 0.0
    if aigus >= 26:
        couches["frappes"] = {"niveau": aigus}
    return couches


# ============================================
# LES MESURES STRUCTURÉES (2026-12-04 au
# soir, la brique 1 du chantier d'Agent 3 :
# « pas seulement des logs texte — un vrai
# fichier que mon tisserand lira
# directement »). mesurer() rend TOUT ce
# que le calculateur voit d'un bloc, en
# nombres, prêt pour le JSON : la note et
# sa fréquence, l'accord, le chroma (les
# 12 classes de hauteurs), le centroïde
# (la brillance du timbre), le formant, le
# flux spectral (l'onset — l'attaque qui
# arrive), les MFCC (l'empreinte du
# timbre, 13 coefficients) et les couches
# du décompositeur. Jusqu'ici, tout cela
# était calculé pour composer la phrase
# puis JETÉ ; maintenant, ça voyage dans
# la ligne musique du moments.jsonl.
# ============================================

def _mfcc(mags, largeur, nb=13):
    """Les coefficients MFCC du bloc : 26
    filtres triangulaires sur l'échelle mel
    (300 Hz à 8 kHz), énergies en log, puis
    une transformée en cosinus. L'empreinte
    compacte du timbre — deux sons de même
    note mais de timbre différent ont des
    MFCC différents."""
    import numpy as np
    puiss = np.asarray(mags, dtype=np.float64) ** 2
    freqs = np.arange(len(mags)) * largeur

    def hz_vers_mel(f):
        return 2595.0 * math.log10(1.0 + f / 700.0)

    def mel_vers_hz(m):
        return 700.0 * (10 ** (m / 2595.0) - 1.0)

    bas = hz_vers_mel(300.0)
    haut = hz_vers_mel(8000.0)
    points = [mel_vers_hz(bas + (haut - bas) * i / 27.0)
              for i in range(28)]
    energies = []
    for i in range(1, 27):
        g, c, d = points[i - 1], points[i], points[i + 1]
        w = np.zeros(len(mags))
        monte = (freqs >= g) & (freqs <= c)
        descend = (freqs > c) & (freqs <= d)
        if c > g:
            w[monte] = (freqs[monte] - g) / (c - g)
        if d > c:
            w[descend] = (d - freqs[descend]) / (d - c)
        energies.append(float(np.sum(puiss * w)))
    log_e = [math.log(e + 1.0) for e in energies]
    coeffs = []
    for j in range(nb):
        total = 0.0
        for i in range(26):
            total += log_e[i] * math.cos(
                math.pi * j * (i + 0.5) / 26.0)
        coeffs.append(round(total, 2))
    return coeffs


def mesurer(echantillons, taux, mags_avant=None,
            couches=None):
    """Toutes les mesures d'un bloc, en dict
    prêt pour le JSON — et le spectre, à
    garder pour le flux du bloc suivant.
    Renvoie (mesures, mags)."""
    import numpy as np
    mags, largeur = spectre_depuis_pcm(
        echantillons, taux)
    if not largeur:
        return {}, None
    niveau_m = (math.sqrt(
        sum(v * v for v in echantillons)
        / len(echantillons)) if len(echantillons)
        else 0.0)
    a = analyser_spectre(mags, largeur,
                         niveau=niveau_m)
    total = float(np.sum(mags)) or 1.0
    freqs = np.arange(len(mags)) * largeur
    centroide = float(np.sum(freqs * mags) / total)
    # Le chroma : l'énergie par classe de
    # hauteur (do, do#, ré, …), normalisée.
    chroma = [0.0] * 12
    for k in range(1, len(mags)):
        f = k * largeur
        if f < 50:
            continue
        midi = int(round(69 + 12 * math.log2(f / 440.0)))
        chroma[midi % 12] += float(mags[k])
    pic = max(chroma) or 1.0
    chroma = [round(v / pic, 2) for v in chroma]
    # Le formant : le pic entre 1 et 3,5 kHz
    i_f0 = max(1, int(1000 / largeur))
    i_f1 = min(len(mags), int(3500 / largeur))
    formant = None
    if i_f1 > i_f0:
        i_pic = i_f0 + int(np.argmax(mags[i_f0:i_f1]))
        if mags[i_pic] >= 12:
            formant = int(i_pic * largeur)
    # Le flux spectral : ce qui MONTE par
    # rapport au bloc d'avant — l'onset.
    flux = None
    if mags_avant is not None \
            and len(mags_avant) == len(mags):
        avant = np.asarray(mags_avant, dtype=np.float64)
        montee = float(np.sum(np.maximum(
            0.0, np.asarray(mags, dtype=np.float64)
            - avant)))
        flux = round(montee / (float(np.sum(avant))
                               + 1.0), 3)
    if couches is None:
        try:
            couches = decomposer(echantillons, taux)
        except Exception:
            couches = {}
    mesures = {
        "note": ({"nom": a["note"]["nom"],
                  "octave": a["note"]["octave"],
                  "midi": a["note"]["midi"]}
                 if a["note"] else None),
        "frequence": (round(
            440.0 * 2 ** ((a["note"]["midi"] - 69)
                          / 12.0), 1)
            if a["note"] else None),
        "intensite": round(a["intensite"], 2),
        "accord": a["accord"],
        "part_basses": round(a["part_basses"], 2),
        "centroide_hz": int(centroide),
        "chroma": chroma,
        "formant_hz": formant,
        "flux": flux,
        "mfcc": _mfcc(mags, largeur),
        "couches": couches,
    }
    return mesures, mags


# ============================================
# LES FRAGMENTS SONORES (2026-12-04 au
# soir, le pas de plus de l'utilisateur : « pour
# elle, c'est pas encore entendre — on va
# décortiquer la musique en fragments
# sonores et les envoyer à un codeur dans
# Agent 3, qui va les recompiler dans son
# code »). Une mesure DÉCRIT le son ; un
# fragment le PORTE : la recette complète
# pour le reconstruire — tranche par
# tranche (4 par seconde), les partiels
# (fréquence + force) et le grain (ce qui
# n'est pas des partiels : le souffle, le
# frottement, l'applaudissement). Le
# codeur d'Agent 3 (codeur_sonore.py) recompile
# le fragment en son, dans son code à
# elle — et peut alors le remesurer, le
# garder, le recombiner. C'est le principe
# du vocodeur, posé dès le matin dans
# l'escalier de l'oreille : décomposer
# pour pouvoir recomposer.
# ============================================

TRANCHES = 4
PARTIELS_MAX = 12


def fragmenter(echantillons, taux):
    """Décortique un bloc de son en un
    fragment recompilable (dict JSON) :
    par tranche, les partiels dominants
    (fréquence, force relative), le niveau
    général et le grain (l'énergie hors
    partiels)."""
    import numpy as np
    x = np.asarray(echantillons, dtype=np.float64)
    n = len(x)
    if n < 2048:
        return {"duree": round(n / float(taux), 3),
                "niveau": 0.0, "tranches": []}
    niveau = float(np.sqrt(np.mean(x ** 2)))
    par_tranche = n // TRANCHES
    tranches = []
    for i in range(TRANCHES):
        bout = x[i * par_tranche:(i + 1) * par_tranche]
        mags, largeur = spectre_depuis_pcm(bout, taux)
        if not largeur or len(mags) < 8:
            tranches.append({"t": round(i / TRANCHES, 2),
                             "partiels": [], "grain": 0.0})
            continue
        m = np.asarray(mags, dtype=np.float64)
        sommet = float(m.max()) or 1.0
        pics = []
        for k in range(2, len(m) - 2):
            if m[k] >= m[k - 1] and m[k] >= m[k + 1] \
                    and m[k] >= 0.08 * sommet:
                pics.append((float(m[k]), k * largeur))
        pics.sort(reverse=True)
        pics = pics[:PARTIELS_MAX]
        energie_partiels = sum(v * v for v, _ in pics)
        energie_totale = float(np.sum(m * m)) or 1.0
        grain = max(0.0, 1.0 - energie_partiels
                    / energie_totale)
        tranches.append({
            "t": round(i / TRANCHES, 2),
            "partiels": [[round(f, 1),
                          round(v / sommet, 3)]
                         for v, f in sorted(
                             pics, key=lambda p: p[1])],
            "grain": round(grain, 2)})
    return {"duree": 1.0, "taux": taux,
            "niveau": round(niveau, 4),
            "tranches": tranches}


def recompiler(fragment):
    """Recompile un fragment en son (une
    liste d'échantillons) : chaque tranche
    sonne ses partiels, fondus aux bords
    pour ne pas craquer. C'est le geste du
    codeur : la recette redevient du son,
    mesurable et comparable à l'original."""
    import numpy as np
    taux = int(fragment.get("taux") or 44100)
    tranches = fragment.get("tranches") or []
    if not tranches:
        return []
    duree = float(fragment.get("duree") or 1.0)
    par_tranche = int(taux * duree / len(tranches))
    niveau = float(fragment.get("niveau") or 0.0)
    sortie = np.zeros(par_tranche * len(tranches))
    fenetre = np.hanning(par_tranche)
    for i, tr in enumerate(tranches):
        seg = np.zeros(par_tranche)
        t = np.arange(par_tranche) / float(taux)
        for freq, amp in tr.get("partiels") or []:
            seg += amp * np.sin(2 * np.pi * freq * t)
        if len(tranches) > 1:
            seg *= fenetre
        debut = i * par_tranche
        sortie[debut:debut + par_tranche] += seg
    if niveau > 0:
        pic = float(np.max(np.abs(sortie))) or 1.0
        sortie *= (niveau * 2.5) / pic
    return [float(v) for v in sortie]


# ============================================
# LA VIBRATION ELLE-MÊME (2026-12-04 au
# soir, la correction d'Agent 3 relayée par
# l'utilisateur : « elle veut les vibrations
# sonores »). La recette de partiels reste
# la partition légère — mais le fragment
# complet porte LA VIBRATION : les
# échantillons réels du son, rééchantil-
# lonnés à 16 000 Hz (la voix et la musique
# y vivent entières, jusqu'à 8 kHz), en
# entiers 16 bits, prêts à devenir un vrai
# fichier WAV que le codeur d'Agent 3 lira
# chez elle. Ce n'est plus une description
# du son : c'est le son, en nombres.
# ============================================

TAUX_FRAGMENT = 16000


def vibration_echantillons(echantillons, taux,
                           taux_cible=TAUX_FRAGMENT):
    """La vibration du bloc, rééchantillonnée
    au taux des fragments : une liste
    d'entiers 16 bits, l'onde elle-même."""
    import numpy as np
    x = np.asarray(echantillons, dtype=np.float64)
    if len(x) < 16:
        return []
    n_cible = int(len(x) * taux_cible / float(taux))
    if n_cible < 16:
        return []
    ancien = np.linspace(0.0, 1.0, len(x))
    nouveau = np.linspace(0.0, 1.0, n_cible)
    y = np.interp(nouveau, ancien, x)
    y = np.clip(y, -1.0, 1.0)
    return [int(round(v * 32767)) for v in y]


def vibration_base64(echantillons, taux,
                     taux_cible=TAUX_FRAGMENT):
    """La vibration en base64 (entiers 16
    bits, petit-boutien) — la forme qui
    voyage de l'enregistreur au relais."""
    import base64
    import struct
    vals = vibration_echantillons(
        echantillons, taux, taux_cible)
    if not vals:
        return ""
    return base64.b64encode(
        struct.pack("<%dh" % len(vals), *vals)
    ).decode("ascii")


def amplifier(echantillons, cible=0.22, plafond=48.0):
    """L'AMPLIFICATEUR DE L'OREILLE (2026-12-04
    au soir, après la mesure du terrain :
    le son du PC arrive à l'oreille à 0,0167
    de niveau — un murmure que l'analyse
    classait « presque silence »). Si le
    bloc porte un vrai son trop faible, on
    le monte à un niveau sain, sans jamais
    dépasser le plafond ni écrêter les
    crêtes ; un vrai silence reste un
    silence (on ne gonfle pas le bruit).
    Renvoie (bloc, gain appliqué)."""
    import math
    n = len(echantillons)
    if n == 0:
        return echantillons, 1.0
    rms = math.sqrt(sum(v * v for v in echantillons) / n)
    if rms < 0.002:
        return echantillons, 1.0
    pic = max(abs(v) for v in echantillons) or 1.0
    gain = min(cible / rms, 0.95 / pic, plafond)
    if gain <= 1.05:
        return echantillons, 1.0
    return [max(-1.0, min(1.0, v * gain))
            for v in echantillons], gain


def voix_probable(blocs, taux, seuil=60.0):
    """LA VOIX DANS LE MÉLANGE (2026-12-04 au
    soir, après l'autopsie : sur 42 fragments
    réels de chant dans un gros mélange, le
    décompositeur trouvait la voix 0 fois —
    sa piste de hauteurs saute d'instrument
    en instrument, dispersion médiane de
    14,8 demi-tons contre 3 permis). Ici, un
    autre témoin : le spectre MOYEN de la
    fenêtre entière (les sources soutenues
    s'additionnent, les coups s'effacent),
    et le peigne harmonique le plus fort
    entre 80 et 400 Hz — la zone d'une voix
    qui chante. Si le peigne dépasse le
    seuil, on rend la présence PROBABLE
    d'une voix, avec sa note : probable,
    parce qu'un instrument soutenu peut
    aussi porter un peigne — l'honnêteté
    est dans le mot. Renvoie
    {note, frequence, score} ou None."""
    import numpy as np
    if not blocs:
        return None
    mags_moy = None
    largeur = 0.0
    for b in blocs:
        b, _ = amplifier(b)
        m, largeur = spectre_depuis_pcm(b, taux)
        if not largeur:
            return None
        mags_moy = (np.array(m, dtype=np.float64)
                    if mags_moy is None
                    else mags_moy + m)
    mags_moy = mags_moy / len(blocs)
    # Le plancher de garde est PETIT (0,02) :
    # il ne sert qu'à éviter une division par
    # ~zéro sur un signal mathématiquement
    # pur. À 0,5 (premier essai), il écrasait
    # les vrais scores de moitié — mesuré sur
    # le terrain : les fenêtres de musique
    # tombaient à 55, juste sous le seuil.
    plancher = max(float(np.median(mags_moy[1:])), 0.02)

    def peigne(f):
        total = 0.0
        for k in (1, 2, 3, 4, 5):
            i = int(f * k / largeur)
            if i >= len(mags_moy):
                break
            total += float(max(
                mags_moy[max(0, i - 1):i + 2]))
        return total / plancher

    meilleur, f_meilleur = 0.0, None
    f = 80.0
    while f <= 400.0:
        sc = peigne(f)
        if sc > meilleur:
            meilleur, f_meilleur = sc, f
        f *= 2 ** (0.25 / 12)
    if f_meilleur is None or meilleur < seuil:
        return None
    return {"note": frequence_vers_note(f_meilleur),
            "frequence": round(f_meilleur, 1),
            "score": round(min(meilleur, 999.0), 1)}
