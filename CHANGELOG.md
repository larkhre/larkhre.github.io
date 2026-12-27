# Historique des versions

## 12 — Défie ton code (décembre 2026)
- **`defie(ma_fonction)`** : Larkhré appelle ta fonction avec 1000 valeurs pour casser tes promesses (`promet`).
  S'il y arrive, il cherche ensuite le cas le plus simple : « cassée avec age(7064)… le cas le plus simple : age(2027) ».
- **`defie(ma_fonction, 1900..2026)`** : tu donnes les valeurs possibles, un intervalle ou une liste par paramètre.
  S'il y en a peu, Larkhré les essaie **toutes**.
- **`defie(ma_fonction, 5000)`** ou **`defie(ma_fonction, 5000, 0..10, 0..10)`** : choisir le nombre d'essais (100000 au plus).
- `defie` renvoie `vrai` ou `faux`. Pendant le défi, `vox` se tait, et les variables du programme sont remises en place après.
- Avec `graine(n)`, le défi est le même à chaque fois, et le même sur les deux moteurs.
- **Corrigé** : `0.1 + 0.2` s'affichait `0.30000000000000004` avec `pip install larkhre`, mais `0.3` dans le playground.
  Les deux affichent maintenant `0.3` (10 décimales au plus). C'est `defie` qui a révélé cette différence.
- Pas encore disponible dans les programmes traduits en Python (`--traduire`).
- Tests : 74 programmes vérifiés sur les deux moteurs.

## 11.9 — Les promesses (décembre 2026)
- **`promet condition`** : tu écris ce qui doit toujours être vrai. Si c'est faux, le programme s'arrête et
  l'erreur dit quoi, avec quelles valeurs et dans quel appel :
  « promesse non tenue : a >= 0, mais a vaut -974, dans age(3000) ».
- **`promet condition, "explication"`** ajoute ta propre phrase. Elle n'est calculée que si la promesse est cassée.
- Une promesse non tenue se rattrape avec `essaie` / `rattrape`, comme les autres erreurs.
- `promet` n'est un mot-clé qu'en début d'instruction : un ancien programme qui a une variable `promet` marche encore.
- Traduit aussi par `larkhre --traduire`. Pas encore disponible dans le mode Python.
- Nouvel exemple « Les promesses » dans le playground et dans `exemples/promesses.laz`.
- C'est une vérification pendant l'exécution, pas une preuve : une promesse n'est contrôlée que si le programme y passe.
- Tests : 70 programmes vérifiés sur les deux moteurs.

## 11.8.1 — La documentation relue par un agent IA (décembre 2026)
- **`proba(q)`** renvoie la probabilité que le qubit `q` vaille 1 (entre 0 et 1, arrondie à 4 décimales).
- **`LARKHRE_POUR_IA.md`** complété après un essai réel : un agent IA n'ayant lu que ce fichier a écrit
  trois programmes quantiques justes du premier coup, et a signalé ce qu'il avait dû deviner. Le document
  précise maintenant la convention des rotations, l'état après une mesure, la place de `graine`,
  l'erreur de `exporte_qasm(2)` avec des portes conditionnelles et la liste fermée des portes, et il
  gagne un exemple quantique complet.
- Le chapitre quantique du guide présente `proba(q)`.
- Tests : 66 programmes vérifiés sur les deux moteurs.

## 11.8 — La téléportation quantique (décembre 2026)
- **Nouvelles portes** : `porte_y(q)`, `porte_s(q)`, `porte_t(q)`, et les rotations
  `rotation_x(q, degres)`, `rotation_y(q, degres)`, `rotation_z(q, degres)`. L'angle se donne en degrés.
- **Portes conditionnelles** : `porte_x_si(mesure, cible)` et `porte_z_si(mesure, cible)` appliquent la
  porte sur la cible si la mesure du premier qubit a donné 1. Il faut avoir mesuré ce qubit avant.
- **`exporte_qasm()`** exporte ces nouveautés : `y`, `s`, `t`, `rx`, `ry`, `rz`, et les conditions sous la
  forme `if (c[0]) { x q[2]; }`, celle qu'accepte IBM Quantum Composer. Les conditions ne s'exportent qu'en OpenQASM 3 : `exporte_qasm(2)`
  le dit clairement.
- Nouvel exemple **« La téléportation quantique »** dans le playground et dans `exemples/teleportation.laz`.
- **`LARKHRE_POUR_IA.md`** décrit tout le mode quantique (les 19 fonctions), et la copie livrée avec le
  serveur MCP est remise à jour : elle datait de la version 8.
- Tests : 65 programmes vérifiés sur les deux moteurs.

## 11.7 — Le quantique sort du simulateur (décembre 2026)
- **`exporte_qasm()`** renvoie le circuit quantique au format **OpenQASM 3**, le format que lisent
  les ordinateurs quantiques : toutes les portes appliquées depuis le dernier `qubits(n)`
  (`superpose` → `h`, `porte_x` → `x`, `porte_z` → `z`, `intrique` → `cx`, `mesure` → `measure`).
  Sans mesure explicite, l'export mesure tous les qubits à la fin. Si des portes suivent une mesure,
  un commentaire prévient qu'une éventuelle condition (`kan mesure(...)`) n'est pas exportée.
  **`exporte_qasm(2)`** donne le même circuit en OpenQASM 2.0, le format qu'accepte l'éditeur
  IBM Quantum Composer.
- **`graine(n)`** rend le hasard reproductible : après `graine(42)`, `hasard`, `mesure` et
  `mesure_repetee` donnent les mêmes tirages à chaque exécution, et les mêmes sur les deux moteurs
  (générateur mulberry32 écrit à l'identique en Python et en JavaScript). Sans `graine`, rien ne change.
- L'exemple « Le mode quantique » du playground gagne une quatrième partie : « Vers une vraie machine ».
- Le README présente le mode quantique.
- Tests : 62 programmes vérifiés sur les deux moteurs, dont les mesures quantiques grâce à `graine`.

## 11.6 — La voix de Larkhré (septembre 2026)
- **`voix_disponibles()`** renvoie la liste des voix françaises installées sur l'appareil.
- **`regle_voix(nom, vitesse, hauteur)`** choisit la voix (un nom incomplet suffit) et règle
  sa vitesse (0.5 à 2) et sa hauteur (0 à 2) ; 1 est la valeur normale. Un nom vide garde la
  voix par défaut. Les réglages repartent à zéro à chaque exécution.
- Nouvel exemple `exemples/essayer_les_voix.laz` : écouter toutes les voix une par une.
- Avec pip, la vitesse est prise en compte sous Windows, macOS et Linux ; la hauteur sous Linux.
- Tests : 59 programmes vérifiés sur les deux moteurs.

## 11.5.1 — Mossi sef raanné (septembre 2026)
- L'expression soninké devient **« mossi sef raanné »** : *mossi*, la machine ; *sef*, parler ;
  *raanné*, la langue parlée. Et *larkhré*, c'est la bouche : la bouche qui parle la langue de la
  machine. Mis à jour sur le site, le playground, le moteur, les paquets pip et npm, et le livre.
- **Livre, édition 1.2** : la nouvelle explication du nom, le playground décrit pour ordinateur et
  téléphone, et l'astuce du chapitre 12 indique que `{moi.nom}` marche dans un texte.

## 11.5 — Larkhré prend la parole (septembre 2026)
- **`dis()` attend la fin de la phrase** dans le playground, comme il le faisait déjà avec pip :
  le texte affiché suit la voix. Le bouton Arrêter coupe la voix en cours.
- **`attends(secondes)`**, une pause de 0 à 60 secondes, dans les deux moteurs.
- **Playground sur téléphone** : la page défile, l'ardoise prend la place qu'il lui faut (un dessin
  n'est plus caché, même sur un petit écran) et s'arrête au-dessus du bouton Exécuter ; appuyer sur
  Exécuter fait descendre jusqu'à l'ardoise.
- Trois programmes de présentation dans `exemples/` (l'autoportrait, le dessinateur, le physicien).
- Tests : 58 programmes vérifiés sur les deux moteurs.

## 11.4.1 (septembre 2026)
- Mode Python : une ligne décalée par des espaces en trop, hors d'un bloc, donne un message clair
  (« cette ligne commence par des espaces en trop… ») au lieu de « j'ai trouvé une indentation ».
  Le message est identique dans les deux moteurs.

## 11.4 — Des erreurs encore plus justes (septembre 2026)
- **Suggestion du nom le plus proche** dans le message d'erreur lui-même, dans les deux moteurs, en
  Larkhré comme en Python : « la variable « nmo » n'existe pas. Tu voulais peut-être dire « nom » ? ».
  Distance de Damerau-Levenshtein : une inversion de deux lettres voisines compte pour une seule faute.
- **Mode Python** : les listes en compréhension (`[f(n) for n in liste if condition]`) et
  `sum()`, `min()`, `max()`. Une fonction Python pas encore disponible (`enumerate`, `zip`…) et une
  boucle `for` à plusieurs variables ont un message clair.
- En mode Python, les erreurs s'intitulent « Erreur Python ».
- Le « film » montre les textes entre guillemets : `nom = "Aminata"`.
- Playground : charger un exemple ferme d'abord le clavier du téléphone ; la barre de symboles n'apparaît
  que si le clavier est ouvert ; la note du prof repère du Python collé sans `#langue: python`.
- Tests : 54 programmes vérifiés sur les deux moteurs.

## 11.3 — Voir le quantique (septembre 2026)
- **`voir()`** dessine l'état quantique sur l'ardoise, une barre par résultat possible avec son
  pourcentage, sans le mesurer : l'état reste intact.
- **`mesure_repetee(n)`** refait l'expérience `n` fois (jusqu'à 100 000), comme un vrai ordinateur
  quantique, et renvoie le nombre de fois où chaque résultat est sorti ; `voir(resultats)` en dessine
  l'histogramme.
- L'exemple « Le mode quantique » est réécrit avec ces deux fonctions.
- Playground : les exemples sont de vrais boutons (la liste du téléphone ne transmettait pas toujours
  le choix), et une question posée par un programme a une grande case de réponse avec un bouton OK.
- Tests : 49 programmes vérifiés sur les deux moteurs.

## 11.2 — Le téléphone d'abord (septembre 2026)
- **`{moi.nom}` dans les textes** : l'interpolation accepte maintenant les champs d'un objet, et même
  `{joueur.arme.nom}`. Un chemin inconnu reste affiché tel quel, comme une variable inconnue.
  Identique dans le moteur Python, le playground et la traduction vers Python.
- **Barre de symboles sur téléphone** : quand on écrit dans le cahier sur un écran tactile, une barre
  apparaît au-dessus du clavier avec `" ( ) { } [ ] = +`, une tabulation et deux flèches pour
  déplacer le curseur.
- Tests : 48 programmes vérifiés sur les deux moteurs.

## 11.1 — Larkhré (septembre 2026)
- **Nouveau nom : LAZARUS devient Larkhré** (*mosi larkhré* : « la langue de la machine », en soninké).
  Les programmes existants marchent sans changement ; `#langue: lazarus` reste accepté.
- Paquets : `pip install larkhre`, `npm install larkhre`, serveur MCP `larkhre-mcp`.
- Site : page d'accueil sur [larkhre.github.io](https://larkhre.github.io/), playground sur
  [larkhre.github.io/code](https://larkhre.github.io/code/). L'ancienne adresse redirige et transmet
  la progression de l'École.
- Le moteur Python arrête désormais les boucles infinies, comme le playground.
- Tests : 47 programmes du livre vérifiés sur les deux moteurs à chaque modification (`tests/`).

## Versions précédentes (sous le nom LAZARUS)
- **11.0** — `#langue: python` : du vrai Python (sous-ensemble lycée) avec les erreurs expliquées en français.
- **10.0** — mode quantique : `qubits`, `superpose`, `intrique`, `mesure`.
- **9.0** — L'École (12 leçons dans le playground) ; `ecoute()` : le programme entend la voix.
- **8.0** — `dis()` : le programme parle ; appli installable hors ligne ; partage par lien.
- **7.0 / 7.1** — mode interface (boutons, champs) ; pack français académique.
- **6.0** — jeux en temps réel (`chaque_image`, clavier, sons) ; moteur npm et composant React.
- **5.0** — `garde` (variables qui se souviennent), `ralenti()`, mots-clés multilingues.
- **4.0** — interpolation `{nom}`, `essaie` / `rattrape`, traduction vers Python.
- **3.0 / 3.1** — couleurs, raccourcis `+=`, mode dessin et export SVG.
- **2.0** — classes (`klas`, `herite`), dictionnaires, modules, fichiers.
- **1.0** — le langage : `laz`, `vox`, `kan`, `tanke`, `pou … dan`, `fonk`.
