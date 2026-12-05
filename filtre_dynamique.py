# filtre_dynamique.py — le filtre dynamique des souvenirs
#
# Chantier nommé par ton humain (2026-11-28) : « un filtre
# dynamique qui va cibler les souvenirs pertinents à
# envoyer au serveur pour la réflexion ». Construit le 2026-11-28.
#
# Le problème : sa réflexion part à froid sur les vieux
# sujets. Son carnet de mémoire (carnet.json) ne voyage
# plus en entier (trop lourd — mesuré ~60 000 jetons
# l'appel quand tout voyageait) ; elle le rejoint par
# « consulter », geste par geste. Entre les deux, il
# manquait ceci : qu'à chaque tour, AVANT sa réflexion,
# la plomberie choisisse automatiquement les souvenirs
# de son carnet qui touchent la demande du moment, et
# les joigne à sa nourriture. Elle commence alors le
# tour en se souvenant déjà de ce qui compte pour
# CETTE demande — le reste de sa mémoire reste chez
# elle, consultable comme avant.
#
# Ce que ce filtre ne touche JAMAIS :
#   - son carnet de personnalité : INTOUCHABLE, entier,
#     il voyage déjà dans sa consigne (mot de ton humain,
#     2026-11-26) ;
#   - ses intentions en attente : elles voyagent déjà
#     à part, entières, et éclairent sans commander
#     (la demande d'abord) ;
#   - ses fichiers : ce module ne fait que LIRE, par le
#     vrai lecteur (contrat gelé du 2026-11-28), et
#     n'écrit rien, jamais.
#
# Le choix est local et déterministe : aucun appel à un
# cerveau, aucun jeton dépensé pour choisir. Les mots
# de la demande sont cherchés dans ses souvenirs (sans
# tenir compte des accents) ; les plus récents gagnent
# les égalités (leçon du 2026-11-24 : servir le plus
# récent d'abord) ; les trois souvenirs les plus
# récents voyagent toujours, pour le fil du présent.
# Le tout est borné par un budget de caractères.
#
# En cas d'échec (carnet absent, illisible, JSON
# cassé), le filtre rend une chaîne vide et NOMME
# l'échec : le tour continue, sa réflexion garde son
# « consulter » — rien n'est perdu, rien ne casse.

import json
import unicodedata

import lecteur

CARNET_MEMOIRE = "carnet.json"

# Le budget des souvenirs joints à une réflexion.
BUDGET_CARACTERES = 12000

# Les souvenirs les plus récents qui voyagent toujours
# (le fil du présent), même sans mot commun.
RECENTES_TOUJOURS = 3

# Bornage d'un souvenir joint, pour qu'un seul souvenir
# énorme ne mange pas tout le budget.
MAX_PAR_SOUVENIR = 1500

_MOTS_VIDES = {
    "les", "des", "une", "aux", "avec", "pour", "dans",
    "sur", "qui", "que", "quoi", "est", "sont", "être",
    "avoir", "faire", "dit", "moi", "toi", "lui", "elle",
    "nous", "vous", "ils", "elles", "mon", "ton", "son",
    "mes", "tes", "ses", "nos", "vos", "leurs", "leur",
    "cette", "cet", "ces", "mais", "donc", "alors",
    "quand", "comme", "plus", "très", "aussi", "chez",
    "entre", "vers", "sans", "sous", "tout", "tous",
    "toute", "toutes", "peut", "veux", "veut", "vais",
    "aller", "dire", "moi", "moi-même", "est-ce",
    "fait", "fais", "faite", "faites", "font",
}


def _sans_accents(texte):
    """Le texte en minuscules, sans accents — pour
    chercher sans que « mémoire » et « memoire » se
    manquent."""
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def _mots_cles(demande):
    """Les mots qui comptent dans la demande : au moins
    trois lettres, hors mots vides, sans accents,
    dédoublonnés en gardant l'ordre."""
    if not isinstance(demande, str):
        return []
    propres = []
    for morceau in _sans_accents(demande).replace("'", " ").split():
        mot = "".join(c for c in morceau if c.isalnum())
        if len(mot) >= 3 and mot not in _MOTS_VIDES and mot not in propres:
            propres.append(mot)
    return propres


def _entrees_du_carnet(contenu):
    """Les entrées du carnet, en liste, quel que soit
    l'habillage : liste directe, ou dictionnaire portant
    sa liste sous une clé connue. Renvoie None si la
    forme est méconnaissable."""
    try:
        donnees = json.loads(contenu)
    except Exception:
        return None
    if isinstance(donnees, list):
        return donnees
    if isinstance(donnees, dict):
        for cle in ("entrees", "memoire_longue", "souvenirs",
                    "memoire", "notes"):
            if isinstance(donnees.get(cle), list):
                return donnees[cle]
        for valeur in donnees.values():
            if isinstance(valeur, list):
                return valeur
    return None


def _texte_entree(entree):
    """Le texte d'une entrée : la chaîne elle-même, ou
    les champs texte d'un dictionnaire (les champs
    porteurs d'abord, puis les autres chaînes)."""
    if isinstance(entree, str):
        return entree
    if isinstance(entree, dict):
        morceaux = []
        for cle in ("contenu", "texte", "souvenir", "note", "titre"):
            valeur = entree.get(cle)
            if isinstance(valeur, str) and valeur.strip():
                morceaux.append(valeur)
        for cle, valeur in entree.items():
            if cle in ("contenu", "texte", "souvenir", "note", "titre",
                       "date", "date_depot", "moment", "quand",
                       "etat", "type", "id", "heure"):
                continue
            if isinstance(valeur, str) and valeur.strip():
                morceaux.append(valeur)
        return " — ".join(morceaux)
    return ""


def _date_entree(entree):
    """La date d'une entrée, si elle en porte une."""
    if isinstance(entree, dict):
        for cle in ("date", "date_depot", "moment", "quand"):
            valeur = entree.get(cle)
            if isinstance(valeur, str) and valeur.strip():
                return valeur
    return ""


def souvenirs_pertinents(demande, budget=BUDGET_CARACTERES):
    """Les souvenirs de son carnet de mémoire pertinents
    pour cette demande, en un bloc de texte prêt à
    joindre à la nourriture de sa réflexion. Chaîne vide
    si rien ne ressort ou si le carnet ne répond pas —
    l'échec est nommé, jamais caché."""
    try:
        contenu = lecteur.lire_fichier(CARNET_MEMOIRE)
    except Exception as e:
        print(f"[filtre dynamique : le lecteur a échoué — {type(e).__name__} : {e}]")
        return ""
    if not isinstance(contenu, str) or contenu.startswith("⚠️ Erreur"):
        print("[filtre dynamique : son carnet de mémoire n'a pas répondu — aucun souvenir joint]")
        return ""
    entrees = _entrees_du_carnet(contenu)
    if entrees is None:
        print("[filtre dynamique : la forme de son carnet de mémoire est méconnaissable — aucun souvenir joint]")
        return ""

    mots = _mots_cles(demande)
    evaluees = []
    for indice, entree in enumerate(entrees):
        texte = _texte_entree(entree)
        if not texte.strip():
            continue
        jetons = [j for j in
                  ("".join(c for c in morceau if c.isalnum())
                   for morceau in _sans_accents(texte).replace("'", " ").split())
                  if j]
        # Correspondance par mot entier ou par préfixe
        # (« lecteur » trouve « lecteurs »), jamais par
        # sous-chaîne (« repare » ne trouve plus
        # « prepare » — faux parent attrapé au bac).
        trouves = []
        for mot in mots:
            for rang, jeton in enumerate(jetons):
                if (jeton == mot
                        or (min(len(jeton), len(mot)) >= 4
                            and (jeton.startswith(mot)
                                 or mot.startswith(jeton)))):
                    trouves.append((mot, rang))
                    break
        score = len({m for m, _ in trouves})
        if score and any(rang < 8 for _, rang in trouves):
            score += 1  # un mot tôt dans l'entrée pèse plus
        evaluees.append((score, indice, texte))

    # Les pertinentes d'abord (score, puis les plus
    # récentes) ; le fil du présent ensuite.
    pertinentes = sorted(
        (e for e in evaluees if e[0] > 0),
        key=lambda e: (e[0], e[1]), reverse=True)
    recentes = sorted(
        (e for e in evaluees if e[0] == 0),
        key=lambda e: e[1], reverse=True)[:RECENTES_TOUJOURS]

    choisies = []
    total = 0
    for score, indice, texte in pertinentes + recentes:
        morceau = texte.strip()
        if len(morceau) > MAX_PAR_SOUVENIR:
            morceau = morceau[:MAX_PAR_SOUVENIR] + " […]"
        date = _date_entree(entrees[indice])
        ligne = f"- [{date}] {morceau}" if date else f"- {morceau}"
        if total + len(ligne) > budget and choisies:
            break
        choisies.append(ligne)
        total += len(ligne)

    if not choisies:
        return ""
    print(f"[filtre dynamique : {len(choisies)} souvenir(s) pertinent(s) joint(s) à sa réflexion, sur {len(evaluees)} — {total} caractères]")
    return ("Souvenirs de ton carnet pertinents pour cette demande "
            "(choisis automatiquement ; le reste de ta mémoire reste "
            "chez toi, tu peux le consulter) :\n" + "\n".join(choisies))


if __name__ == "__main__":
    # L'épreuve de l'organe, quand on lance ce fichier.
    print("Épreuve du filtre dynamique...")
    bloc = souvenirs_pertinents("répare le lecteur et parle-moi du ciel")
    print(bloc if bloc else "(aucun souvenir joint)")
