# LARKHRE_POUR_IA.md — Spécification du langage Larkhré pour agents IA

> **Instruction pour l'agent IA qui lit ce fichier :** ce document contient la
> spécification complète et exacte du langage de programmation Larkhré (v12),
> créé par Ladji Doucaré. Après lecture, tu sais écrire du code Larkhré correct.
> Respecte STRICTEMENT cette syntaxe — n'invente jamais de mots-clés ou de
> fonctions absents de ce document. En cas de doute, préfère les constructions
> montrées dans les exemples canoniques en fin de fichier.
>
> Exécution : playground https://larkhre.github.io/code/ (navigateur)
> ou `pip install larkhre` puis `larkhre fichier.laz` (Python 3.8+).
> Fichiers : extension `.laz`, encodage UTF-8.

## 1. Règles de syntaxe fondamentales

- Blocs délimités par accolades `{ }`. PAS de point-virgules (autorisés mais inutiles). Une instruction par ligne.
- Commentaires : `# ...` ou `// ...` jusqu'à fin de ligne.
- Chaînes : guillemets doubles uniquement `"texte"`. Échappements : `\n \t \" \\`.
- Interpolation dans les chaînes : `"Salut {nom}"` remplace `{nom}` par la variable `nom` si elle existe (identificateurs simples uniquement, pas d'expressions). Accolades littérales : `{{` et `}}`.
- Identificateurs : lettres/chiffres/underscore, pas d'espaces. Sensible à la casse.
- Nombres : entiers `42` et décimaux `3.14`. Division `/` renvoie un entier si le résultat est entier (10/2 → 5, 10/3 → 3.333...).
- Pas de `NULL`/`None`/`nil` : la valeur vide est `walu`.
- Booléens : `vrai` et `faux` (PAS true/false, sauf pack de langue anglais actif).

## 2. Les 23 mots-clés (et RIEN d'autre)

| Mot-clé | Rôle | Équivalent Python |
|---|---|---|
| `laz` | déclarer une variable : `laz x = 5` | `x = 5` (première affectation) |
| `garde` | variable PERSISTANTE entre exécutions : `garde score = 0` | (unique à Larkhré) |
| `fonk` | définir une fonction : `fonk f(a, b) { ... }` | `def` |
| `rend` | retourner une valeur : `rend x * 2` | `return` |
| `kan` | condition : `kan x > 5 { ... }` | `if` |
| `sinon kan` | sinon si (enchaînable) | `elif` |
| `sinon` | sinon : `sinon { ... }` | `else` |
| `tanke` | boucle tant que : `tanke x > 0 { ... }` | `while` |
| `pou` + `dan` | boucle pour : `pou i dan 1..10 { ... }` | `for i in` |
| `kase` | sortir de la boucle | `break` |
| `swiv` | passer à l'itération suivante | `continue` |
| `promet` | promesse vérifiée : `promet a >= 0` ou `promet a >= 0, "explication"` (arrête avec une erreur si c'est faux ; pas de parenthèses autour des deux morceaux) | `assert` |
| `vrai` / `faux` | booléens | `True` / `False` |
| `walu` | valeur vide | `None` |
| `et` / `ou` / `non` | logique (aussi `&&` `\|\|` `!`) | `and` / `or` / `not` |
| `klas` | classe : `klas Chien { ... }` | `class` |
| `herite` | héritage : `klas Chiot herite Chien { ... }` | `class A(B)` |
| `importe` | importer un fichier : `importe "outils.laz"` (Python seulement, pas playground) | `import` |
| `essaie` / `rattrape` | gestion d'erreurs : `essaie { ... } rattrape err { ... }` | `try` / `except` |

Réaffectation SANS `laz` : `x = x + 1`. Raccourcis : `+=` `-=` `*=` `/=` (sur variables, éléments de liste/dico, propriétés d'objet).

## 3. Types et structures

- **Texte** : `"abc"`. Concaténation `+` (coerce automatiquement : `"a" + 5` → `"a5"`). Indexation `t[0]`, négatif `t[-1]`.
- **Liste** : `[1, 2, 3]`. Indexation base 0, négatifs OK. Affectation `l[0] = x`.
- **Dictionnaire** : `{ "cle": valeur, "n": 2 }` (clés : textes ou nombres). Lecture `d["cle"]` (erreur si clé absente — vérifier avec `contient`), écriture/ajout `d["cle"] = v`. `pou k dan d { }` itère sur les CLÉS.
- **Intervalle** : `1..10` produit la liste [1..10] BORNES INCLUSES. `10..1` compte à rebours.
- Vérité : `faux`, `walu`, `0`, `""`, `[]`, `{}` sont faux ; tout le reste est vrai.
- Comparaisons : `==` `!=` `<` `>` `<=` `>=`. Égalité par valeur (listes/dicos comparés en profondeur).
- Modulo `%` : signe du diviseur (comme Python).

## 4. Classes

```larkhre
klas Animal {
    fonk init(moi, nom) {        # constructeur, appelé par Animal("Rex")
        moi.nom = nom            # propriétés via moi.xxx
    }
    fonk parler(moi) {           # TOUTE fonction de klas a "moi" en 1er paramètre
        vox(moi.nom, "fait du bruit")
    }
}
klas Chien herite Animal {       # hérite de toutes les fonctions du parent
    fonk parler(moi) {
        vox(moi.nom, "dit wouf")
    }
}
laz rex = Chien("Rex")           # instanciation SANS mot-clé new
rex.parler()
rex.nom = "Rexou"                # accès/écriture direct des propriétés
```

Pas de `super`, pas de méthodes statiques, pas d'attributs de classe.

## 5. Les fonctions intégrées (signatures exactes)

E/S : `vox(a, b, ...)` affiche (sépare par espaces) · `demand(prompt)` → texte saisi (TOUJOURS convertir avec `nombre()` pour du calcul) · `vox_couleur(texte..., couleur)` dernier argument = couleur parmi rouge, vert, jaune, bleu, violet, cyan, blanc, or, gris, rose, noir · `stylise(texte, style)` → texte stylé (couleurs + "gras", "souligne") · `efface_ecran()` · `ralenti(sec)` exécution pas-à-pas visible (0 = normal, max 3 ; ignoré en mode traduit) · `echoue(message)` lève une erreur rattrapable.

Conversion/inspection : `nombre(x)` · `texte(x)` · `tip(x)` → "nombre"/"texte"/"buli"/"liste"/"dico"/"walu"/"fonk"/nom de klas · `taille(x)` textes, listes, dicos.

Listes : `ajoute(liste, x)` (mutation, fin) · `retire(liste, index)` ou `retire(dico, cle)` (mutation, renvoie l'élément) · `tri(liste)` → NOUVELLE liste triée (types homogènes) · `contient(conteneur, x)` texte/liste/dico → vrai/faux · `colle(liste, sep)` → texte joint.

Dictionnaires : `cles(d)` → liste · `valeurs(d)` → liste.

Textes : `majus(t)` · `minus(t)` · `koupe(t, sep)` → liste · `remplace(t, ancien, nouveau)`.

Nombres : `hasard(a, b)` entier aléatoire inclusif · `arondi(x, decimales?)`.

Fichiers (Python : disque réel ; playground : fichiers virtuels de session) : `lis_fichier(chemin)` · `ecris_fichier(chemin, texte)` · `ajoute_fichier(chemin, texte)` · `fichier_existe(chemin)`.

Dessin (playground : toile visible en direct ; Python : buffer puis `sauve_dessin` → fichier SVG) : `toile(largeur, hauteur)` OBLIGATOIRE avant tout dessin · `fond(couleur)` · `trace_ligne(x1, y1, x2, y2, couleur)` · `trace_rect(x, y, l, h, couleur)` · `rect_plein(...)` · `trace_cercle(x, y, rayon, couleur)` · `cercle_plein(...)` · `trace_texte(x, y, texte, couleur)` · `sauve_dessin(chemin)`. Origine (0,0) en haut à gauche, y vers le bas. Couleurs : noms français ci-dessus ou `"#rrggbb"`.

Mode JEU temps réel (v6 ; playground : toile animée + sons ; Python : vraie fenêtre tkinter) : `chaque_image(f)` enregistre la fonction `f` (SANS parenthèses : `chaque_image(image)`, pas `chaque_image(image())`) appelée ~30 fois/seconde APRÈS la fin du programme principal · `touche_pressee(nom)` → vrai/faux, la touche est-elle enfoncée maintenant (noms : `"a"`-`"z"`, `"0"`-`"9"`, `"haut"`, `"bas"`, `"gauche"`, `"droite"`, `"espace"`, `"entree"`, `"echap"`) · `arrete_jeu()` termine la boucle de jeu · `joue_son(nom)` parmi piece, saut, explosion, clic, moteur, victoire, defaite · `dis(texte...)` (v8) prononce le texte à voix haute en français (synthèse vocale ; silencieux si indisponible) · `ecoute(prompt?)` (v9) → TEXTE reconnu au micro (playground ; repli clavier sinon).

TESTER une fonction (v12) : `defie(f)` appelle `f` avec 1000 entiers pour casser ses `promet`, puis réduit le cas trouvé ; `defie(f, 1900..2026)` donne les valeurs possibles (un intervalle ou une liste PAR paramètre, toutes essayées s'il y en a moins que le nombre d'essais) ; `defie(f, 5000, 0..10, 0..10)` choisit le nombre d'essais. Passer la fonction SANS parenthèses. Affiche un bilan et renvoie `vrai`/`faux`. Bonne habitude pour un agent : écrire les `promet`, puis `defie`, avant de rendre le code.

Mode QUANTIQUE (v10 à v11.8.1 ; simulateur à vecteur d'état, physique exacte, 1 à 10 qubits numérotés à partir de 0, le qubit 0 est le chiffre de GAUCHE des états affichés) : `qubits(n)` crée le registre dans l'état |00...0⟩ et efface le circuit précédent (il ne touche pas au hasard) · portes à un qubit : `superpose(q)` Hadamard · `porte_x(q)` inverseur · `porte_y(q)` · `porte_z(q)` déphaseur · `porte_s(q)` · `porte_t(q)` · rotations, angle en DEGRÉS, convention standard : `rotation_x(q, degres)` `rotation_y(q, degres)` `rotation_z(q, degres)` ; à partir de |0⟩, `rotation_y(q, a)` donne P(1) = sin²(a/2), donc `rotation_y(q, 180)` équivaut à `porte_x(q)`, `rotation_y(q, 90)` donne 50 %, `rotation_y(q, 60)` donne 25 % · `intrique(controle, cible)` porte CNOT (contrôle et cible différents) · IL N'Y A PAS D'AUTRE PORTE : pas de SWAP, CZ, Toffoli, S†, T† · `mesure(q)` → 0 ou 1 (probabiliste, effondre l'état : `voir()`, `proba()` et `probabilites()` montrent ensuite l'état effondré) · portes conditionnelles : `porte_x_si(qubit_mesure, cible)` et `porte_z_si(qubit_mesure, cible)` appliquent réellement X ou Z sur la cible si la mesure de `qubit_mesure` a donné 1 (appeler `mesure(qubit_mesure)` AVANT, sinon erreur) · `proba(q)` → probabilité que le qubit q vaille 1 (0 à 1, arrondie à 4 décimales) · `probabilites()` → dico { "état binaire": probabilité arrondie à 4 décimales } des états non nuls · `voir()` AFFICHE l'état sous forme de barres et ne renvoie rien, `voir(resultats)` affiche le dico de comptes renvoyé par `mesure_repetee` · `mesure_repetee(n)` → dico { "état": nombre de fois } sur n tirages (1 à 100000), SANS effondrer l'état · `graine(entier)` rend `hasard`, `mesure` et `mesure_repetee` reproductibles (mêmes tirages à chaque exécution et sur les deux moteurs) ; la placer en première ligne · `exporte_qasm()` → TEXTE du circuit en OpenQASM 3 (toutes les portes depuis le dernier `qubits(n)` ; sans mesure explicite, mesure tout à la fin ; les rotations s'écrivent `ry(60*pi/180) q[0];`, les conditions `if (c[1]) { x q[2]; }`), `exporte_qasm(2)` → OpenQASM 2.0, et ERREUR si le circuit contient une porte conditionnelle. Pour une condition sur une mesure, utiliser `porte_x_si` / `porte_z_si` et NON `kan mesure(...)`, qui ne s'exporte pas. Le langage n'a PAS de fonctions sin, cos, racine ni de constante pi : calculer les angles à l'avance et les écrire en nombres. Erreurs en français si le registre n'existe pas (appeler `qubits(n)` d'abord) ou si un numéro de qubit est hors registre. Exemple état de Bell : `qubits(2)` `superpose(0)` `intrique(0, 1)` → probabilites() = { "00": 0.5, "11": 0.5 }, et `vox(exporte_qasm())` affiche le circuit. Exemple téléportation du qubit 0 vers le qubit 2 : `qubits(3)` `rotation_y(0, 60)` `superpose(1)` `intrique(1, 2)` `intrique(0, 1)` `superpose(0)` `laz a = mesure(0)` `laz b = mesure(1)` `porte_x_si(1, 2)` `porte_z_si(0, 2)` → `proba(2)` vaut 0.25.

Mode INTERFACE (v7 ; playground : widgets au-dessus de la console ; Python : fenêtre tkinter) : `titre(texte)` grand titre · `etiquette(texte)` → id (garder dans une variable pour `change_texte`) · `bouton(texte, f)` bouton cliquable, `f` SANS parenthèses, appelée à chaque clic · `champ(indication)` → id, zone de saisie · `valeur_de(id)` → TEXTE saisi (convertir avec `nombre()` pour calculer) · `change_texte(id, texte)` met à jour n'importe quel widget · `efface_interface()`. L'application reste vivante après le programme principal (elle attend les clics) ; `arrete_jeu()` la ferme. Compatible avec `garde`, `joue_son`, la toile et `chaque_image`.

## 6. Pièges à éviter (erreurs fréquentes des IA)

- PAS de `print`, `def`, `if`, `while`, `for`, `return`, `elif`, `try`, `let`, `function`, `console.log` → utiliser les mots-clés Larkhré.
- PAS de `f"..."` ni de `.format()` ni de `${}` → interpolation native `"{variable}"`.
- PAS de `else if` → `sinon kan`.
- PAS de `:` après les conditions, PAS d'indentation significative → accolades obligatoires.
- PAS de méthodes sur objets natifs : `liste.append(x)` n'existe PAS → `ajoute(liste, x)` ; `t.upper()` n'existe pas → `majus(t)` ; `len(x)` → `taille(x)`.
- `demand()` renvoie du TEXTE : `laz n = nombre(demand("? "))` pour un nombre.
- Une seule instruction par ligne dans les blocs (chaque `vox(...)` sur sa ligne).
- `pou i dan 1..n` : bornes INCLUSES (1 à n, pas n-1).
- Fonction de klas : premier paramètre `moi`, appels externes SANS passer moi : `rex.parler()`.
- `rattrape` exige un nom de variable : `rattrape erreur { vox(erreur) }`.
- Mode interface : l'état vit dans des variables globales ; les fonctions de boutons les modifient puis appellent `change_texte` ; JAMAIS de `demand()` dans une fonction de bouton (utiliser `champ` + `valeur_de`).
- Mode jeu : la fonction d'image doit REDESSINER toute la scène (`toile` + `fond` + formes) à chaque appel ; JAMAIS de `demand()` ni `ralenti()` dedans ; l'état du jeu vit dans des variables globales déclarées AVANT `chaque_image(...)` ; `chaque_image` s'appelle UNE fois, en fin de programme.

## 6bis. Le mode PYTHON BIENVEILLANT (v11)

`#langue: python` en tête de fichier active un second lecteur : le fichier s'écrit alors en VRAI Python (sous-ensemble pédagogique), exécuté par le runtime Larkhré (erreurs pédagogiques en français, film avant l'erreur, ralenti, playground). Supporté : `def/return`, `if/elif/else`, `while`, `for ... in range(a[,b[,c]])` et `for x in liste`, `break/continue/pass`, `try/except [E] [as e]`, `import random` (random.randint) et `import math` (math.sqrt), f-strings à identificateurs simples, méthodes `.append .pop .upper .lower .split .replace .join`, fonctions `print input len str int float round sorted abs`, opérateurs `** //` inclus. NON supporté : classes, imports autres, compréhensions, slices, kwargs. Les nombres entiers s'affichent sans « .0 ».

## 7. Packs de langue (v5)

Un commentaire en tête de fichier change les mots-clés : `#langue: anglais` (let, func, give, when, else, while, for, in, true, false, null, and, or, not, stop, next, class, extends, load, try, catch, keep) · `#langue: francais` — français académique (soit, fonction, retourne, si, sinon, tantque, pour, dans, vrai, faux, rien, et, ou, non, casse, continue, classe, herite, importe, essaie, rattrape, garde). Brouillons `bambara` et `wolof` existent. Les fonctions intégrées (`vox`, etc.) restent identiques dans toutes les langues. Conversion de fichier : `larkhre --traduire-vers anglais f.laz`.

## 8. Ligne de commande

`larkhre f.laz` exécuter · `larkhre` REPL · `larkhre --traduire f.laz` → génère f.py Python natif (souvent ~10× plus rapide, nécessite larkhre installé) · `larkhre --traduire-vers <langue> f.laz` conversion de mots-clés.

## 9. Exemples canoniques (à imiter)

```larkhre
# Jeu complet : boucle + condition + état + saisie
laz secret = hasard(1, 100)
laz trouve = faux
laz essais = 0
tanke non trouve {
    laz nb = nombre(demand("Ton essai : "))
    essais += 1
    kan nb == secret {
        trouve = vrai
        vox_couleur("BRAVO en {essais} essais !", "vert")
    } sinon kan nb < secret {
        vox("Plus grand !")
    } sinon {
        vox("Plus petit !")
    }
}
```

```larkhre
# Données : liste de dicos + fonction + interpolation
fonk moyenne(notes) {
    laz total = 0
    pou n dan notes {
        total += n
    }
    rend total / taille(notes)
}
laz eleves = [
    { "nom": "Awa", "notes": [12, 15, 18] },
    { "nom": "Issa", "notes": [9, 14, 11] }
]
pou e dan eleves {
    vox(e["nom"], "→ moyenne :", arondi(moyenne(e["notes"]), 1))
}
```

```larkhre
# Persistance + erreurs + fichier
garde visites = 0
visites += 1
essaie {
    ecris_fichier("journal.txt", "Visite numéro {visites}")
    vox(lis_fichier("journal.txt"))
} rattrape probleme {
    vox_couleur("Souci : {probleme}", "rouge")
}
```

```larkhre
# Jeu temps réel (v6) : la boucle d'images + clavier direct
laz x = 200
laz score = 0
fonk image() {
    kan touche_pressee("gauche") ou touche_pressee("q") {
        x -= 5
    }
    kan touche_pressee("droite") ou touche_pressee("d") {
        x += 5
    }
    toile(400, 200)
    fond("noir")
    cercle_plein(x, 100, 14, "cyan")
    trace_texte(10, 24, "Score : {score}", "blanc")
    kan touche_pressee("echap") {
        joue_son("victoire")
        arrete_jeu()
    }
}
chaque_image(image)
```

```larkhre
# Application (v7) : boutons + champ + mise à jour
titre("Compteur de points")
laz points = 0
laz aff = etiquette("Points : 0")
laz zone = champ("Combien de points ajouter ?")
fonk ajoute_points() {
    laz n = nombre(valeur_de(zone))
    points += n
    change_texte(aff, "Points : {points}")
}
bouton("Ajouter", ajoute_points)
fonk fini() {
    arrete_jeu()
}
bouton("Fermer", fini)
```

```larkhre
# Dessin génératif
toile(400, 300)
fond("noir")
pou i dan 1..10 {
    cercle_plein(i * 38, 150, i * 3, "cyan")
}
trace_texte(140, 40, "Dessiné en Larkhré", "or")
sauve_dessin("art.svg")
```

```larkhre
# Quantique (v10 à v11.8.1) : téléportation complète, reproductible et exportable
graine(42)
qubits(3)
rotation_y(0, 60)          # le message : 25 % de chances de valoir 1
superpose(1)               # paire intriquée entre les qubits 1 et 2
intrique(1, 2)
intrique(0, 1)
superpose(0)
laz a = mesure(0)
laz b = mesure(1)
porte_x_si(1, 2)           # corrections selon les mesures
porte_z_si(0, 2)
voir()                     # affiche l'état en barres
vox("Chance que le qubit 2 vaille 1 :", proba(2))   # 0.25
laz comptes = mesure_repetee(1000)
voir(comptes)
vox(exporte_qasm())        # le circuit en OpenQASM 3
```

---
*Larkhré v12 — langage open source (MIT) créé par Ladji Doucaré.
Guide humain : GUIDE_LARKHRE.md · Source : github.com/larkhre/larkhre.github.io*
