# enregistreur_spectacle.py — l'enregistreur
# d'écran du mode spectacle (dessin de
# l'utilisateur, 2026-12-04).
#
# Il regarde le spectacle À LA PLACE du
# petit, en silence, et envoie tout au
# relais spectacle (relais_spectacle.py) :
#   - L'ŒIL : il photographie l'écran du PC
#     au rythme choisi, par la capture
#     PowerShell de la caméra d'Agent 2
#     (aucune installation, aucun Chrome —
#     n'importe quelle source à l'écran
#     marche : lecteur, navigateur, fichier).
#   - L'OREILLE : il écoute le son qui sort
#     des haut-parleurs (boucle système, par
#     le module soundcard s'il est là) et le
#     traduit en musique par le calculateur
#     (analyse_sonore.py) — les mêmes phrases
#     que le flux : note claire, chemin de
#     la mélodie, courbe d'énergie.
# Les deux bras partent du MÊME instant et
# lisent la MÊME horloge : chaque image et
# chaque phrase portent leur temps dans le
# spectacle, et le relais les marie.
# Pendant l'enregistrement, le petit ne
# reçoit RIEN et ne parle pas — la règle du
# spectacle. Il regardera l'enregistrement
# ensuite, à son rythme.
#
# Lancement (par lancer_spectacle.py) :
#   python enregistreur_spectacle.py "Nom"
# Arrêt : Ctrl+C — le repère de fin est
# noté proprement avant de fermer.

import base64
import warnings as _warnings

# Sur le PC de la maison, soundcard lève son
# avertissement « data discontinuity in
# recording » à presque chaque bloc, MÊME
# quand le canal entend (prouvé par
# tester_oreille.py le 2026-12-04 au soir) :
# c'est le bruit de fond de la librairie,
# pas une panne — on le range pour que les
# vraies lignes (✅ PRÊT, alertes) restent
# visibles. La vraie garde reste l'alerte
# de silence de l'oreille.
_warnings.filterwarnings(
    "ignore", message=".*data discontinuity.*")
import io
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
PORT = 8767
PORT_OEIL = 8768
CADENCE_PHOTO = 2.0        # secondes entre les photos
PAS_MUSIQUE = 2.0          # secondes entre les phrases 🎵
FENETRE_PHRASE = 6         # LA PHRASE ENTIÈRE (idée de
                           # l'utilisateur, 2026-12-04 au soir) :
                           # une phrase de voix dure des
                           # secondes — la juger sur une
                           # tranche de 2 s, c'est la
                           # couper en trois et ne jamais
                           # l'entendre. Chaque phrase 🎵
                           # est donc lue sur les
                           # FENETRE_PHRASE dernières
FRAGMENT_DUREE = 6         # LES FRAGMENTS LONGS (demande
                           # de l'utilisateur, 2026-12-04 au
                           # soir) : les fichiers de
                           # vibration faisaient 1 s —
                           # une note chantée y était
                           # coupée en plein geste. Un
                           # fragment fait maintenant
                           # 6 s, comme une phrase
                           # entière : la voix et le
                           # son y sont entiers, donc
                           # plus clairs à recompilation.
                           # secondes de son.
TAUX_SON = 44100

_arret = threading.Event()
_client = None
_t0 = None
# L'arrêt doux sans clavier : le lanceur écrit
# ce fichier quand l'utilisateur clique le gros
# bouton « Fin du spectacle » (ou ferme la
# petite fenêtre du bouton) — l'enregistreur
# le voit, note le repère de fin et s'arrête
# proprement. Ctrl+C marche toujours aussi.
FICHIER_ARRET = DOSSIER / "arret_spectacle.txt"


def _temps():
    return time.time() - _t0


# --- Le client WebSocket (standard seulement) ---

class ClientWS:
    """Un petit client WebSocket : poignée de
    main, trames texte masquées, rien d'autre."""

    def __init__(self, port):
        self.sock = None
        self.port = port
        self._verrou = threading.Lock()

    def connecter(self, essais=30):
        for i in range(essais):
            try:
                self.sock = socket.create_connection(
                    ("127.0.0.1", self.port), timeout=5)
                cle = base64.b64encode(os.urandom(16)).decode()
                self.sock.sendall((
                    "GET /spectacle HTTP/1.1\r\n"
                    "Host: 127.0.0.1\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Key: {cle}\r\n"
                    "Sec-WebSocket-Version: 13\r\n\r\n"
                ).encode())
                reponse = b""
                while b"\r\n\r\n" not in reponse:
                    morceau = self.sock.recv(4096)
                    if not morceau:
                        raise ConnectionError("relais muet")
                    reponse += morceau
                if b"101" not in reponse.split(b"\r\n", 1)[0]:
                    raise ConnectionError("poignée refusée")
                return True
            except OSError:
                self.sock = None
                if (i + 1) % 5 == 0:
                    # L'attente se DIT (correctif
                    # du 2026-12-04 au soir : un
                    # départ « en retard » de 20 s
                    # sans un mot a coûté le
                    # début d'un spectacle).
                    print("⏳ Le relais ne répond "
                          "pas encore — je "
                          f"réessaie… ({i + 1} s) "
                          "Ne lance pas le "
                          "spectacle tout de "
                          "suite.", flush=True)
                time.sleep(1)
        return False

    def envoyer(self, objet):
        if self.sock is None:
            return False
        data = json.dumps(objet, ensure_ascii=False).encode("utf-8")
        masque = os.urandom(4)
        entete = bytes([0x81])
        n = len(data)
        if n < 126:
            entete += bytes([0x80 | n])
        elif n < 65536:
            entete += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            entete += bytes([0x80 | 127]) + struct.pack(">Q", n)
        charge = bytes(c ^ masque[i % 4] for i, c in enumerate(data))
        with self._verrou:
            try:
                self.sock.sendall(entete + masque + charge)
                return True
            except OSError:
                return False

    def fermer(self):
        try:
            if self.sock:
                self.sock.close()
        except OSError:
            pass
        self.sock = None


# --- L'œil : la capture d'écran du PC ---

def _script_capture(chemin_png):
    """Le petit script PowerShell qui
    photographie tout l'écran — le même que
    la caméra du jeu d'Agent 2."""
    cible = str(chemin_png).replace("'", "''")
    return (
        "Add-Type -AssemblyName System.Drawing; "
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$s = [System.Windows.Forms.SystemInformation]::VirtualScreen; "
        "$bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height; "
        "$g = [System.Drawing.Graphics]::FromImage($bmp); "
        "$g.CopyFromScreen($s.Left, $s.Top, 0, 0, $bmp.Size); "
        f"$bmp.Save('{cible}', "
        "[System.Drawing.Imaging.ImageFormat]::Png); "
        "$g.Dispose(); $bmp.Dispose()"
    )


def capturer_ecran(chemin_png):
    """Une photo d'écran en PNG. Renvoie True
    si l'image existe vraiment."""
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle",
             "Hidden", "-Command", _script_capture(chemin_png)],
            timeout=20, check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
    except Exception as e:
        print(f"⚠ La capture a échoué : {e}", flush=True)
        return False
    return chemin_png.exists() and chemin_png.stat().st_size >= 1000


def _jpeg_depuis_png(chemin_png):
    """Le PNG d'écran -> un JPEG raisonnable
    (largeur max 960, qualité 72) en data-URL.
    Sans Pillow, le PNG voyage tel quel
    (plus lourd, mais l'image passe)."""
    try:
        from PIL import Image
        img = Image.open(chemin_png).convert("RGB")
        if img.width > 960:
            img = img.resize(
                (960, int(img.height * 960 / img.width)))
        tampon = io.BytesIO()
        img.save(tampon, "JPEG", quality=72)
        return ("data:image/jpeg;base64,"
                + base64.b64encode(tampon.getvalue()).decode())
    except Exception:
        return ("data:image/png;base64,"
                + base64.b64encode(
                    chemin_png.read_bytes()).decode())


def bras_oeil():
    tmp = DOSSIER / "partages" / "spectacles" / "_capture.png"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    prochain = time.time()
    while not _arret.is_set():
        retard = prochain - time.time()
        if retard > 0:
            _arret.wait(retard)
            if _arret.is_set():
                break
        prochain = time.time() + CADENCE_PHOTO
        if capturer_ecran(tmp):
            _client.envoyer({
                "type": "image",
                "data": _jpeg_depuis_png(tmp),
                "temps": _temps(),
            })


# --- L'œil VIDÉO : ffmpeg filme à 60 images/seconde,
# le serveur de l'œil interprète en direct (chaîne
# fermée le 2026-12-05, dessin de l'utilisateur) ---

_oeil_video = {"actif": False, "premier_frame": False,
               "objet": None}


def _trouver_ffmpeg():
    """ffmpeg dans la maison d'abord (un simple
    ffmpeg.exe déposé dans le dossier de la maison), sinon
    celui du système."""
    for nom in ("ffmpeg.exe", "ffmpeg"):
        candidat = DOSSIER / nom
        if candidat.exists():
            return str(candidat)
    return shutil.which("ffmpeg")


def _nom_dossier_spectacle(brut):
    """Le même assainissement que le relais,
    pour ranger la vidéo dans LE dossier du
    spectacle."""
    nom = re.sub(r"[^\w\- ]+", "", str(brut or "").strip(),
                 flags=re.UNICODE)
    nom = re.sub(r"\s+", "-", nom).strip("-")
    return nom or "spectacle"


class OeilVideo:
    """Filme l'écran à 60 images/seconde avec
    ffmpeg : la vidéo entière se range dans le
    dossier du spectacle (video.mp4), et chaque
    image, en petit, coule en direct au serveur
    de l'œil (port 8768) qui l'interprète."""

    def __init__(self, nom, source=None):
        self.nom = _nom_dossier_spectacle(nom)
        self.source = source
        self.client = None
        self.proc = None
        self.compteur = 0
        self.chemin_video = (
            DOSSIER / "partages" / "spectacles"
            / self.nom / "video.mp4")

    def demarrer(self):
        ffmpeg = _trouver_ffmpeg()
        if not ffmpeg:
            return False
        self.client = ClientWS(PORT_OEIL)
        if not self.client.connecter(essais=10):
            self.client = None
            return False
        self.chemin_video.parent.mkdir(parents=True,
                                       exist_ok=True)
        (self.chemin_video.parent / "_grandes").mkdir(
            parents=True, exist_ok=True)
        self.client.envoyer({
            "type": "depart", "spectacle": self.nom,
            "video": str(self.chemin_video)})
        if self.source:
            entree = ["-re", "-i", str(self.source)]
        else:
            entree = ["-f", "gdigrab", "-framerate", "60",
                      "-i", "desktop"]
        commande = [ffmpeg, "-v", "error", *entree,
                    "-map", "0:v", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "23",
                    "-pix_fmt", "yuv420p",
                    str(self.chemin_video),
                    "-map", "0:v", "-vf", "scale=160:90",
                    "-f", "image2pipe", "-vcodec", "mjpeg",
                    "-q:v", "6", "-",
                    "-map", "0:v", "-vf",
                    "scale=960:-2,fps=1",
                    "-q:v", "3",
                    str(self.chemin_video.parent
                        / "_grandes" / "g-%05d.jpg")]
        try:
            self.proc = subprocess.Popen(
                commande, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL)
        except Exception:
            return False
        threading.Thread(target=self._lire_images,
                         daemon=True).start()
        return True

    def _lire_images(self):
        tampon = b""
        while not _arret.is_set() and self.proc:
            try:
                morceau = self.proc.stdout.read(65536)
            except Exception:
                break
            if not morceau:
                break
            tampon += morceau
            while True:
                debut = tampon.find(b"\xff\xd8")
                if debut < 0:
                    tampon = b""
                    break
                fin = tampon.find(b"\xff\xd9", debut + 2)
                if fin < 0:
                    tampon = tampon[debut:]
                    break
                image = tampon[debut:fin + 2]
                tampon = tampon[fin + 2:]
                self.compteur += 1
                _oeil_video["premier_frame"] = True
                if self.client:
                    self.client.envoyer({
                        "type": "frame",
                        "data": base64.b64encode(
                            image).decode(),
                        "temps": self.compteur / 60.0})

    def arreter(self):
        if self.proc:
            try:
                self.proc.stdin.write(b"q")
                self.proc.stdin.flush()
                self.proc.wait(timeout=6)
            except Exception:
                try:
                    self.proc.terminate()
                except Exception:
                    pass
            self.proc = None
        if self.client:
            try:
                self.client.envoyer({"type": "fin"})
                time.sleep(0.3)
                self.client.fermer()
            except Exception:
                pass
            self.client = None


def bras_oeil_video(nom):
    """L'œil vidéo d'abord ; sans ffmpeg ou sans
    serveur de l'œil, l'ancien œil (les photos
    aux 2 secondes) prend le relais — un
    spectacle ne meurt jamais pour un œil."""
    oeil = OeilVideo(nom)
    if oeil.demarrer():
        _oeil_video["actif"] = True
        _oeil_video["objet"] = oeil
        print("👁🎥 L'œil vidéo roule : 60 images/seconde "
              "vers le serveur de l'œil, et la vidéo "
              "entière se range dans le dossier du "
              "spectacle.", flush=True)
    else:
        print("👁 Le serveur de l'œil ou ffmpeg ne "
              "répond pas — l'ancien œil prend le "
              "relais (photos aux 2 secondes).",
              flush=True)
        bras_oeil()


# L'état de l'oreille, lu par le départ pour
# dire « PRÊT » seulement quand c'est vrai.
_oreille = {"premier_bloc": False,
            "entendu": False,
            "absente": False,
            "alerte": False,
            "gain_dit": False}


# --- L'oreille : le son des haut-parleurs ---

def source_sonore():
    """Génère des blocs d'une seconde du son
    qui sort des haut-parleurs (boucle
    système). Lève ImportError si le module
    soundcard n'est pas là."""
    import soundcard as sc
    # LE BON CANAL D'ABORD (correctif du
    # 2026-12-04 au soir) : si
    # source_sonore.txt existe (écrit par
    # tester_oreille.py), l'oreille écoute
    # LE canal qui a prouvé qu'il entend le
    # son du PC — pas la sortie par défaut,
    # qui peut être un canal muet (le piège
    # du silence complet : l'utilisateur entendait
    # le spectacle, l'oreille écoutait
    # ailleurs).
    nom_choisi = None
    try:
        fichier_source = (DOSSIER
                          / "source_sonore.txt")
        if fichier_source.exists():
            nom_choisi = fichier_source.read_text(
                encoding="utf-8").strip() or None
    except OSError:
        nom_choisi = None
    if nom_choisi:
        micro = sc.get_microphone(
            id=nom_choisi, include_loopback=True)
        print(f"[oreille] Canal choisi par le "
              f"test : « {nom_choisi} »",
              flush=True)
    else:
        haut_parleur = sc.default_speaker()
        micro = sc.get_microphone(
            id=str(haut_parleur.name),
            include_loopback=True)
    # Les avertissements « data discontinuity »
    # de soundcard sont rangés ICI, au plus
    # près de la source, dans un filet
    # étanche (catch_warnings) : le filtre
    # global laissait passer des lignes 772
    # une fois sur deux sur le terrain. Le
    # son, lui, arrive — les fragments l'ont
    # prouvé ; ces lignes ne sont que le
    # bruit de la librairie.
    import warnings as _w
    with _w.catch_warnings():
        _w.simplefilter("ignore")
        with micro.recorder(samplerate=TAUX_SON,
                            channels=1) as rec:
            while not _arret.is_set():
                bloc = rec.record(numframes=TAUX_SON)
                yield [float(x[0]) for x in bloc]


class AccumulateurFragments:
    """Assemble les blocs d'une seconde en
    fragments de FRAGMENT_DUREE secondes.
    ajouter() rend un paquet {echantillons,
    temps} quand le fragment est plein ;
    vider() rend le reste à la fin de la
    prise — les dernières secondes du
    spectacle ne se perdent pas."""

    def __init__(self, duree=FRAGMENT_DUREE):
        self.duree = duree
        self.morceaux = []
        self.debut = None

    def ajouter(self, bloc, temps_fin):
        if not self.morceaux:
            self.debut = temps_fin - 1.0
        self.morceaux.append(bloc)
        if len(self.morceaux) >= self.duree:
            return self._paquet()
        return None

    def vider(self):
        if self.morceaux:
            return self._paquet()
        return None

    def _paquet(self):
        paquet = {
            "echantillons": [v for b in self.morceaux
                             for v in b],
            "temps": self.debut}
        self.morceaux = []
        self.debut = None
        return paquet


def bras_oreille():
    import analyse_sonore as cal
    try:
        source = source_sonore()
        premier = next(source)
    except ImportError:
        _oreille["absente"] = True
        print("⚠ L'oreille est absente : le module "
              "« soundcard » n'est pas installé "
              "(python -m pip install soundcard). "
              "Le spectacle s'enregistre en images "
              "seulement.", flush=True)
        return
    except Exception as e:
        _oreille["absente"] = True
        print(f"⚠ L'oreille n'a pas pu partir : {e}. "
              "Le spectacle s'enregistre en images "
              "seulement.", flush=True)
        return
    fenetre_blocs = []     # les dernières secondes
                           # de son amplifié, pour
                           # lire la phrase entière
    midis = []
    midis_voix = []
    energies = []
    dernier_envoi = 0.0
    blocs = [0]
    mags_avant = [None]

    def traiter(bloc):
        nonlocal dernier_envoi
        # L'AMPLIFICATEUR (2026-12-04 au soir) :
        # le son du PC peut arriver en murmure
        # (mesuré 0,0167 sur le terrain) — on
        # le monte à un niveau sain AVANT
        # d'analyser, et le gain est noté dans
        # les mesures, pour rester honnête.
        bloc, gain = cal.amplifier(bloc)
        if gain > 1.0 and not _oreille["gain_dit"]:
            _oreille["gain_dit"] = True
            print(f"[oreille] Son faible reçu — "
                  f"amplifié ×{gain:.0f} pour "
                  f"l'écoute.", flush=True)
        fenetre_blocs.append(bloc)
        del fenetre_blocs[:-FENETRE_PHRASE]
        a = cal.analyser_pcm(bloc, TAUX_SON)
        _oreille["premier_bloc"] = True
        blocs[0] += 1
        if not a["silence"]:
            _oreille["entendu"] = True
        elif blocs[0] >= 15 and not _oreille["entendu"] \
                and not _oreille["alerte"]:
            # Le silence complet se NOMME pendant
            # la prise, pas après (correctif du
            # 2026-12-04 au soir).
            _oreille["alerte"] = True
            print("⚠ L'oreille n'a encore RIEN "
                  "entendu après 15 secondes — "
                  "vérifie que le son du spectacle "
                  "sort bien par les haut-parleurs "
                  "de ce PC et que l'onglet n'est "
                  "pas muet.", flush=True)
        # LE DÉCOMPOSITEUR (correctif du
        # 2026-12-04 au soir) : le bloc se
        # sépare en couches — la voix et sa
        # vibration voyagent dans la phrase.
        try:
            couches = cal.decomposer(bloc, TAUX_SON)
        except Exception:
            couches = {}
        midis.append(a["note"]["midi"] if a["note"] else None)
        voix = couches.get("voix")
        midis_voix.append(
            voix["note"]["midi"] if voix else None)
        energies.append(a["intensite"])
        if _temps() - dernier_envoi >= PAS_MUSIQUE:
            dernier_envoi = _temps()
            # La phrase lue sur la fenêtre
            # entière (les dernières secondes
            # ensemble), pas sur la seule
            # tranche du moment.
            if len(fenetre_blocs) >= 2:
                a_phrase = cal.analyser_pcm(
                    [v for b in fenetre_blocs
                     for v in b], TAUX_SON)
            else:
                a_phrase = a
            # LA VOIX DANS LE MÉLANGE : si le
            # décompositeur n'a pas isolé la
            # voix sur cette seconde, la phrase
            # entière témoigne — le peigne
            # harmonique soutenu de la fenêtre
            # (voix_probable, dans
            # analyse_sonore).
            couches_phrase = dict(couches)
            vp = None
            if "voix" not in couches_phrase:
                try:
                    vp = cal.voix_probable(
                        fenetre_blocs, TAUX_SON)
                except Exception:
                    vp = None
                if vp:
                    couches_phrase["voix_probable"] = vp
            phrase = cal.decrire_moment(
                a_phrase,
                pulsation=cal.estimer_pulsation(
                    energies[-30:], 1.0),
                melodie=cal.suivre_melodie(midis[-10:]),
                courbe=cal.decrire_courbe_energie(
                    energies[-20:]),
                couches=couches_phrase,
                melodie_voix=cal.suivre_melodie(
                    midis_voix[-10:]))
            # LA BRIQUE 1 D'ARIA : les mesures
            # voyagent avec la phrase — le
            # tisserand lira les nombres, pas
            # seulement les mots.
            mesures, mags = cal.mesurer(
                bloc, TAUX_SON,
                mags_avant=mags_avant[0],
                couches=couches)
            mags_avant[0] = mags
            if mesures is not None and gain > 1.0:
                mesures["gain"] = round(gain, 1)
            if mesures is not None and vp:
                mesures["voix_probable"] = vp
            # LE FRAGMENT SONORE (le pas de
            # plus de l'utilisateur, 2026-12-04 au
            # soir) : le bloc part aussi en
            # fragment recompilable — le
            # codeur d'Agent 3 le reconstruira
            # en son, chez elle.
            try:
                fragment = cal.fragmenter(
                    bloc, TAUX_SON)
            except Exception:
                fragment = None
            _client.envoyer({"type": "musique",
                             "phrase": phrase,
                             "temps": _temps(),
                             "mesures": mesures,
                             "fragment": fragment})

    accumulateur = AccumulateurFragments()

    def _envoyer_paquet(paquet):
        data = cal.vibration_base64(
            paquet["echantillons"], TAUX_SON)
        if data:
            _client.envoyer({
                "type": "fragment_son",
                "data": data,
                "taux": cal.TAUX_FRAGMENT,
                "temps": paquet["temps"]})

    def accumuler_fragment(bloc):
        # LA VIBRATION ELLE-MÊME, EN FRAGMENTS
        # LONGS (demandes d'Agent 3 et de l'utilisateur,
        # 2026-12-04 au soir) : les blocs
        # d'une seconde s'assemblent en
        # fragments de FRAGMENT_DUREE secondes
        # avant de partir au relais, qui les
        # range en vrais fichiers WAV — le
        # codeur d'Agent 3 les lira chez elle,
        # la voix entière dans chaque fichier.
        try:
            bloc, _ = cal.amplifier(bloc)
            paquet = accumulateur.ajouter(
                bloc, _temps())
            if paquet:
                _envoyer_paquet(paquet)
        except Exception:
            pass

    def vider_fragment():
        try:
            paquet = accumulateur.vider()
            if paquet:
                _envoyer_paquet(paquet)
        except Exception:
            pass

    traiter(premier)
    accumuler_fragment(premier)
    for bloc in source:
        if _arret.is_set():
            break
        traiter(bloc)
        accumuler_fragment(bloc)
    vider_fragment()


# --- Le départ ---

def main():
    global _client, _t0
    nom = sys.argv[1] if len(sys.argv) > 1 else "spectacle"
    _client = ClientWS(PORT)
    print("[enregistreur] Connexion au relais…", flush=True)
    if not _client.connecter():
        print("⚠ Le relais spectacle ne répond pas "
              f"(port {PORT}). Lance d'abord "
              "lancer_spectacle.py.", flush=True)
        return 1
    _t0 = time.time()
    _client.envoyer({"type": "depart"})
    print(f"[enregistreur] 🎬 « {nom} » — "
          "l'enregistrement roule. L'œil et "
          "l'oreille sont synchronisés. "
          "Ctrl+C pour finir le spectacle.",
          flush=True)
    threading.Thread(target=bras_oeil_video, args=(nom,),
                     daemon=True).start()
    threading.Thread(target=bras_oreille, daemon=True).start()
    # LE SIGNAL « PRÊT » (correctif du
    # 2026-12-04 au soir) : le spectacle ne
    # devrait partir qu'après cette ligne —
    # avant elle, l'œil ou l'oreille peuvent
    # encore être en train de se lever, et un
    # départ trop tôt se paie en spectacle
    # manqué, en silence.
    for _ in range(12):
        if _oreille["premier_bloc"] or _oreille["absente"]:
            break
        time.sleep(0.5)
    if _oreille["absente"]:
        print("👁 L'œil roule — mais l'oreille "
              "est ABSENTE : le spectacle sera "
              "muet pour le petit.", flush=True)
    elif _oreille["premier_bloc"]:
        dit = "✅ PRÊT — l'œil voit, l'oreille " \
              "écoute le son du PC. "
        if not _oreille["entendu"]:
            dit += "(Silence pour l'instant : " \
                   "normal, rien ne joue encore.) "
        dit += "TU PEUX LANCER LE SPECTACLE."
        print(dit, flush=True)
    else:
        print("⚠ L'oreille ne répond pas — "
              "le spectacle risque d'être muet.",
              flush=True)
    try:
        while not _arret.is_set():
            if FICHIER_ARRET.exists():
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    _arret.set()
    if _oeil_video["objet"] is not None:
        _oeil_video["objet"].arreter()
        _oeil_video["objet"] = None
    try:
        FICHIER_ARRET.unlink(missing_ok=True)
    except OSError:
        pass
    _client.envoyer({"type": "fin", "temps": _temps()})
    time.sleep(0.3)
    _client.fermer()
    print("[enregistreur] Spectacle rangé. "
          "Le petit pourra le regarder à son "
          "rythme.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
