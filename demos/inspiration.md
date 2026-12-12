# Sources d'inspiration pour les modèles de démo (Phase 4)

Liste donnée par Elias le 1er décembre 2026. Les liens marqués "à confirmer" sont à vérifier : Elias peut coller l'URL exacte.

## Galeries de sites (structure, mise en page)
| Site | Lien | Usage pour nos démos |
|---|---|---|
| Dribbble | https://dribbble.com | Idées visuelles. Souvent trop "concours" pour un artisan. |
| Mobbin (Discover sites) | https://mobbin.com | Vrais écrans de sites en production, bon pour le mobile. |
| Web Design Inspiration | https://www.webdesign-inspiration.com (à confirmer) | Galerie récente, filtrer par secteur. |
| Siteinspire | https://www.siteinspire.com | Sites sobres, bon niveau typographique. |
| One Page Love | https://onepagelove.com | Sites d'une page : exactement notre format. |
| Minimal Gallery | https://minimal.gallery | Sobriété, chargement léger. |
| SiteSee | https://sitesee.co (à confirmer) | Galerie généraliste. |
| Galerie "Animation Websites" (2141 sites) | à confirmer | Animations : à doser, voir règle plus bas. |
| MotionSites AI | à confirmer | Modèles premium générés par IA. |
| Refero Styles (DESIGN.md examples) | https://styles.refero.design (à confirmer) | Fichiers de style prêts pour un agent IA. |
| Details.so | https://details.so (à confirmer) | Détails d'interface. |

## Composants et animation (code)
| Site | Lien | Usage pour nos démos |
|---|---|---|
| CollectUI | https://collectui.com | Idées de composants (formulaire de devis, avis). |
| Motion UI | à confirmer | Sections marketing animées. |
| Anime.js | https://animejs.com | Bibliothèque d'animation JavaScript. |
| KokonutUI | https://kokonutui.com | Composants libres (React et Tailwind). |
| Blit UI | à confirmer | Graphiques : pas utile pour nos démos. |
| GSAP | https://gsap.com | Bibliothèque d'animation JavaScript. |

## Règles pour les démos (mises à jour par Elias le 1er décembre 2026)
Nos clients sont des artisans et des commerces : le site doit charger vite sur un vieux téléphone en 4G et donner envie d'appeler. On garde ce qui convertit (vitesse, bouton d'appel, avis, clarté), pas les effets de sites primés.

Inspiration :
- Préférée pour les détails d'interface : details.so.
- Mise en page : One Page Love (format de l'offre Essentiel), Minimal Gallery, SiteSee, Siteinspire, maxibestof.one, Lapa Ninja (par secteur), Dribbble.
- Composants : 21st.dev (proposer le MCP si utile), KokonutUI, Motion UI, CollectUI.
- Elias enverra des captures des pages qui lui plaisent.

Méthode :
- Pour chaque modèle, choisir un style adapté au métier (exemples sur styles.refero.design) et écrire demos/templates/<modèle>/DESIGN.md AVANT de coder.

Animation :
- GSAP en priorité, Anime.js en alternative. Un seul des deux par site, jamais les deux.
- Discrètes : apparition au défilement, compteur d'avis, bouton d'appel qui attire l'oeil.
- Respecter prefers-reduced-motion. Rien ne doit retarder l'affichage du contenu (script chargé en defer, contenu visible sans JavaScript).
- Contrôle : Lighthouse mobile, performance supérieure ou égale à 90.

Priorité du contenu : bouton d'appel toujours visible, avis Google, zone d'intervention, horaires, formulaire de devis.

## Hors démos
- Cold email : texte brut, aucune référence visuelle.
- Really Good Emails : plus tard, pour les newsletters des clients.
- Meta Ad Library : utile dès la Phase 2 pour remplir signal_budget (pubs actives = budget).
- Evil By Design : seulement les techniques honnêtes (preuve sociale, clarté, urgence réelle), jamais de manipulation.
