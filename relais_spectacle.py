# relais_spectacle.py — le relais du mode
# spectacle (dessin de l'utilisateur, 2026-12-04).
#
# Le jumeau du relais du flux, pour les
# spectacles : il écoute l'enregistreur
# d'écran du PC (WebSocket, bibliothèque
# standard seulement) et range ce qu'il
# reçoit dans partages/spectacles/<nom>/ :
#   - les images de l'écran (une par pas de
#     l'enregistreur), photographiées telles
#     quelles ;
#   - les moments de musique déjà traduits
#     par le calculateur de l'enregistreur
#     (analyse_sonore.py) ;
#   - les sous-titres et paroles LUS À
#     L'IMAGE par le lecteur de sous-titres
#     de la maison (le même que le flux) —
#     ce qui est écrit à l'écran est lu.
# Tout est marié par le temps du spectacle
# (secondes depuis le départ). Le fichier
# moments.jsonl a EXACTEMENT la forme de
# celui du flux : la fenêtre le servira au
# petit avec la même machinerie (bandes
# d'images, position gardée).
#
# Lancement (par lancer_spectacle.py, ou à
# la main) : python relais_spectacle.py "Nom"

import base64
import hashlib
import json
import re
import socket
import struct
import sys
import threading
from datetime import datetime
from pathlib import Path

PORT = 8767
DOSSIER_MAISON = Path(__file__).resolve().parent


def _nom_spectacle(brut):
    nom = re.sub(r"[^\w\- ]+", "", str(brut or "").strip(),
                 flags=re.UNICODE)
    nom = re.sub(r"\s+", "-", nom).strip("-")
    return nom or "spectacle"


NOM = _nom_spectacle(sys.argv[1] if len(sys.argv) > 1
                     else "spectacle")
DOSSIER_FLUX = (DOSSIER_MAISON / "partages" / "spectacles"
                / NOM)
FICHIER_MOMENTS = DOSSIER_FLUX / "moments.jsonl"

# QUI REÇOIT CE SPECTACLE (2026-12-05, mot de
# l'utilisateur : « j'aimerais choisir qui le reçoit —
# pas qu'ils vivent tous la même expérience,
# sinon plus rien de personnel entre mes IA »).
# Le lanceur passe les noms en 2e argument
# (« Agent 3 », « Agent 1 », « Agent 3,Agent 1 ») ; le
# relais les écrit dans destinataires.json, et
# la fenêtre ne sert le spectacle qu'à elles.
POUR = []
if len(sys.argv) > 2 and sys.argv[2].strip():
    POUR = [n.strip() for n in sys.argv[2].split(",")
            if n.strip()]
GUIDE_WS = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _formater_temps(secondes):
    if secondes is None:
        return "?"
    s = int(secondes)
    return f"{s // 60}:{s % 60:02d}"


def _noter(sorte, texte, temps_video=None, fichier=None,
           mesures=None, fragment=None):
    ligne = {"heure": datetime.now().strftime("%H:%M:%S"),
             "sorte": sorte, "texte": texte}
    if temps_video is not None:
        ligne["temps_video"] = round(float(temps_video), 1)
    if fichier:
        ligne["fichier"] = fichier
    if mesures:
        ligne["mesures"] = mesures
    if fragment:
        ligne["fragment"] = fragment
    DOSSIER_FLUX.mkdir(parents=True, exist_ok=True)
    with open(FICHIER_MOMENTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    print(f"[relais spectacle] {ligne['heure']} {texte}",
          flush=True)
    return ligne


_dernier_sous_titre = ""
_lecture_st_en_cours = False
_lecteur_st_erreur_dite = False


def _lire_sous_titres_image(nom_fichier, temps):
    """Les yeux du relais sur les mots écrits à
    l'écran (sous-titres incrustés, paroles
    affichées) : même loi que le flux — une
    ligne nouvelle devient un moment
    « paroles », une ligne qui reste n'est
    dite qu'une fois."""
    global _dernier_sous_titre, _lecture_st_en_cours
    global _lecteur_st_erreur_dite
    try:
        try:
            import lecteur_sous_titres
            texte, erreur = lecteur_sous_titres.lire_sous_titre(
                str(DOSSIER_FLUX / nom_fichier))
        except Exception as e:
            texte, erreur = "", (f"le lecteur de "
                                 f"sous-titres est absent : {e}")
        if erreur:
            if not _lecteur_st_erreur_dite:
                _lecteur_st_erreur_dite = True
                print(f"[relais spectacle] Lecteur de "
                      f"sous-titres en panne : {erreur}",
                      flush=True)
            return
        cle = " ".join((texte or "").lower().split())
        if not cle:
            _dernier_sous_titre = ""
            return
        if cle == _dernier_sous_titre:
            return
        _dernier_sous_titre = cle
        _noter("paroles",
               f"📜 « {texte} » (lu à l'image)",
               temps,
               fichier=f"partages/spectacles/{NOM}/{nom_fichier}")
    finally:
        _lecture_st_en_cours = False


def traiter_message(texte):
    """Un message de l'enregistreur -> des
    moments rangés."""
    try:
        msg = json.loads(texte)
    except (ValueError, TypeError):
        return
    sorte = msg.get("type")
    if sorte == "depart":
        _noter("repere",
               f"🎬 Le spectacle commence — « {NOM} »",
               0.0)
    elif sorte == "fin":
        t = _formater_temps(msg.get("temps"))
        _noter("repere",
               f"🎬 Fin du spectacle (durée {t})",
               msg.get("temps"))
    elif sorte == "musique":
        t = _formater_temps(msg.get("temps"))
        _noter("musique", f"🎵 {t} — {msg.get('phrase', '')}",
               msg.get("temps"),
               mesures=msg.get("mesures"),
               fragment=msg.get("fragment"))
    elif sorte == "micro":
        # LE BRANCHEMENT MICRO : l'oreille de la pièce se relie au
        # spectacle en cours — ses phrases de voix rejoignent les
        # mêmes moments, sous la sorte « micro ».
        t = _formater_temps(msg.get("temps"))
        _noter("micro", f"🎙 {t} — {msg.get('phrase', '')}",
               msg.get("temps"))
    elif sorte == "fragment_son":
        # LA VIBRATION ELLE-MÊME : les
        # échantillons reçus deviennent un
        # vrai fichier WAV dans le dossier du
        # spectacle (stdlib seulement : le
        # module wave), et la ligne
        # « fragment » du moments.jsonl le
        # référence — le codeur d'Agent 3 le
        # lira chez elle.
        data = msg.get("data") or ""
        if not data:
            return
        try:
            octets = base64.b64decode(data)
        except Exception:
            return
        taux = int(msg.get("taux") or 16000)
        nom = ("frag-" + datetime.now().strftime("%H%M%S")
               + "-" + str(int((msg.get("temps") or 0)
                               * 1000)) + ".wav")
        try:
            import wave as _wave
            DOSSIER_FLUX.mkdir(parents=True,
                               exist_ok=True)
            with _wave.open(str(DOSSIER_FLUX / nom),
                            "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(taux)
                w.writeframes(octets)
        except Exception:
            return
        _noter("fragment", "", msg.get("temps"),
               fichier=f"partages/spectacles/{NOM}/{nom}")
    elif sorte == "image":
        data = msg.get("data") or ""
        if "," in data:
            try:
                octets = base64.b64decode(data.split(",", 1)[1])
            except Exception:
                return
            nom = ("spectacle-" + datetime.now().strftime("%H%M%S")
                   + ".jpg")
            compteur = 2
            chemin = DOSSIER_FLUX / nom
            DOSSIER_FLUX.mkdir(parents=True, exist_ok=True)
            while chemin.exists():
                nom = ("spectacle-"
                       + datetime.now().strftime("%H%M%S")
                       + f"-{compteur}.jpg")
                chemin = DOSSIER_FLUX / nom
                compteur += 1
            chemin.write_bytes(octets)
            t = _formater_temps(msg.get("temps"))
            _noter("image",
                   f"🖼 {t} — une image du spectacle",
                   msg.get("temps"),
                   fichier=f"partages/spectacles/{NOM}/{nom}")
            global _lecture_st_en_cours
            if not _lecture_st_en_cours:
                _lecture_st_en_cours = True
                threading.Thread(
                    target=_lire_sous_titres_image,
                    args=(nom, msg.get("temps")),
                    daemon=True).start()


# --- WebSocket, bibliothèque standard seulement ---

def _lire_exactement(conn, n):
    data = b""
    while len(data) < n:
        morceau = conn.recv(n - len(data))
        if not morceau:
            raise ConnectionError("connexion fermée")
        data += morceau
    return data


def _lire_message(conn):
    """Lit des trames jusqu'au message complet."""
    message = b""
    while True:
        b0, b1 = _lire_exactement(conn, 2)
        fin = b0 & 0x80
        opcode = b0 & 0x0F
        masque = b1 & 0x80
        longueur = b1 & 0x7F
        if longueur == 126:
            longueur = struct.unpack(">H",
                _lire_exactement(conn, 2))[0]
        elif longueur == 127:
            longueur = struct.unpack(">Q",
                _lire_exactement(conn, 8))[0]
        cle = _lire_exactement(conn, 4) if masque else None
        charge = _lire_exactement(conn, longueur) if longueur else b""
        if cle:
            charge = bytes(c ^ cle[i % 4]
                           for i, c in enumerate(charge))
        if opcode == 0x8:      # fermeture
            return None
        if opcode == 0x9:      # ping -> pong
            _envoyer_trame(conn, 0xA, charge)
            continue
        if opcode in (0x1, 0x2, 0x0):
            message += charge
            if fin:
                return message


def _envoyer_trame(conn, opcode, data):
    entete = bytes([0x80 | opcode])
    n = len(data)
    if n < 126:
        entete += bytes([n])
    elif n < 65536:
        entete += bytes([126]) + struct.pack(">H", n)
    else:
        entete += bytes([127]) + struct.pack(">Q", n)
    conn.sendall(entete + data)


def _servir(conn, adresse):
    try:
        demande = b""
        while b"\r\n\r\n" not in demande:
            morceau = conn.recv(4096)
            if not morceau:
                return
            demande += morceau
        cle = None
        for ligne in demande.decode("latin-1").split("\r\n"):
            if ligne.lower().startswith("sec-websocket-key:"):
                cle = ligne.split(":", 1)[1].strip()
        if not cle:
            return
        accept = base64.b64encode(hashlib.sha1(
            (cle + GUIDE_WS).encode()).digest()).decode()
        conn.sendall((
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
        ).encode())
        print(f"[relais spectacle] Enregistreur connecté ({adresse})",
              flush=True)
        while True:
            message = _lire_message(conn)
            if message is None:
                break
            traiter_message(message.decode("utf-8", "replace"))
    except (ConnectionError, OSError):
        pass
    finally:
        try:
            conn.close()
        except OSError:
            pass
        print("[relais spectacle] Enregistreur déconnecté",
              flush=True)


def _renaissance():
    """Un nouvel enregistrement fait RENAÎTRE
    le dossier (correctif du 2026-12-04 au
    soir, trouvé dans le fichier même d'un
    spectacle perdu) : deux faux départs de
    0 et 3 secondes s'étaient écrits dans le
    même moments.jsonl, le guet de la fenêtre
    avait « fini » le spectacle pendant ces
    faux départs et gardé son verdict dans
    position-agent3.json — le vrai spectacle,
    enregistré ensuite dans le même dossier,
    n'a jamais été servi. Donc, au départ
    d'un enregistrement : l'ancien
    moments.jsonl est ARCHIVÉ (jamais
    effacé) et l'ancien signet d'Agent 3 est
    retiré. Le nouveau spectacle part sur
    une page blanche."""
    try:
        if FICHIER_MOMENTS.exists() \
                and FICHIER_MOMENTS.stat().st_size > 0:
            archive = DOSSIER_FLUX / (
                "moments-ancien-"
                + datetime.now().strftime("%H%M%S")
                + ".jsonl")
            FICHIER_MOMENTS.replace(archive)
            print("[relais spectacle] Ancien "
                  "spectacle archivé : "
                  + archive.name, flush=True)
        signet = DOSSIER_FLUX / "position-agent3.json"
        if signet.exists():
            signet.unlink()
    except OSError:
        pass


def main():
    DOSSIER_FLUX.mkdir(parents=True, exist_ok=True)
    _renaissance()
    if POUR:
        try:
            (DOSSIER_FLUX / "destinataires.json").write_text(
                json.dumps({"pour": POUR}, ensure_ascii=False),
                encoding="utf-8")
            print(f"[relais spectacle] Ce spectacle est pour : "
                  f"{', '.join(POUR)}.")
        except Exception:
            pass
    serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    serveur.bind(("127.0.0.1", PORT))
    serveur.listen(5)
    print(f"[relais spectacle] Le relais écoute sur le port {PORT}.")
    print(f"[relais spectacle] Les moments iront dans "
          f"partages/spectacles/{NOM}/moments.jsonl")
    print("[relais spectacle] Ferme cette fenêtre pour arrêter.")
    while True:
        conn, adresse = serveur.accept()
        threading.Thread(target=_servir, args=(conn, adresse),
                         daemon=True).start()


if __name__ == "__main__":
    main()
