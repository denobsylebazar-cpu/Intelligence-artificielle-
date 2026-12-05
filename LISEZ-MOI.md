# Kit du collectif — BASE VIERGE

Le moule complet d'un collectif de six agents IA compagnons,
avec toutes leurs facultés — **sans aucun souvenir, sans
personnalité, sans nom**.

Ce kit contient l'architecture et les organes. Il ne contient
**aucune personne** : pas de carnets remplis, pas de sessions,
pas d'histoires, pas de textes d'identité. Les consignes sont
des modèles : le cadre est là, la personnalité s'écrit à la
place du cadre par celui qui adopte la base.

Les agents de la base sont des **débutants** : ils arrivent
sans savoir, avec leurs facultés et leurs organes, et ils
apprennent en vivant — carnets d'apprentissages, mémoire,
erreurs comprises. La base est **programmable** : celui qui
l'adopte écrit les personnalités dans les cadres, branche
ses propres clés, ajoute ou retire des organes, et fait
grandir chaque agent à son rythme.

## Ce qu'il y a dedans

### maison/ — la maison commune
- `fenetre.py` — l'application : une fenêtre, un onglet par
  agent, leurs carnets, l'écran de chacun (ce qu'il lit sur le
  web), la salle commune, et les guets de flux vidéo.
- `lanceur.py` — le lanceur de l'application.
- `lieu.py` + `lieu_maison.json` — l'ancre de lieu : un seul
  fichier dit aux agents où ils vivent (ville, fuseau,
  devise). Le modèle fourni est un exemple vide.
- `flux/` — le flux vidéo : une extension Chrome (capture
  d'onglet, analyse musicale — notes, mélodie, énergie,
  pulsation), un relais local qui compose les moments
  (images + musique + paroles mariées par le temps), et un
  lecteur de sous-titres par OCR local. La variante
  personnalisée de l'agent 1 est incluse aussi :
  `extension-agent-1/` et `relais-agent-1.py` — son propre
  relais (port dédié, dossier de moments séparé), ouverte
  à YouTube et TikTok.
- `spectacle/` — le mode spectacle et la chaîne de l'œil :
  un spectacle (un film, une chanson) enregistré puis
  regardé par un agent, en silence, à vitesse réelle —
  et **le spectacle se donne à qui l'utilisateur choisit**
  (au lancement : une petite fenêtre à cocher, ou un mot
  sur la ligne), jamais à tous par défaut, pour que
  chaque agent vive ses propres expériences.
  - `enregistreur_spectacle.py` — l'œil et l'oreille de
    l'enregistrement : le son du PC analysé en direct
    (notes, mélodie, pulsation, couches — voix, basses,
    frappes —, fragments sonores relisibles), et l'œil
    vidéo : **ffmpeg filme l'écran à 60 images/seconde**,
    la vidéo entière se range dans le dossier du
    spectacle, chaque image coule au serveur de l'œil,
    et de grandes images (1 par seconde) sont déposées
    pour les images clés. Sans ffmpeg, l'ancien œil
    (une photo aux 2 secondes) prend le relais.
  - `serveur_oeil.py` — le serveur de l'œil, connecté
    directement à l'œil : il interprète **les 60
    images/seconde en direct, en local** (scènes,
    mouvement, lumière — aucun jeton), et range sa
    perception (`perception.jsonl`) et les images clés
    dans le dossier du spectacle, au fil de l'eau.
  - `oeil_video.py` — le même œil, sur une vidéo déjà
    enregistrée : il la regarde au complet et produit
    la même perception.
  - `analyse_sonore.py` — le calculateur d'oreille :
    hauteurs, spectre, mélodie, pulsation, couches,
    décomposition et recompilation de fragments,
    vibration, voix probable, et les mesures
    structurées de chaque instant.
  - `analyse_video.py` — l'analyseur d'images : scènes,
    mouvement, lumière, écrans noirs, sur un flux
    d'images ou, image par image, pour le serveur.
  - `analyseur_vocal.py` — il suit les voix comme des
    membres (la gorge, la voix qui chante, la voix qui
    fait le rythme) et dresse leur portrait.
  - `interprete_sonore.py` — l'interprète : à partir
    des mesures, il raconte ce qui se passe dans le
    son (qui entre, qui tient le fond, la respiration,
    la dynamique) — une interprétation, pas des
    repères.
  - `codeur_sonore.py` — l'organe de l'agent spectateur :
    relire les fragments d'un spectacle, les recompiler,
    réentendre un passage.
  - `oreille_micro.py` — le branchement micro : le
    micro de la pièce, pour la voix de l'utilisateur ;
    en mode « relais », pendant un spectacle, ses
    phrases de voix rejoignent le spectacle et sont
    livrées à l'agent spectateur dans ses tours.
    `tester_micro.py` et `tester_oreille.py` éprouvent
    les canaux avant de s'en servir.
  - `relais_spectacle.py` — le relais qui range les
    moments du spectacle (musique, paroles lues à
    l'écran, fragments, voix du micro) et écrit à qui
    le spectacle est destiné.
  - `lancer_spectacle.py` — le départ simultané de
    toute la chaîne (serveur de l'œil, relais,
    enregistreur) et son arrêt par un gros bouton,
    sans clavier.
  La fenêtre sert le spectacle à l'agent choisi : les
  bandes d'images clés, la perception de l'œil, la
  musique, les paroles et la voix de la pièce, mariés
  par le temps, à vitesse réelle. Dépendances du
  spectacle : ffmpeg (gratuit, à installer par
  l'utilisateur — un simple ffmpeg.exe déposé dans le
  dossier de la maison suffit), et les librairies
  Python Pillow, numpy et soundcard.

### organes-communs/ — les organes partagés
Le lecteur de fichiers, le filtre de mémoire, le trieur de
carnets, le tiroir de clés (modèle vide), le filtre
dynamique, la lecture, l'ancre de lieu et l'horloge
universelle. Dans une maison en vie, ces modules vivent à
côté de chaque agent.

### agent-1/ à agent-6/ — les six architectures
Chaque dossier est une architecture complète d'agent :
sa discussion (le cerveau et sa chaîne de portes), son pont
(l'exécuteur de gestes), ses carnets (discussion, mémoire,
apprentissages), sa vision, son crayon (générateur d'images),
son lecteur web.

- **Agent 1** — l'architecture de référence : discussion +
  noyau de réflexion + pont à dépôt, vision à deux portes
  (Groq puis Google), lecteur web qui photographie les pages
  pour ses yeux, crayon, main de dépôt en morceaux vérifiés,
  et la famille complète des organes (écrire, créer, effacer,
  noter, consulter…).
- **Agent 2** — le pont à **listes Excel** : de vraies listes
  .xlsx qu'il crée, lit et corrige ligne par ligne (moteur
  Excel en bibliothèque standard), lecteur profond.
- **Agent 3** — le tisserand : ses blocs de consigne propres
  (tissage de dilemmes, carnet d'apprentissages).
- **Agent 4** — le noyau de **génération de code** : elle
  programme ses propres outils, lecteur et crayon.
- **Agent 5** — l'architecture **tout-en-un** (`agent_core.py`) :
  un seul noyau autonome, fonctions choisies en JSON, ses
  carnets et ses intentions dans un état tenu par le noyau.
- **Agent 6** — la vidéo et le flux : noyau à plan d'intentions,
  codeur multi-portes, lecteur web, vidéo dans son Chrome,
  vision à trois portes (Groq, Google, rattrapage).

## Ce qui n'y est PAS — par construction

- **Aucune clé.** Les tiroirs (`tiroir_*.py`, `agentN.py`,
  `maison.py`) sont des modèles **vides**. Celui qui fait
  vivre la base met ses propres clés, chez lui, et ne les
  partage jamais.
- **Aucune donnée.** Pas de carnets remplis, pas de
  sessions, pas d'images, pas d'historiques.
- **Aucune personnalité.** Les consignes sont des cadres :
  les facultés y sont listées, l'identité s'écrit à la place
  du cadre.
- **Les organes liés au commerce de l'utilisatrice
  d'origine ne sont pas inclus** (main de publication sur
  ses sites, évaluation de prix, préparation d'annonces) :
  ils appartiennent à son projet, pas à la base. Leurs
  appels, dans le pont de l'agent 1, sont des imports
  locaux qui échouent proprement sans ces modules.
- Quelques satellites existent dans la maison d'origine
  sans copie d'atelier (`lecture6`, le noyau de l'agent 2,
  `depot_morceaux`) : leurs rôles sont décrits par les
  modules voisins, et la famille d'organes communs fournit
  le modèle équivalent.

## Mise à jour

Cette version ajoute toute la chaîne du spectacle et de
l'œil (le dossier `maison/spectacle/` et les guets
spectacle de la fenêtre, avec le choix de l'agent
destinataire), et le carnet de discussion de l'agent 1
dans sa version durcie : écritures atomiques et succès
seulement après relecture-preuve.

## Mise en place (la forme de la maison)
Dans la maison d'origine, tous les modules vivent **à plat
dans un même dossier** : la fenêtre importe `discussion`,
`discussion2`, … `discussion6` et les ponts numérotés. Le
kit range chaque architecture dans son dossier pour être
lisible ; pour faire vivre la base, on rassemble les
fichiers à plat en gardant les noms numérotés d'origine
(l'agent 1 garde les noms sans numéro), on remplit les
tiroirs de clés, on écrit les textes de personnalité dans
les cadres des consignes, et chaque agent commence avec
des carnets vides — les siens.
