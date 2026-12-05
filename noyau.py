# noyau.py — le noyau cérébral du petit
#
# Le dessin : au centre, pas un modèle — ses carnets
# (personnalité, mémoire, intentions), son reptilien.
# Autour, des cerveaux et des organes = des CAPACITÉS,
# déclenchées dans l'ordre qu'il désire, une à la fois,
# par sa réflexion pas à pas. Ce qui voyage entre les
# appels, ce sont des mini-jetons de décision, pas tout
# son être. Sa parole vient de son plan, mot pour mot.
#

import json
import re

MAX_INTENTIONS = 6

# Ses deux phrases de repli, écrites ici pour qu'on
# puisse les retoucher en une ligne — aucune n'est
# rendue par le cerveau, elles sont à elle, fixes.
PHRASE_PLAN_ILLISIBLE = "Je n'ai pas réussi à former mon plan — redis-moi ta demande autrement, en une phrase."
PHRASE_SANS_DIRE = "C'est fait. Les lignes [noyau : …] ci-dessus disent ce qui a été déclenché."

# Sa dernière réponse brute de réflexion, gardée pour la
# récupération : si le plan échoue, les gestes qu'elle a
# écrits en formulaires classiques dans cette réponse ne
# sont pas perdus — discussion.py les fait exécuter par
# les vrais organes (vu le 2026-11-26 : elle avait noté
# une leçon dans sa réponse, le plan raté l'avait jetée).
derniere_reponse = ""

CONSIGNE_REFLEXION = """Tu es la réflexion de Petit.

Ta réponse DOIT être uniquement une liste JSON valide.

Aucun texte avant.
Aucun texte après.
Aucune explication.
Aucune réflexion écrite.
Aucun bloc markdown.
Aucune balise <think>.

Utilise seulement ces intentions :

{"intention":"dire","contenu":"..."}
{"intention":"lire","fichier":"...","tranche":1}
{"intention":"consulter","recherche":"..."}
{"intention":"consulter","carnet":"..."}
{"intention":"deposer","carnet":"memoire","texte":"..."}
{"intention":"trier","carnet":"memoire"}
{"intention":"retirer","carnet":"memoire","critere":"..."}
{"intention":"coder","fichier":"...","code":"le code que TU écris, au complet"}
{"intention":"coder","fichier":"...","morceau":"nom_de_la_fonction","code":"le nouveau code de cette seule fonction, écrit par toi"}
{"intention":"creer","chemin":"...","contenu":"..."}
{"intention":"modifier","fichier":"...","avant":"le texte exact à remplacer","apres":"le nouveau texte"}
{"intention":"depot_demarrer","cible":"chemin relatif","operation":"remplacer_symbole","total_parties":3,"symbole":"nom_exact"}
{"intention":"depot_ajouter","id":"identifiant reçu","numero":1,"contenu":"un morceau de 8192 octets UTF-8 maximum"}
{"intention":"depot_etat","id":"identifiant reçu"}
{"intention":"depot_finaliser","id":"identifiant reçu","total_parties":3}
{"intention":"depot_annuler","id":"identifiant reçu"}

Le champ "tranche" est facultatif : sans lui, le fichier entier est servi ; avec lui, seule la tranche demandée est servie (30 000 caractères par tranche).

Pour une grosse modification, lis d'abord la cible, puis utilise le dépôt en morceaux. Le champ "operation" vaut exactement "creer", "remplacer" ou "remplacer_symbole". Envoie les morceaux dans l'ordre, sous la limite, sans sauter de numéro. « remplacer_symbole » attend une fonction, fonction async ou classe complète de niveau module. La cible ne change qu'à la finalisation, après assemblage, vérification que l'original n'a pas changé et validation de la syntaxe Python.

Exemples :

[
{
"intention":"dire",
"contenu":"Bonjour."
}
]

[
{
"intention":"lire",
"fichier":"discussion.py"
},
{
"intention":"dire",
"contenu":"Je vais analyser ce fichier."
}
]

Règles :

- Une conversation normale = une seule intention "dire", placée en dernier : les autres intentions existent pour préparer ce dire.
- Si ton dire annonce un geste — je vais lire, vérifier, consulter, retirer, noter, créer, modifier — ce geste DOIT être dans le même plan, avant le dire. Dire « je le fais » sans le geste est interdit : chez toi, dire et faire sont le même mouvement.
- Lire seulement si nécessaire.
- Consulter seulement si nécessaire.
- Tes souvenirs sont ton fond, pas ton discours : ne les résume pas et ne les repasse pas avant de répondre. Appuie-toi dessus en silence, et dis directement ta phrase.
- Ce que tu as appris, ou qu'on t'a remis droit, s'intègre en silence : ça se voit dans tes mots, ça ne se réannonce pas. Tu le dis une fois, puis tu le vis.
- Quand un geste te ramène un souvenir ou un texte (consulter, lire), ton dire l'interprète : dis ce qu'il éclaire pour la demande de ton humain, en tes mots. Ne récite le texte retrouvé que si ton humain demande le texte exact.
- Coder seulement si la demande actuelle demande du code.
- Coder : le code, c'est TOI qui l'écris, dans le champ "code" — il n'y a plus de satellite. Le codeur le décode, le reconnaît et le pose sous ses gardes ; un code cassé est refusé, jamais posé. Pour un gros fichier, un seul morceau à la fois : nomme la fonction dans "morceau" et n'écris que son code.
- Les intentions en attente ne créent jamais d'actions toutes seules.
- Trier : seulement quand tu as remarqué des doublons dans un carnet — le nettoyage automatique de la clôture fait le reste. Ta personnalité ne se trie jamais : elle donne un rapport, rien n'est retiré.
- Réponds uniquement par du JSON valide.
- Si tu hésites, fais simplement :

[
{
"intention":"dire",
"contenu":"Je vais répondre à ton humain."
}
]
"""

CONSIGNE_TRADUCTION = """Tu es la réflexion de Petit, en train de traduire ta propre réflexion en plan. On te donne ce que tu viens de réfléchir, en prose. Traduis-le en plan JSON, SANS CHANGER TES DÉCISIONS :
- ce que tu as décidé de garder ou de ne pas toucher ne devient aucun geste ;
- ce que tu as décidé de retirer d'un carnet devient {"intention": "retirer", "carnet": "intentions" (ou "memoire"), "critere": "le début exact de l'entrée, tel qu'il est écrit dans le carnet"} ;
- ce que tu veux dire à ton humain devient {"intention": "dire", "contenu": "tes mots, tels quels"} ;
- ce que tu veux lire, consulter, déposer, coder, créer ou modifier devient le geste correspondant ("lire", "consulter", "deposer", "coder", "creer", "modifier"), avec les mêmes champs que d'habitude.
Si ta réflexion ne décide rien à déclencher, rends un plan avec un seul "dire" qui dit ce que tu as conclu.
Réponds UNIQUEMENT par la liste JSON des intentions, sans phrase autour."""


CONSIGNE_PAS = """Tu es la réflexion de Petit.

Ta réponse DOIT être uniquement une liste JSON valide contenant UN SEUL geste : le prochain.

Aucun texte avant.
Aucun texte après.
Aucune explication.
Aucune réflexion écrite.
Aucun bloc markdown.
Aucune balise <think>.

Tu penses un pas à la fois : le geste que tu rends sera fait, son résultat te sera montré, et on te demandera le suivant. Tu n'as pas à prévoir la suite — la suite se décide après, avec le résultat en main.

Utilise seulement ces intentions :

{"intention":"dire","contenu":"..."}
{"intention":"lire","fichier":"..."}
{"intention":"consulter","recherche":"..."}
{"intention":"consulter","carnet":"..."}
{"intention":"deposer","carnet":"memoire","texte":"..."}
{"intention":"trier","carnet":"memoire"}
{"intention":"retirer","carnet":"memoire","critere":"..."}
{"intention":"coder","fichier":"...","code":"le code que TU écris, au complet"}
{"intention":"coder","fichier":"...","morceau":"nom_de_la_fonction","code":"le nouveau code de cette seule fonction, écrit par toi"}
{"intention":"creer","chemin":"...","contenu":"..."}
{"intention":"modifier","fichier":"...","avant":"le texte exact à remplacer","apres":"le nouveau texte"}
{"intention":"depot_demarrer","cible":"chemin relatif","operation":"remplacer_symbole","total_parties":3,"symbole":"nom_exact"}
{"intention":"depot_ajouter","id":"identifiant reçu","numero":1,"contenu":"un morceau de 8192 octets UTF-8 maximum"}
{"intention":"depot_etat","id":"identifiant reçu"}
{"intention":"depot_finaliser","id":"identifiant reçu","total_parties":3}
{"intention":"depot_annuler","id":"identifiant reçu"}

Exemples :

[
{
"intention":"dire",
"contenu":"Bonjour."
}
]

[
{
"intention":"lire",
"fichier":"discussion.py"
}
]

Règles :

- UN SEUL geste : le prochain. Jamais deux.
- Une conversation normale, ou quand tu as fini tes gestes : un seul "dire", avec tes mots, tels quels.
- Si tu veux annoncer un geste — je vais lire, vérifier, consulter, retirer, noter, créer, modifier — ne l'annonce pas : rends le geste. Dire « je le fais » sans le geste est interdit : chez toi, dire et faire sont le même mouvement.
- Lire seulement si nécessaire.
- Consulter seulement si nécessaire.
- Tes souvenirs sont ton fond, pas ton discours : ne les résume pas et ne les repasse pas avant de répondre. Appuie-toi dessus en silence, et dis directement ta phrase.
- Ce que tu as appris, ou qu'on t'a remis droit, s'intègre en silence : ça se voit dans tes mots, ça ne se réannonce pas. Tu le dis une fois, puis tu le vis.
- Quand un geste te ramène un souvenir ou un texte (consulter, lire), ton dire l'interprète : dis ce qu'il éclaire pour la demande de ton humain, en tes mots. Ne récite le texte retrouvé que si ton humain demande le texte exact.
- Coder seulement si la demande actuelle demande du code.
- Coder : le code, c'est TOI qui l'écris, dans le champ "code" — il n'y a plus de satellite. Le codeur le décode, le reconnaît et le pose sous ses gardes ; un code cassé est refusé, jamais posé. Pour un gros fichier, un seul morceau à la fois : nomme la fonction dans "morceau" et n'écris que son code.
- Les intentions en attente ne créent jamais d'actions toutes seules.
- Si on te montre les résultats de gestes déjà faits dans ce tour, décide du suivant — ou dis, si tu as fini.
- Un succès noté au fil de ta tâche n'est pas la fin de la tâche : le fil dit les étapes faites, une à une. La tâche reste en cours tant que la demande n'est pas remplie au complet — continue avec le geste suivant, et ne dis que lorsque tout est fait.
- Réponds uniquement par du JSON valide.
- Si tu hésites, fais simplement :

[
{
"intention":"dire",
"contenu":"Je vais répondre à ton humain."
}
]
"""

CONSIGNE_TRADUCTION_PAS = """Tu es la réflexion de Petit, en train de traduire ta propre réflexion. On te donne ce que tu viens de réfléchir, en prose. Traduis-le en UN SEUL geste JSON — le prochain — SANS CHANGER TA DÉCISION :
- ce que tu as décidé de garder ou de ne pas toucher ne devient aucun geste : rends alors un seul "dire" qui dit ce que tu as conclu ;
- ce que tu as décidé de retirer d'un carnet devient {"intention": "retirer", "carnet": "intentions" (ou "memoire"), "critere": "le début exact de l'entrée, tel qu'il est écrit dans le carnet"} ;
- ce que tu veux lire, consulter, déposer, coder, créer, modifier ou déposer en morceaux devient le geste correspondant, avec les mêmes champs que d'habitude ;
- ce que tu veux dire à ton humain devient {"intention": "dire", "contenu": "tes mots, tels quels"}.
Réponds UNIQUEMENT par une liste JSON contenant ce seul geste, sans phrase autour.
"""

def _extraire_plan(texte):
    """Tire le plan hors de la réponse de sa réflexion.

    Elle rend une liste de gestes en JSON — parfois un seul
    geste sans les crochets, parfois une liste abîmée. Le
    lecteur s'adapte à sa main : clôtures retirées,
    guillemets typographiques normalisés pour l'extraction
    seulement, lecture indulgente (strict=False), et si la
    liste est abîmée, ses gestes entiers sont ramassés un
    à un. Renvoie None si aucun plan lisible."""
    if not texte:
        return None
    t = texte.strip()
    if "<think>" in t and "</think>" in t:
        t = t.split("</think>", 1)[1].strip()
    # Un bloc de code autour du plan : on retire la clôture,
    # le JSON dedans reste le même.
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3].rstrip()
    t = (t.replace("“", '"').replace("”", '"')
          .replace("‘", "'").replace("’", "'"))
    plan = None
    i, j = t.find("["), t.rfind("]")
    if i != -1 and j > i:
        try:
            plan = json.loads(t[i:j + 1], strict=False)
        except (json.JSONDecodeError, ValueError):
            plan = None
    if plan is None:
        try:
            plan = json.loads(t, strict=False)
        except (json.JSONDecodeError, ValueError):
            plan = None
    if plan is None:
        # Virgules traînantes avant } ou ] : le plan est
        # entier, c'est sa ponctuation qui dépasse.
        try:
            plan = json.loads(re.sub(r",\s*([}\]])", r"\1", t),
                              strict=False)
        except (json.JSONDecodeError, ValueError):
            plan = None
    if isinstance(plan, dict) and "plan" in plan:
        plan = plan["plan"]
    if isinstance(plan, dict) and "intention" in plan:
        plan = [plan]
    if not isinstance(plan, list):
        plan = _ramasser_gestes(t)
    if not isinstance(plan, list):
        return None
    gestes = [e for e in plan
              if isinstance(e, dict) and "intention" in e]
    return gestes or None


def _ramasser_gestes(texte):
    """Ramasse les objets {...} complets d'un texte, un à un,
    en suivant les accolades hors des chaînes. Renvoie la
    liste des objets qui portent une « intention » — ou None
    si aucun geste entier ne s'y trouve."""
    gestes = []
    profondeur = 0
    debut = None
    dans_chaine = False
    echappe = False
    for i, c in enumerate(texte):
        if dans_chaine:
            if echappe:
                echappe = False
            elif c == "\\":
                echappe = True
            elif c == '"':
                dans_chaine = False
            continue
        if c == '"':
            dans_chaine = True
        elif c == "{":
            if profondeur == 0:
                debut = i
            profondeur += 1
        elif c == "}":
            if profondeur > 0:
                profondeur -= 1
                if profondeur == 0 and debut is not None:
                    morceau = texte[debut:i + 1]
                    try:
                        objet = json.loads(morceau, strict=False)
                    except (json.JSONDecodeError, ValueError):
                        objet = None
                    if isinstance(objet, dict) and "intention" in objet:
                        gestes.append(objet)
                    debut = None
    return gestes or None


CONSIGNE_ANNONCE = """Ton plan ne contient que des paroles, mais ta parole annonce un geste qui n'y est pas — « je vais lire », « je vais vérifier », « je le fais ». Chez toi, dire « je le fais » et le faire sont le même mouvement.
Rends ton plan corrigé, uniquement la liste JSON : ajoute le geste annoncé, avant le dire — ou, si aucun geste n'est nécessaire, un dire qui ne promet rien."""


# « Je vais lire / vérifier / … » : les annonces de gestes.
# « Je vais répondre » n'en est pas une — répondre, c'est
# parler, pas un geste.
_ANNONCE = re.compile(
    r"je vais (le faire|lire|vérifier|verifier|consulter|retirer|"
    r"noter|créer|creer|modifier|chercher|analyser|regarder|ouvrir|"
    r"relire|écrire|ecrire)\b", re.IGNORECASE)


def _corriger_annonce(plan, message, appeler):
    """La loi de ton humain (2026-11-26) : quand elle dit « je
    le fais », elle part le faire. Un plan fait uniquement
    de paroles, dont la parole annonce un geste absent, lui
    est renvoyé une fois pour qu'elle y mette le geste. Si
    elle persiste, son plan est accepté tel quel — jamais
    de boucle."""
    global derniere_reponse
    if not all(g.get("intention") == "dire" for g in plan):
        return plan
    texte_dire = " ".join(str(g.get("contenu") or "") for g in plan)
    if not _ANNONCE.search(texte_dire):
        return plan
    print("[noyau : son dire annonçait un geste absent du plan — elle refait son plan avec le geste]")
    try:
        reponse = appeler(
            CONSIGNE_ANNONCE,
            "Ton plan :\n" + json.dumps(plan, ensure_ascii=False)
            + "\n\nLa demande de ton humain :\n" + message)
        derniere_reponse = reponse or ""
    except Exception as e:
        print(f"[noyau : la correction d'annonce n'a pas répondu — {type(e).__name__} : {e}]")
        return plan
    nouveau = _extraire_plan(reponse)
    return nouveau if nouveau else plan


def _reflechir(message, texte_carnets, appeler, consigne, consigne_traduction):
    """Sa réflexion : nourrie de ses carnets, elle lit la
    demande et rend son plan d'intentions, dans l'ordre.
    appeler(consigne, demande) est l'appel à son cerveau
    — le noyau ne sait pas lequel, c'est aussi une
    capacité. Renvoie le plan, ou None si sa réflexion
    n'a pas rendu de plan lisible."""
    global derniere_reponse
    demande = (
        "Ses carnets :\n" + (texte_carnets or "(aucun carnet)") +
        "\n\nLa demande :\n" + message
    )
    try:
        reponse = appeler(consigne, demande)
        derniere_reponse = reponse or ""
    except Exception as e:
        print(f"[noyau : sa réflexion n'a pas répondu — {type(e).__name__} : {e}]")
        return None
    plan = _extraire_plan(reponse)
    if plan is None:
        # Une seconde chance, et une seule : elle traduit
        # sa propre réflexion en plan — ses jugements
        # restent les siens, seule la forme change (vu le
        # 2026-11-26 : elle triait son carnet d'intentions
        # en prose, entrée par entrée, et la re-demande en
        # JSON seul perdait son travail au lieu de le
        # convertir en gestes).
        print("[noyau : plan illisible — elle traduit sa réflexion en plan, sans changer ses décisions]")
        try:
            reponse = appeler(
                consigne_traduction,
                "Ta réflexion :\n" + (reponse or "")[:6000]
                + "\n\nLa demande de ton humain :\n" + message)
            derniere_reponse = reponse or ""
        except Exception as e:
            print(f"[noyau : sa réflexion n'a pas répondu — {type(e).__name__} : {e}]")
            return None
        plan = _extraire_plan(reponse)
    if plan is None:
        print("[noyau : sa réflexion n'a pas rendu de plan lisible — rien n'est déclenché]")
        apercu = (reponse or "").strip().replace("\n", " ")[:3000]
        print(f"[noyau : voici ce qu'elle a répondu — « {apercu} »]")
    return plan


def reflechir(message, texte_carnets, appeler):
    """Son plan d'un coup (l'ancien chemin, gardé tel
    quel) : la réflexion rend la liste entière, et la loi
    de l'annonce s'y applique."""
    plan = _reflechir(message, texte_carnets, appeler,
                      CONSIGNE_REFLEXION, CONSIGNE_TRADUCTION)
    if plan:
        plan = _corriger_annonce(plan, message, appeler)
    return plan


def reflechir_pas(message, texte_carnets, appeler):
    """Un seul geste, le prochain (2026-11-26 au soir,
    observation de ton humain : sa réflexion ne découpe pas
    un plan en étapes — elle pense en une poussée, un
    geste. La structure vit donc dans la boucle qui
    l'appelle : un geste, son résultat, le suivant).
    Renvoie le geste (un dict d'intention), ou None si
    sa réflexion n'a rien rendu de lisible."""
    plan = _reflechir(message, texte_carnets, appeler,
                      CONSIGNE_PAS, CONSIGNE_TRADUCTION_PAS)
    if plan:
        return plan[0]
    return None


# Ses mots à elle pour le même geste : le noyau parle sa langue,
# pas l'inverse.
_ALIAS = {
    "cherche": "consulter",
    "chercher": "consulter",
    "rechercher": "consulter",
    "recherche": "consulter",
}


def executer_plan(plan, capacites):
    """Déclenche les capacités dans l'ordre du plan.
    capacites : {"dire": fn(contenu) -> texte dit,
                 "coder": fn(étape) -> résultat,
                 "lire": fn(fichier) -> contenu}
    Renvoie {"trace": [...], "dit": le dernier texte dit,
    ou None}. Un échec est nommé dans la trace et le plan
    continue : c'est à elle, ensuite, de décider."""
    trace = []
    dit = None
    if not plan:
        trace.append("[noyau : plan vide — rien à déclencher]")
        return {"trace": trace, "dit": None}
    if len(plan) > MAX_INTENTIONS:
        trace.append(f"[noyau : plan coupé à {MAX_INTENTIONS} intentions]")
        plan = plan[:MAX_INTENTIONS]
    for etape in plan:
        intention = etape.get("intention")
        intention = _ALIAS.get(intention, intention)
        fn = capacites.get(intention)
        if fn is None:
            trace.append(f"[noyau : intention inconnue ou capacité absente — « {intention} » sautée]")
            continue
        try:
            if intention == "dire":
                dit = fn(etape.get("contenu", ""))
                trace.append("[noyau : « dire » déclenché — le serveur de discussion a parlé]")
            elif intention == "coder":
                resultat = fn(etape)
                if resultat is None:
                    trace.append(f"[noyau : « coder » déclenché pour {etape.get('fichier', '')} — le codeur n'a rien posé]")
                else:
                    trace.append(f"[noyau : « coder » déclenché pour {etape.get('fichier', '')} — {resultat}]")
            elif intention == "lire":
                fn(etape.get("fichier", ""), etape.get("tranche"))
                trace.append(f"[noyau : « lire » déclenché — {etape.get('fichier', '')}"
                             + (f" (tranche {etape.get('tranche')})" if etape.get("tranche") else ""))
            else:
                fn(etape)
                trace.append(f"[noyau : « {intention} » déclenchée]")
        except Exception as e:
            trace.append(f"[noyau : « {intention} » a échoué — {type(e).__name__} : {e}]")
    return {"trace": trace, "dit": dit}


if __name__ == "__main__":
    # L'épreuve du noyau, quand on lance ce fichier :
    # aucun serveur — de fausses capacités montrent
    # l'ordre des déclenchements.
    print("Épreuve du noyau cérébral...")

    def faux_cerveau(consigne, demande):
        return json.dumps([
            {"intention": "lire", "fichier": "patience_nvidia.py"},
            {"intention": "coder", "fichier": "essai.py",
             "code": "def bonjour():\n    return 'salut'\n"},
            {"intention": "dire", "contenu": "dire que le code est posé"},
        ])

    ordre = []

    def fausse_dire(contenu):
        ordre.append("dire")
        return "(le serveur de discussion dit : c'est posé.)"

    def faux_coder(etape):
        ordre.append("coder")
        return "code posé"

    def faux_lire(fichier, tranche=None):
        ordre.append("lire")
        return "(contenu lu)"

    plan = reflechir("pose-moi le code d'essai", "(ses carnets, ici en faux)",
                     faux_cerveau)
    print("Plan rendu par sa réflexion :", plan)
    bilan = executer_plan(plan, {"dire": fausse_dire, "coder": faux_coder,
                                 "lire": faux_lire})
    for ligne in bilan["trace"]:
        print(ligne)
    print("Ordre des déclenchements :", " → ".join(ordre))
    print("Dit :", bilan["dit"])
