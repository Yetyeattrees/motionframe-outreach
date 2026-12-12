"""Réglages de la prospection : pays ouverts, villes, métiers, seuils et chaînes à exclure.

Pour ouvrir un pays ou une ville, il suffit de modifier ce fichier (aucun secret ici).
"""

# Seuils de qualification (preuve de vrais clients et de budget)
MIN_RATING = 4.3
MIN_REVIEWS = 30

# Nombre maximum de recherches Google Places par lancement.
# Le gratuit couvre environ 1 000 recherches par mois avec nos champs : 30 par jour reste dedans.
MAX_SEARCHES_PER_RUN = 30
# Zéro dépense (décision d'Elias, 12 décembre 2026) : plafond mensuel de recherches Google Places
MAX_PLACES_PAR_MOIS = 900

# Métiers : nom interne (en français, pour les stats) -> requête par langue
METIERS = {
    "plombier":           {"fr": "plombier",               "en": "plumber"},
    "électricien":        {"fr": "électricien",            "en": "electrician"},
    "couvreur":           {"fr": "couvreur",               "en": "roofer"},
    "chauffagiste":       {"fr": "chauffagiste",           "en": "HVAC contractor"},
    "paysagiste":         {"fr": "paysagiste",             "en": "landscaper"},
    "menuisier":          {"fr": "menuisier",              "en": "carpenter"},
    "garage auto":        {"fr": "garage automobile",      "en": "auto repair shop"},
    "déménageur":         {"fr": "déménageur",             "en": "moving company"},
    "nettoyage":          {"fr": "entreprise de nettoyage", "en": "cleaning service"},
    "restaurant":         {"fr": "restaurant",             "en": "restaurant"},
    "peintre":            {"fr": "peintre en bâtiment",    "en": "house painter"},
    "maçon":              {"fr": "maçon",                  "en": "masonry contractor"},
    "carreleur":          {"fr": "carreleur",              "en": "tile contractor"},
    "chambre d'hôtes":    {"fr": "chambre d'hôtes",        "en": "bed and breakfast"},
    "gîte":               {"fr": "gîte",                   "en": "vacation rental cottage"},
    "traiteur":           {"fr": "traiteur",               "en": "caterer"},
    # Barbiers, coiffeurs, instituts retirés le 1er décembre 2026 (Elias) : Planity leur suffit.
}

# Pays ouverts. Choix du 1er décembre 2026 : France et États-Unis d'abord.
# Pour ajouter le Royaume-Uni, le Canada ou l'Australie : copier un bloc et mettre enabled True.
PAYS = {
    "FR": {"enabled": True, "langue": "fr",
           # 1er décembre 2026 : la France donne le plus d'entreprises sans site, on élargit
           "villes": ["Lyon", "Bordeaux", "Nantes", "Aix-en-Provence", "Toulouse", "Montpellier", "Rennes",
                      "Strasbourg", "Lille", "Nice", "Grenoble", "Annecy", "Tours", "Angers", "Dijon", "Reims",
                      "La Rochelle", "Avignon", "Biarritz", "Perpignan"]},
    "US": {"enabled": True, "langue": "en",
           "villes": ["San Diego, CA", "Seattle, WA", "Boston, MA", "Minneapolis, MN",
                      # 3 décembre 2026 : les 4 premières villes sont épuisées, on élargit (hors États exclus)
                      "Portland, OR", "San Jose, CA", "Sacramento, CA", "Pasadena, CA", "Irvine, CA", "Bellevue, WA",
                      "Tacoma, WA", "Spokane, WA", "Boise, ID", "Salt Lake City, UT", "Madison, WI", "Milwaukee, WI",
                      "Ann Arbor, MI", "Pittsburgh, PA", "Philadelphia, PA", "Baltimore, MD", "Richmond, VA",
                      "Arlington, VA", "Providence, RI", "Stamford, CT", "New Haven, CT", "Albany, NY",
                      "Worcester, MA", "Reno, NV", "Omaha, NE", "Kansas City, MO", "St. Louis, MO", "Indianapolis, IN"]},
}

# États américains exclus (partenaire polonais)
US_ETATS_EXCLUS = ["TX", "FL", "GA", "NC", "OH", "TN", "AZ", "CO"]

# Noms de chaînes et franchises (en minuscules, comparés mot entier). Liste à compléter au fil de l'eau.
CHAINES = [
    # France
    "chem-dry", "chem dry", "motrio", "guinot", "certapro", "all my sons", "molly maid", "mr. rooter", "roto-rooter",
    "speedy", "midas", "norauto", "feu vert", "point s", "euromaster", "carglass", "vulco",
    "jean louis david", "franck provost", "dessange", "saint algue", "tchip", "camille albane",
    "guinot", "yves rocher", "body minute", "esthetic center", "l'orange bleue", "o2",
    # Agents de marques automobiles (le site vient de la marque)
    "opel", "renault", "peugeot", "citroën", "citroen", "toyota", "volkswagen", "ford",
    "demeco", "les déménageurs bretons", "france ménage",
    "mcdonald", "burger king", "kfc", "subway", "domino", "pizza hut", "o'tacos", "buffalo grill",
    "hippopotamus", "courtepaille", "flunch", "del arte", "la boucherie", "léon de bruxelles",
    "big mamma", "bistro régent", "pitaya", "sushi shop", "planet sushi", "le bistrot du boucher",
    # États-Unis
    "roto-rooter", "mr. rooter", "benjamin franklin plumbing", "mr. electric", "one hour heating",
    "aire serv", "service experts", "jiffy lube", "firestone", "pep boys", "meineke", "maaco",
    "valvoline", "goodyear", "midas", "great clips", "supercuts", "sport clips", "fantastic sams",
    "european wax", "drybar", "two men and a truck", "college hunks", "u-haul",
    "molly maid", "merry maids", "the cleaning authority", "chipotle", "starbucks", "olive garden",
    "applebee", "chili's", "panera", "denny's", "ihop", "wendy's", "taco bell", "five guys",
]

# Hébergeurs de "faux sites" : réseau social ou page gratuite = RÉSEAU_SOCIAL_SEUL
SOCIAUX = ["facebook.com", "fb.com", "instagram.com", "linktr.ee", "sites.google.com",
           "business.site", "tiktok.com", "yelp.com", "pagesjaunes.fr",
           "planity.com", "booksy.com", "treatwell.", "thefork.", "ubereats.com"]

# Sous-domaines gratuits = SITE_OBSOLÈTE
SOUS_DOMAINES_GRATUITS = ["wixsite.com", "jimdofree.com", "jimdosite.com", "e-monsite.com",
                          "webself.net", "site123.me", "weebly.com", "godaddysites.com"]

# ----- Envoi (Phase 5) -----
EXPEDITEUR = "Elias Dellai <elias@studio.motionframeagency.com>"
ADRESSE_POSTALE = {"fr": "Ahlmannsvej 48, 1, 6400 Sønderborg, Danemark",
                   "en": "Ahlmannsvej 48, 1, 6400 Sønderborg, Denmark"}
# Chauffe : 5 par jour la 1re semaine, +5 par semaine, 30 maximum
# Montée rapide (décision d'Elias, 2 décembre 2026) : 15 par jour dès le 2 décembre, +5 tous les 2 jours d'envoi, 30 max
# Décision d'Elias (12 décembre 2026) : 40 par jour le lundi 14, +5 par jour d'envoi, 60 maximum (moitié jour, moitié nuit)
CHAUFFE_DEBUT, CHAUFFE_PAS, CHAUFFE_MAX = 40, 5, 60
CHAUFFE_DEPART = "2026-12-14"       # premier jour à 40 (avant : 30 par jour)
# Cible "site vieux ou raté" (décision d'Elias, 2 décembre 2026) : 30 % des envois, 70 % pour les sans site
PART_SITE_VIEUX = 0.3
# Rattrapage ponctuel (jour -> envois en plus, minutes entre envois), ex. Mac en veille le 3 décembre 2026
# Jours exceptionnels hors lundi-jeudi : date -> créneaux autorisés (demande d'Elias, samedi 5 décembre 2026)
JOURS_EXCEPTIONNELS = {"2026-12-05": ["nuit"]}
RATTRAPAGE = {"2026-12-03": (5, 8)}
# Seuls les défauts concrets que le prospect peut constater comptent (un vieux copyright seul ne suffit pas)
DEFAUTS_FORTS = ("pas adapté au mobile", "pas de HTTPS", "sous-domaine gratuit")
MAX_AVIS_SITE_VIEUX = 1500          # au-delà, grosse maison (ex. Brasserie Georges) : pas notre cible
MODELE_REFONTE_VALIDE = True        # validé par Elias le 2 décembre 2026
# Décision d'Elias (2 décembre 2026) : le lien de la démo est toujours dans le 1er email (version A seule, fin du test A/B)
# Décision d'Elias (12 décembre 2026) : démo seulement pour les 10 meilleurs prospects du jour (5 FR, 5 US), les autres en B
VERSION_UNIQUE = ""
DEMOS_PAR_JOUR = {"FR": 5, "US": 5}
# Approbation automatique après contrôles (accord d'Elias le 7 décembre 2026 : "j'approuve tout pour la semaine")
AUTO_APPROBATION_JUSQUAU = "2026-12-24"   # prolongé par Elias le 12 décembre 2026
# Le plafond est partagé en deux créneaux : moitié "jour" (Europe), moitié "nuit" (US, CA, AU, heure de Paris)
CRENEAU_PAR_PAYS = {"FR": "jour", "UK": "jour", "US": "nuit", "CA": "nuit", "AU": "nuit"}
JOURS_PAR_PALIER = 1                # +5 à chaque jour d'envoi
MINUTES_ENTRE_ENVOIS = (6, 14)      # écart tiré au hasard entre deux envois (jamais réguliers, jamais groupés)
JOURS_ENVOI = [0, 1, 2, 3]          # lundi à jeudi
HEURES_ENVOI = (9, 17)              # heures de bureau, heure locale du prospect
SEUIL_REBONDS = 0.03                # 3 % sur 7 jours : arrêt automatique
JOURS_AVANT_RELANCE = 4
# Pays où le cold email est autorisé (voir playbook, Règles par pays)
PAYS_EMAIL = ["FR", "US", "UK", "CA", "AU"]
# Fuseau horaire par ville (heure locale du prospect)
FUSEAUX = {"Lyon": "Europe/Paris", "Bordeaux": "Europe/Paris", "Nantes": "Europe/Paris",
           "Aix-en-Provence": "Europe/Paris", "San Diego": "America/Los_Angeles",
           "Seattle": "America/Los_Angeles", "Boston": "America/New_York", "Minneapolis": "America/Chicago"}
FUSEAU_PAR_PAYS = {"FR": "Europe/Paris", "UK": "Europe/London", "US": "America/New_York",
                   "CA": "America/Toronto", "AU": "Australia/Sydney"}
