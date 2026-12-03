# Style maison Studio Bethel — appris sur un film livré

Sources : deux **rendus livrés**, analysés image par image le 03/12/2026 :
- mariage Dakou (28/09/2024), « WEDDING DAKOU », 19 min 21 s, plus l'export XML de son projet ;
- mariage Nancy & David (mai 2025, sur deux jours), « Wedding Nancy & David », 23 min 20 s.
Le rendu fait foi. L'export XML (30 min, 24 i/s) contient d'anciennes versions et des plans hors film : ne pas s'en servir pour les durées.

À lire à l'étape 5, avant d'écrire `plan.json`.

## Décisions de l'équipe (03/12/2026)

- **Timeline en 25p** pour tout.
- **Durée** : viser **15 min**. Si la matière est riche et colle au mood board : **20 min**, **25 min grand maximum**. Un film pas trop long mais complet.
- **Les témoignages font maintenant partie du film** (ils manquaient dans le film Dakou, monté avant le brief).

## Ce que montrent les films livrés

| Mesure | Valeur |
|---|---|
| Durée | Dakou 19:21 · Nancy & David 23:20, 25 i/s |
| Plans | environ 305 · environ 395 |
| Durée médiane d'un plan | **2 à 2,4 s** : 1,4 à 2 s pour préparatifs et fête, 3 à 4 s pendant les cérémonies |
| Ralentis | environ 2 plans sur 3 ; le 100p est passé à 25 % |
| Pistes | la parole sur la piste 1, les ralentis par-dessus |
| Transitions | **coupes franches** ; ouverture en fondu depuis le noir |
| Zooms | **lentes poussées** (zoom avant progressif) sur les ralentis de détails et de visages ; **recadrages serrés** (« punch-in ») en coupe dans les longues prises de parole pour relancer le plan |
| Son | musique continue, plusieurs morceaux qui s'enchaînent ; la parole passe au premier plan pendant les discours ; quelques sons d'ambiance (cloches) |

## Déroulé du film Dakou (ordre chronologique)

| Partie | Minutes | Durée | Contenu |
|---|---|---|---|
| Ouverture et préparatifs | 0:00 → 1:10 | 1:10 | fondu depuis le noir, bouquet, coiffure et maquillage de la mariée, robe, chaussures et alliances, le marié |
| Mairie | 1:10 → 3:05 | 1:55 | arrivée, mariés au bureau, réactions des familles et des invités, signatures, photo de groupe |
| Église | 3:05 → 6:25 | 3:20 | entrée dans l'église, chorale, prise de parole au pupitre, bénédiction, échange des vœux, bisou, signatures, sortie |
| Décor et cocktail | 6:25 → 7:40 | 1:15 | cortège, panneau de date, candy bar, tables, enfants, cocktail du soir |
| Entrée à la réception | 7:40 → 10:05 | 2:25 | entrée des mariés et du cortège en dansant |
| Discours | 10:05 → 15:20 | 5:15 | long discours d'un ami (coupé de réactions des mariés), discours du témoin, câlins et toasts |
| Fête | 15:20 → 18:35 | 3:15 | buffet, danses du cortège, piste de danse, enfants |
| Final | 18:35 → 19:21 | 0:45 | cadeau (portrait), gâteau, champagne |

## Déroulé du film Nancy & David (deux jours)

| Partie | Minutes | Contenu |
|---|---|---|
| Préparatifs jour 1 | 0:00 → 1:25 | chaussures, peignoir « Bride », maquillage, robe, le marié |
| Arrivée | 1:25 → 2:10 | voiture des mariés, bâtiment de la mairie |
| Mairie | 2:10 → 4:45 | entrée avec le père, échange, **prise de parole de la mariée au micro**, bisou, signatures, sortie |
| Séance photo du couple | 4:45 → 6:50 | mur de roses, piano, salon, jardin (échecs géants) |
| Préparatifs jour 2 | 6:50 → 10:00 | robe accrochée, bague, maquillage, **émotion (larmes)**, chaussures dédicacées, le marié s'habille, accolade du père, demoiselles d'honneur, panneau « Nancy & David » |
| Entrée du cortège | 10:00 → 11:50 | chanteur, entrée du marié, garçons d'honneur, enfants |
| Cérémonie en extérieur | 11:50 → 17:50 | entrée de la mariée sous les pétales, vœux, alliances ; **montage alterné** avec la séance photo de nuit du couple et les réactions du marié |
| Soirée | 17:50 → 21:50 | entrée en dansant, danses, discours du père au micro |
| Gâteau et final | 21:50 → 23:20 | gâteau, fontaines d'étincelles, fondu au noir |

## Ce que les deux films ont en commun

- **Ouverture sur les détails** des préparatifs (fleurs, chaussures, robe), en fondu depuis le noir : pas de bande-annonce au début.
- **Chronologie stricte** ; pour un mariage sur deux jours, un bloc complet par jour.
- **Fin sur le gâteau** (champagne ou étincelles) et un fondu au noir.
- Les **paroles des mariés** (mairie, vœux) sont gardées et coupées de réactions.
- La **séance photo du couple** sert soit de section à part, soit d'inserts posés sur les vœux (montage alterné).
- Ni témoignages, ni titres à l'image : les témoignages sont à ajouter (décision du 03/12).

## Modèle BSW à appliquer (témoignages inclus)

| # | Section | Base 15 min | Version riche 20 min | Couleur du marqueur |
|---|---|---|---|---|
| 1 | Ouverture et préparatifs | 1:00 | 1:30 | Blue |
| 2 | Mairie | 1:30 | 2:00 | Green |
| 3 | Cérémonie religieuse | 2:30 | 3:15 | Yellow |
| 4 | Décor et cocktail | 0:45 | 1:00 | Cyan |
| 4b | Séance photo du couple (si elle existe) | 1:00 | 2:00 | Sky |
| 5 | Entrée à la réception | 1:30 | 2:00 | Orange |
| 6 | **Témoignages** | 2:00 | 2:30 | Purple |
| 7 | Discours | 2:30 | 3:30 | Pink |
| 8 | Fête et danses | 2:15 | 3:00 | Lemon |
| 9 | Gâteau, cadeaux, final | 1:00 | 1:15 | Red |
| | **Total** | **15:00** | **20:00** | |

La séance photo, quand elle existe, prend son temps sur les autres sections (décor, fête) pour rester dans la durée visée. Pour un mariage sur deux jours, répéter préparatifs et cérémonie pour chaque jour et viser plutôt 20 min.

Au-delà de 20 min (25 max) : seulement si le monteur le valide, en allongeant d'abord les témoignages, les discours forts et les surprises.

Placement des témoignages : un bloc à part (section 6), **et** une ou deux phrases fortes reprises dans l'ouverture ou le final, posées sur des ralentis.

## Règles de montage

1. Timeline **25p**. Le 100p devient un ralenti à 25 % ; le 50p sans parole un ralenti à 50 % ; le 50p avec parole reste à vitesse réelle.
2. Parties musicales (préparatifs, décor, entrée, fête, final) : plans de **1,5 à 3 s**, surtout des ralentis.
3. Prises de parole (mairie, vœux, discours, témoignages) : la parole sur la piste 1 ; **couper le plan large par des réactions** (mariés, parents) et des ralentis sur la piste 2 toutes les 5 à 10 s environ. Garder en entier les vœux et la parole des mariés à la mairie.
4. Discours longs : garder le cœur (rires, émotion, anecdote), raccourcir le reste. Les invités venus de loin et leurs anecdotes passent en priorité.
5. Coupes franches. Fondu depuis le noir au tout début, fondu au noir à la fin.
6. Zooms : proposer dans le rapport les plans où le monteur peut ajouter une poussée lente (ralentis de détails, visages) ou un recadrage serré (longues paroles). Le skill ne les anime pas encore.
7. Musique : une suite de morceaux, un par grande partie (douce pour préparatifs et cérémonie, festive pour entrée et fête, émouvante pour le final), à proposer au monteur.
8. Respecter la chronologie de la journée.
9. Ouvrir sur les détails des préparatifs, pas sur un résumé.
10. Pendant les vœux, on peut alterner la parole avec des ralentis de la séance photo du couple et des gros plans de réaction.
11. Garder les moments d'émotion forte (larmes, accolade du père, surprise) même courts.
