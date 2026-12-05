# identite.py — l'identité technique du petit :
# l'adresse de son cerveau Google et sa clé.
#
# C'est l'humain qui remplit la clé, ici, et nulle part
# ailleurs. Ce fichier ne se partage pas.

MODELE_GOOGLE = "gemini-3.5-flash-lite"

adresse = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    + MODELE_GOOGLE
    + ":generateContent"
)

# Ta clé Google : gratuite, sans carte, sur Google
# AI Studio (aistudio.google.com → « Get API key »).
cle = ""
