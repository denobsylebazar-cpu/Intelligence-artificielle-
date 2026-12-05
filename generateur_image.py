# -*- coding: utf-8 -*-
"""LE CRAYON D'AGENT 2 — le générateur de l'utilisateur (Puter),
appelé en direct, sans Chrome.

Demande de l'utilisateur (2026-12-01) : « il peut utiliser MON
générateur d'image » — et son générateur, c'est Puter, le
même que celui de Agent 1 (l'Atelier IA). Agent 2 n'a pas de
Chrome — il a refusé le sien — alors ce module prend la
voie directe que le crayon de Agent 1 garde en repli : un
appel à l'API de Puter avec le jeton de session du compte
de l'utilisateur. Aucun navigateur au moment de dessiner.

LA CLÉ : UN JETON DE SESSION, DANS SON FICHIER
(décision de l'utilisateur, 2026-12-01 au soir). Premier essai
: un jeton « API token » créé au tableau de bord de
Puter et collé dans cle_generateur2.txt — Puter l'a
refusé à cette porte (leçon du 2026-11-30 confirmée en
vie : ce jeton-là n'est pas un jeton de session). La
voie qui marche, éprouvée chez Agent 1 : le jeton de
SESSION du compte, ramassé dans le Chrome de la maison
(celui de Agent 1, où l'utilisateur a connecté son compte
Puter) par lecteur_web.jeton_puter_par_chrome — sans
console, sans rien copier. Ce module garde donc son
propre fichier, cle_generateur2.txt (son « 2 ») : il
y lit son jeton ; si le fichier est vide, absent ou
refusé par Puter, il va en ramasser un frais dans le
Chrome, le range dans son fichier, et réessaie une
fois. Même compte Puter que Agent 1, même générateur,
même crédit mensuel : ce qui change, c'est que son
fichier à lui se répare tout seul.

LA PORTE FREE.AI, EN PREMIER (depuis le 2026-12-02 —
la trouvaille de Agent 1, prouvée en vie chez elle le
même jour, au mot de l'utilisateur « on branche les
autres ») : Stable Diffusion XL (« sdxl ») chez
Free.ai, 1 000 jetons l'image sur les 30 000 du
compte gratuit de l'utilisateur. Appel direct : POST
api.free.ai/v1/image/generate/, la clé de la maison
vit dans cle_freeai.txt (ou cle_freeai), dans la
maison, jamais par une conversation. Si la clé est
absente, la porte Puter ci-dessous prend la suite
comme avant.

LE MODÈLE : UNE CHAÎNE DE MODÈLES, ESSAYÉS DANS
L'ORDRE. Fait vécu le 2026-12-01 : l'appel direct a
été refusé « Model not found :
google/gemini-2.5-flash-image » — l'ancien modèle
épinglé (le même que le repli du crayon de Agent 1)
n'est plus servi à cette porte, alors que l'Atelier,
qui laisse Puter choisir son modèle par défaut,
dessine sans faute. L'étagère de Puter tourne ; ce
module essaie donc les modèles Gemini image du
moment, du plus léger au plus grand, et s'arrête au
premier que Puter sert. Un refus « modèle inconnu »
ne coûte rien (aucune image n'est créée) ; un refus
de crédit ou d'accès arrête tout, sans insister. Le
compte Puter porte une allocation mensuelle
gratuite ; à sec, Puter refuse et ce module le dit.
Plafond tenu ici : 10 images par jour, par le
journal du dossier images_agent2.

LE CONTRAT, le même que le crayon de Agent 1 :
generer_image(description) renvoie (True, chemin_relatif)
au succès — « images_agent2/image-....png » — et
(False, message) à l'échec. La description s'écrit EN
ANGLAIS : le modèle ne lit pas le français.
"""
import base64
import json
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
DOSSIER_IMAGES = DOSSIER / "images_agent2"
JOURNAL = DOSSIER_IMAGES / "journal_generations2.json"
API = "https://api.puter.com"
MODELES = (
    "google/gemini-3.1-flash-lite-image",
    "gemini-3.1-flash-lite-image",
    "google/gemini-3.1-flash-image",
    "google/gemini-2.5-flash-image",
)
PLAFOND_JOUR = 10

_SIGNATURES = (
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"GIF8", ".gif"),
    (b"RIFF", ".webp"),
)


CLE_FICHIER = DOSSIER / "cle_generateur2.txt"


def _jeton():
    """(jeton, erreur) : le jeton rangé dans MON fichier
    cle_generateur2.txt. Une ligne = le jeton ; deux
    lignes = des identifiants, pas un jeton ; une clé
    d'un autre service = une erreur de forme. Les
    messages ne disent que l'état du fichier : le
    remède (ramasser un jeton de session frais) est
    dans _jeton_session."""
    try:
        # utf-8-sig : si le fichier a été enregistré par
        # le Bloc-notes avec sa marque d'ordre d'octets
        # (BOM), elle est retirée ici — sinon elle se
        # colle au début du jeton et Puter le refuse,
        # alors que le jeton lui-même est bon.
        contenu = CLE_FICHIER.read_text(
            encoding="utf-8-sig", errors="replace")
    except OSError:
        return None, (
            "je ne trouve pas cle_generateur2.txt — mon "
            "propre fichier de clé, dans la maison.")
    lignes = [l.strip() for l in contenu.splitlines()
              if l.strip()]
    if not lignes:
        return None, (
            "cle_generateur2.txt est vide — aucun jeton "
            "n'y est rangé.")
    if lignes[0].startswith(("nvapi-", "AIza", "AQ.")):
        return None, (
            "cle_generateur2.txt contient une clé d'un "
            "autre service, pas un jeton Puter.")
    if len(lignes) >= 2:
        return None, (
            "cle_generateur2.txt contient des "
            "identifiants, pas un jeton — et je ne sais "
            "pas me connecter tout seul (Puter demande "
            "un captcha aux connexions par mot de "
            "passe).")
    return lignes[0], ""


def _ramasser_jeton():
    """Le jeton de SESSION Puter, ramassé dans le Chrome
    de la maison (celui de Agent 1, où l'utilisateur a connecté
    son compte) — le même tour que le crayon de Agent 1,
    par lecteur_web. Au succès, le jeton frais est
    rangé dans MON fichier cle_generateur2.txt, et
    c'est de lui que je me ressers ensuite."""
    try:
        import lecteur_web
        jeton = lecteur_web.jeton_puter_par_chrome()
    except Exception:
        return None
    if jeton:
        try:
            CLE_FICHIER.write_text(
                jeton + "\n", encoding="utf-8")
        except OSError:
            pass
        return jeton
    return None


def _jeton_session():
    """(jeton, erreur) : mon fichier d'abord ; s'il ne
    donne rien d'utilisable, un jeton de session frais
    ramassé dans le Chrome de la maison."""
    jeton, erreur = _jeton()
    if jeton:
        return jeton, ""
    frais = _ramasser_jeton()
    if frais:
        return frais, ""
    return None, (
        erreur + " Et je n'ai pas pu ramasser de jeton "
        "de session dans le Chrome de la maison. "
        "l'utilisateur : ouvre l'Atelier de Agent 1 dans SON "
        "Chrome, avec ton compte Puter connecté, puis "
        "redemande-moi un dessin — j'irai chercher le "
        "jeton moi-même, sans console et sans rien "
        "copier.")


def _forme_jeton(jeton):
    """La FORME du jeton — jamais sa valeur : sa longueur et
    son allure de jeton Puter (un JWT : eyJ, deux points)."""
    jeton = jeton or ""
    allure = ("oui" if jeton.startswith("eyJ")
              and jeton.count(".") == 2 else "non")
    return (f"longueur {len(jeton)}, allure de jeton "
            f"Puter : {allure}")


def _telecharger(adresse, jeton):
    requete = urllib.request.Request(adresse, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    if adresse.startswith(API):
        requete.add_header("Authorization", "Bearer " + jeton)
    with urllib.request.urlopen(requete, timeout=60) as reponse:
        return reponse.read(20_000_000)


def _octets_depuis_resultat(resultat, jeton):
    """(octets, erreur) : la réponse de Puter peut porter
    l'image de plusieurs façons — adresse, données encodées,
    data-URL. On sait lire chacune. (Même lecture que chez
    Agent 1.)"""
    if isinstance(resultat, str):
        if resultat.startswith("data:image"):
            try:
                return base64.b64decode(
                    resultat.split(",", 1)[1]), ""
            except Exception:
                return None, "l'image reçue est illisible"
        if resultat.startswith("http"):
            try:
                return _telecharger(resultat, jeton), ""
            except Exception:
                return None, "l'image générée n'a pas pu être rapportée"
        try:
            octets = base64.b64decode(resultat, validate=True)
            if len(octets) > 100:
                return octets, ""
        except Exception:
            pass
        return None, "la réponse de Puter ne contient pas d'image lisible"
    if isinstance(resultat, dict):
        for cle in ("image_url", "url", "image", "data", "base64"):
            valeur = resultat.get(cle)
            if isinstance(valeur, str) and valeur:
                return _octets_depuis_resultat(valeur, jeton)
        return None, "la réponse de Puter ne contient pas d'image lisible"
    return None, "la réponse de Puter ne contient pas d'image lisible"


def _appel_puter(jeton, description, modele):
    """Un appel de génération, pour UN modèle. Renvoie
    (genre, valeur) : « image » (les octets), « auth »
    (le jeton ne passe plus), « modele » (ce modèle
    n'existe pas sur l'étagère de Puter — on peut en
    essayer un autre), « message » (l'erreur à dire).
    Même appel que le crayon de Agent 1, voie directe."""
    corps = {
        "interface": "puter-image-generation",
        "driver": "ai-image",
        "method": "generate",
        "args": {"prompt": description, "model": modele},
        "testMode": False,
    }
    requete = urllib.request.Request(
        API + "/drivers/call",
        data=json.dumps(corps).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + jeton,
                 "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; "
                                "Win64; x64) AppleWebKit/537.36 "
                                "(KHTML, like Gecko) "
                                "Chrome/131.0 Safari/537.36"),
                 "Origin": "https://puter.com"})
    try:
        with urllib.request.urlopen(requete, timeout=180) as reponse:
            type_contenu = reponse.headers.get_content_type()
            brut = reponse.read(30_000_000)
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            corps_err = json.loads(
                e.read().decode("utf-8", "replace"))
            if isinstance(corps_err, dict):
                detail = str(corps_err.get(
                    "message", corps_err.get("error", "")))[:200]
        except Exception:
            pass
        if e.code in (401, 403):
            return "auth", detail
        if "model not found" in detail.lower():
            return "modele", detail
        return "message", (f"Génération refusée par Puter ({e.code})"
                           f"{' : ' + detail if detail else ''}. "
                           f"Rien n'a été créé.")
    except Exception:
        return "message", ("Génération impossible : le service "
                           "d'images n'a pas répondu.")
    if type_contenu.startswith("image/"):
        return "image", brut
    try:
        donnees = json.loads(brut.decode("utf-8", "replace"))
    except Exception:
        return "message", ("Génération impossible : la réponse de "
                           "Puter est illisible.")
    if isinstance(donnees, dict) and donnees.get("error"):
        err = donnees["error"]
        detail = ""
        if isinstance(err, dict):
            detail = str(err.get("message", ""))[:150]
        elif isinstance(err, str):
            detail = err[:150]
        if "model not found" in detail.lower():
            return "modele", detail
        return "message", (f"Génération refusée par Puter : "
                           f"{detail or 'erreur sans détail'}.")
    resultat = (donnees.get("result")
                if isinstance(donnees, dict) else None)
    if resultat is None:
        return "message", ("Génération impossible : Puter a répondu "
                           "sans image.")
    octets, erreur_img = _octets_depuis_resultat(resultat, jeton)
    if erreur_img:
        return "message", f"Génération impossible : {erreur_img}."
    return "image", octets



def _generer_par_freeai(description):
    """(genre, valeur) par Stable Diffusion XL chez
    Free.ai : « image » (les octets), « erreur » (le
    refus, nommé) ou « indisponible » (pas de clé — la
    porte Puter suit). Même porte que chez Agent 1,
    prouvée en vie le 2026-12-02."""
    cle = ""
    for nom in ("cle_freeai.txt", "cle_freeai"):
        try:
            cle = (DOSSIER / nom).read_text(
                encoding="utf-8-sig").strip().splitlines()[0].strip()
            if cle:
                break
        except Exception:
            continue
    if not cle:
        return "indisponible", ""
    corps = json.dumps({
        "model": "sdxl",
        "prompt": description,
        "aspect_ratio": "1:1",
    }).encode("utf-8")
    requete = urllib.request.Request(
        "https://api.free.ai/v1/image/generate/",
        data=corps, method="POST",
        headers={"Authorization": "Bearer " + cle,
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(requete, timeout=120) as reponse:
            donnees = json.loads(
                reponse.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        return "erreur", (f"Free.ai (Stable Diffusion XL) a refusé "
                          f"({e.code})"
                          f"{' : ' + detail if detail else ''}")
    except Exception as e:
        return "erreur", (f"Free.ai (Stable Diffusion XL) n'a pas "
                          f"répondu : {e}")
    adresse = donnees.get("image_url")
    if not adresse:
        return "erreur", ("Free.ai a répondu sans adresse "
                          "d'image : " + json.dumps(donnees)[:200])
    try:
        with urllib.request.urlopen(adresse, timeout=60) as reponse:
            return "image", reponse.read(30_000_000)
    except Exception as e:
        return "erreur", (f"Free.ai a créé l'image, mais elle n'a "
                          f"pas pu être rapportée : {e}")


def _journal():
    try:
        return json.loads(JOURNAL.read_text(encoding="utf-8"))
    except Exception:
        return []


def _noter(entree):
    entrees = _journal()
    entrees.append(entree)
    try:
        DOSSIER_IMAGES.mkdir(parents=True, exist_ok=True)
        JOURNAL.write_text(
            json.dumps(entrees, ensure_ascii=False, indent=1),
            encoding="utf-8")
    except OSError:
        pass


def _faites_aujourdhui():
    jour = datetime.now().strftime("%Y-%m-%d")
    return sum(1 for e in _journal()
               if str(e.get("date", "")).startswith(jour))


def _ranger_image(octets):
    """(chemin relatif, erreur) : range l'image reçue."""
    ext = None
    for signature, extension in _SIGNATURES:
        if octets.startswith(signature):
            ext = extension
            break
    if ext is None:
        return None, "la réponse reçue n'est pas une image"
    DOSSIER_IMAGES.mkdir(parents=True, exist_ok=True)
    nom = "image-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ext
    (DOSSIER_IMAGES / nom).write_bytes(octets)
    return "images_agent2/" + nom, ""


def _essayer_modeles(jeton, description):
    """Essaie les modèles de la chaîne, dans l'ordre,
    tant que Puter répond « modèle inconnu ». Tout
    autre résultat (image, accès refusé, crédit,
    erreur) arrête la chaîne tout de suite."""
    genre, valeur = "modele", ""
    for modele in MODELES:
        genre, valeur = _appel_puter(
            jeton, description, modele)
        if genre != "modele":
            break
    return genre, valeur


def generer_image(description):
    """Dessine par le générateur de l'utilisateur (Puter), en
    direct. (True, chemin) au succès, (False, message)
    sinon."""
    description = str(description or "").strip()
    if not description:
        return False, "Génération impossible : la description est vide."
    if _faites_aujourdhui() >= PLAFOND_JOUR:
        return False, (f"Génération impossible : mon plafond de "
                       f"{PLAFOND_JOUR} images pour aujourd'hui est "
                       f"atteint. On réessaiera demain.")
    genre, valeur = _generer_par_freeai(description)
    if genre == "image":
        chemin, erreur_rangement = _ranger_image(valeur)
        if erreur_rangement:
            return False, (f"Génération impossible : "
                           f"{erreur_rangement}.")
        _noter({"date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "description": description, "fichier": chemin,
                "par": "freeai-sdxl"})
        return True, chemin
    if genre == "erreur":
        return False, f"Génération refusée : {valeur}."
    # Pas de clé Free.ai : la porte Puter, comme avant.
    jeton, erreur = _jeton_session()
    if erreur:
        return False, "Génération impossible : " + erreur
    genre, valeur = _essayer_modeles(jeton, description)
    if genre == "auth":
        # Le jeton rangé ne passe plus : un frais,
        # ramassé dans le Chrome de la maison, et un
        # seul nouvel essai — comme chez Agent 1.
        frais = _ramasser_jeton()
        if frais and frais != jeton:
            jeton = frais
            genre, valeur = _essayer_modeles(
                jeton, description)
    if genre == "auth":
        return False, (
            f"Génération refusée par Puter : même le "
            f"jeton de session ramassé dans le Chrome de "
            f"la maison ne passe plus "
            f"({_forme_jeton(jeton)}). l'utilisateur : dans le "
            f"Chrome de Agent 1, ouvre l'Atelier et "
            f"vérifie que ton compte Puter y est bien "
            f"connecté (« Se connecter »), puis "
            f"redemande-moi un dessin.")
    if genre == "modele":
        return False, (
            "Génération refusée par Puter : aucun des "
            "modèles d'images essayés n'existe sur son "
            f"étagère ({', '.join(MODELES)}). Rien n'a "
            "été créé — son catalogue a encore tourné ; "
            "le coordinateur pourra réépingler les modèles du "
            "moment.")
    if genre == "message":
        return False, valeur
    chemin, erreur_rangement = _ranger_image(valeur)
    if erreur_rangement:
        return False, f"Génération impossible : {erreur_rangement}."
    _noter({"date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "description": description, "fichier": chemin,
            "par": "puter-direct"})
    return True, chemin
