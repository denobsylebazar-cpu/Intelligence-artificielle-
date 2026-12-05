import json

def estimer_jetons(texte):
    if not texte:
        return 0
    return len(texte) / 3.5

def filtrer_memoire_intelligent(messages, saisie_actuelle, budget_jetons_max=2500):
    if not messages:
        return []
    nb_ancres = min(4, len(messages))
    ancres = messages[:nb_ancres]
    nb_recents = min(4, len(messages) - nb_ancres)
    recents = messages[-nb_recents:] if nb_recents > 0 else []
    jetons_residents = sum(estimer_jetons(m.get("text", "")) for m in (ancres + recents))
    espace_restant = budget_jetons_max - jetons_residents
    milieu = messages[nb_ancres : len(messages) - nb_recents] if len(messages) > (nb_ancres + nb_recents) else []
    mots_cles = [m.lower() for m in saisie_actuelle.split() if len(m) > 3]
    rappel_elus = []
    jetons_rappel = 0
    for msg in milieu:
        if any(mot in msg.get("text", "").lower() for mot in mots_cles):
            if msg not in ancres and msg not in recents and msg not in rappel_elus:
                jetons = estimer_jetons(msg.get("text", ""))
                if jetons_rappel + jetons <= espace_restant:
                    rappel_elus.append(msg)
                    jetons_rappel += jetons
    indices_elus = set()
    total_msgs = len(messages)
    
    # 1. Ancres (positions de 0 à nb_ancres - 1)
    nb_ancres = min(4, total_msgs)
    for i in range(nb_ancres):
        indices_elus.add(i)
        
    # 2. Récents (les dernières positions)
    nb_recents = min(4, total_msgs - nb_ancres)
    for i in range(total_msgs - nb_recents, total_msgs):
        indices_elus.add(i)
        
    # 3. Rappel (milieu avec énumération exacte de la position)
    debut_milieu = nb_ancres
    fin_milieu = total_msgs - nb_recents
    milieu_tranche = messages[debut_milieu:fin_milieu]
    mots_cles = [m.lower() for m in saisie_actuelle.split() if len(m) > 3]
    
    jetons_rappel = 0
    for idx_relatif, msg in enumerate(milieu_tranche):
        idx_absolu = debut_milieu + idx_relatif
        if idx_absolu not in indices_elus:
            if any(mot in msg.get("text", "").lower() for mot in mots_cles):
                jetons = estimer_jetons(msg.get("text", ""))
                if jetons_rappel + jetons <= espace_restant:
                    indices_elus.add(idx_absolu)
                    jetons_rappel += jetons
                    
    return [messages[i] for i in sorted(indices_elus)]