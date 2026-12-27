#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Larkhré — le langage de programmation de Ladji Doucaré
« Mossi sef raanné » : la langue de la machine, en soninké (Larkhré, c'est la bouche).

Syntaxe hybride Java + Python : des accolades { } mais pas de point-virgules.
Mots-clés inventés :
    laz      -> déclarer une variable
    fonk     -> définir une fonction
    rend     -> retourner une valeur
    kan      -> si (if)
    sinon    -> sinon (else) / sinon kan (else if)
    tanke    -> tant que (while)
    pou..dan -> pour chaque (for)
    kase     -> casser la boucle (break)
    swiv     -> passer au suivant (continue)
    promet   -> une promesse vérifiée : promet age >= 0
    vrai / faux / walu -> true / false / null
    et / ou / non      -> and / or / not

Nouveautés v2.0 :
    klas     -> définir une classe (objets)
    herite   -> héritage entre classes
    importe  -> importer un autre fichier .laz
    { "cle": valeur }  -> dictionnaires
    objet.propriete    -> accès aux propriétés (point)
    lis_fichier / ecris_fichier / ajoute_fichier / fichier_existe

Utilisation :
    python3 larkhre.py programme.laz    (exécuter un fichier)
    python3 larkhre.py                  (mode interactif)
"""

import sys
import os
import io
import re
import itertools
import contextlib
import json
import time
import random
import math
import bisect
import threading
import subprocess
import keyword as _pykeyword

# ============================================================
#  ERREURS
# ============================================================

MAX_PAS = 5_000_000  # même limite que le moteur du playground (MAX_STEPS)


class LazError(Exception):
    def __init__(self, message, line=None):
        self.message = message
        self.line = line
        super().__init__(message)

    def __str__(self):
        langage = 'Python' if MODE_PYTHON['actif'] else 'Larkhré'
        if self.line:
            return f"✘ Erreur {langage} (ligne {self.line}) : {self.message}"
        return f"✘ Erreur {langage} : {self.message}"

class DefiImpossible(LazError):
    """v12 : defie() ne sait pas tester cette fonction (ce n'est pas une promesse cassée)."""

class ReturnEx(Exception):
    def __init__(self, value):
        self.value = value

class BreakEx(Exception):
    pass

class ContinueEx(Exception):
    pass

# ============================================================
#  LEXER (découpe le code en jetons)
# ============================================================

KEYWORDS = {
    'laz', 'fonk', 'rend', 'kan', 'sinon', 'tanke', 'pou', 'dan',
    'vrai', 'faux', 'walu', 'et', 'ou', 'non', 'kase', 'swiv',
    'klas', 'herite', 'importe',
    'essaie', 'rattrape', 'garde',
}

# ------------------------------------------------------------
#  v5.0 : LES LANGUES — les mêmes 22 mots-clés, dans ta langue.
#  Active une langue avec un commentaire en tête de fichier :
#      #langue: anglais
#  Les packs bambara et wolof sont des BROUILLONS : locuteurs
#  natifs, corrigez-les — c'est votre langue, pas la mienne.
# ------------------------------------------------------------

LANGUES = {
    'anglais': {
        'laz': 'let', 'fonk': 'func', 'rend': 'give', 'kan': 'when',
        'sinon': 'else', 'tanke': 'while', 'pou': 'for', 'dan': 'in',
        'vrai': 'true', 'faux': 'false', 'walu': 'null', 'et': 'and',
        'ou': 'or', 'non': 'not', 'kase': 'stop', 'swiv': 'next',
        'klas': 'class', 'herite': 'extends', 'importe': 'load',
        'essaie': 'try', 'rattrape': 'catch', 'garde': 'keep',
    },
    # v7.1 : le pack "français académique" — orthographe correcte,
    # né d'une discussion avec la communauté (merci r/programmation !)
    'francais': {
        'laz': 'soit', 'fonk': 'fonction', 'rend': 'retourne', 'kan': 'si',
        'sinon': 'sinon', 'tanke': 'tantque', 'pou': 'pour', 'dan': 'dans',
        'vrai': 'vrai', 'faux': 'faux', 'walu': 'rien', 'et': 'et',
        'ou': 'ou', 'non': 'non', 'kase': 'casse', 'swiv': 'continue',
        'klas': 'classe', 'herite': 'herite', 'importe': 'importe',
        'essaie': 'essaie', 'rattrape': 'rattrape', 'garde': 'garde',
    },
    # BROUILLON — à faire valider par des locuteurs natifs du bambara
    'bambara': {
        'laz': 'bila', 'fonk': 'baara', 'rend': 'segin', 'kan': 'ni',
        'sinon': 'note', 'tanke': 'foo', 'pou': 'ye', 'dan': 'la',
        'vrai': 'tien', 'faux': 'galon', 'walu': 'foyi', 'et': 'ani',
        'ou': 'walima', 'non': 'te', 'kase': 'tige', 'swiv': 'taa',
        'klas': 'kulu', 'herite': 'ciden', 'importe': 'tala',
        'essaie': 'kekan', 'rattrape': 'minna', 'garde': 'mara',
    },
    # BROUILLON — à faire valider par des locuteurs natifs du wolof
    'wolof': {
        'laz': 'teg', 'fonk': 'liggeey', 'rend': 'delloo', 'kan': 'su',
        'sinon': 'walla', 'tanke': 'liye', 'pou': 'ngir', 'dan': 'ci',
        'vrai': 'degg', 'faux': 'fen', 'walu': 'dara', 'et': 'ak',
        'ou': 'mbaa', 'non': 'du', 'kase': 'taxaw', 'swiv': 'topp',
        'klas': 'mbooloo', 'herite': 'donn', 'importe': 'yeb',
        'essaie': 'jeema', 'rattrape': 'japp', 'garde': 'denc',
    },
}

LANGUE_RE = re.compile(r'#\s*langue\s*:\s*([a-zA-Z]+)', re.IGNORECASE)

def detecte_langue(source):
    """Cherche « #langue: xxx » dans les 3 premières lignes.
    Retourne (nom, dict mot_local -> mot_canonique) ou (None, None)."""
    for ligne in source.split('\n')[:3]:
        m = LANGUE_RE.search(ligne)
        if m:
            nom = m.group(1).lower()
            if nom in ('larkhre', 'lazarus', 'classique'):  # « lazarus » : l'ancien nom reste accepté
                return None, None
            if nom not in LANGUES:
                dispo = ', '.join(['larkhre'] + sorted(LANGUES))
                raise LazError(f"langue inconnue « {nom} » (disponibles : {dispo})", 1)
            return nom, {v: k for k, v in LANGUES[nom].items()}
    return None, None

TWO_CHAR_OPS = {'==', '!=', '<=', '>=', '&&', '||', '..', '+=', '-=', '*=', '/='}
ONE_CHAR_OPS = {'+', '-', '*', '/', '%', '<', '>', '=', '(', ')',
                '{', '}', '[', ']', ',', '!', ';', '.', ':'}

def tokenize(source, langue_map=None):
    tokens = []
    i = 0
    line = 1
    n = len(source)
    paren_depth = 0  # pas de NEWLINE à l'intérieur de ( ) ou [ ]

    while i < n:
        c = source[i]

        # espaces
        if c in ' \t\r':
            i += 1
            continue

        # retour à la ligne = séparateur d'instructions
        if c == '\n':
            if paren_depth == 0:
                tokens.append(('NEWLINE', None, line))
            line += 1
            i += 1
            continue

        # commentaires  # ...  ou  // ...
        if c == '#' or (c == '/' and i + 1 < n and source[i+1] == '/'):
            while i < n and source[i] != '\n':
                i += 1
            continue

        # chaînes de caractères "..."
        if c == '"':
            i += 1
            start_line = line
            buf = []
            while i < n and source[i] != '"':
                ch = source[i]
                if ch == '\n':
                    raise LazError('chaîne de caractères non fermée (il manque un ")', start_line)
                if ch == '\\' and i + 1 < n:
                    nxt = source[i+1]
                    esc = {'n': '\n', 't': '\t', '"': '"', '\\': '\\'}
                    buf.append(esc.get(nxt, nxt))
                    i += 2
                else:
                    buf.append(ch)
                    i += 1
            if i >= n:
                raise LazError('chaîne de caractères non fermée (il manque un ")', start_line)
            i += 1  # sauter le " final
            tokens.append(('STRING', ''.join(buf), start_line))
            continue

        # nombres
        if c.isdigit():
            start = i
            while i < n and source[i].isdigit():
                i += 1
            # partie décimale (attention à l'opérateur .. )
            if i < n and source[i] == '.' and i + 1 < n and source[i+1].isdigit():
                i += 1
                while i < n and source[i].isdigit():
                    i += 1
            num = source[start:i]
            value = float(num) if '.' in num else int(num)
            tokens.append(('NUMBER', value, line))
            continue

        # identifiants et mots-clés
        if c.isalpha() or c == '_':
            start = i
            while i < n and (source[i].isalnum() or source[i] == '_'):
                i += 1
            word = source[start:i]
            if word in KEYWORDS:
                tokens.append((word.upper(), word, line))
            elif langue_map and word in langue_map:
                tokens.append((langue_map[word].upper(), word, line))
            else:
                tokens.append(('IDENT', word, line))
            continue

        # opérateurs à deux caractères
        if source[i:i+2] in TWO_CHAR_OPS:
            tokens.append(('OP', source[i:i+2], line))
            i += 2
            continue

        # opérateurs à un caractère
        if c in ONE_CHAR_OPS:
            if c in '([':
                paren_depth += 1
            elif c in ')]':
                paren_depth = max(0, paren_depth - 1)
            if c == ';':
                tokens.append(('NEWLINE', None, line))
            else:
                tokens.append(('OP', c, line))
            i += 1
            continue

        raise LazError(f"caractère inconnu : '{c}'", line)

    tokens.append(('NEWLINE', None, line))
    tokens.append(('EOF', None, line))
    return tokens

# ------------------------------------------------------------
#  v11.9 : LES PROMESSES — promet age >= 0
#  « promet » n'est un mot-clé qu'en début d'instruction : un ancien
#  programme qui a une variable « promet » continue de marcher.
# ------------------------------------------------------------

def texte_jetons(jetons):
    """Réécrit une expression comme dans le cahier, pour la montrer dans l'erreur."""
    texte, avant, colle = '', None, True
    for typ, val, _ in jetons:
        mot = f'"{val}"' if typ == 'STRING' else to_text(val) if typ == 'NUMBER' else str(val)
        signe = typ == 'OP' and val in ('-', '!') and (
            avant is None or avant[0] in ('ET', 'OU', 'NON') or (avant[0] == 'OP' and avant[1] not in (')', ']', '}')))
        serre = typ == 'OP' and (val in (')', ']', ',', '.', '..', ':') or (
            val in ('(', '[') and avant is not None and (avant[0] == 'IDENT' or (avant[0] == 'OP' and avant[1] in (')', ']')))))
        texte += mot if colle or serre else ' ' + mot
        colle = signe or (typ == 'OP' and val in ('(', '[', '.', '..'))
        avant = (typ, val)
    return texte

def noms_jetons(jetons):
    """Les variables d'une expression (age, moi.solde), dans l'ordre, sans doublon."""
    noms, i, n = [], 0, len(jetons)
    while i < n:
        typ, val, _ = jetons[i]
        i += 1
        if typ != 'IDENT' or (i >= 2 and jetons[i-2][:2] == ('OP', '.')):
            continue
        chemin = [val]
        while i + 1 < n and jetons[i][:2] == ('OP', '.') and jetons[i+1][0] == 'IDENT':
            chemin.append(jetons[i+1][1])
            i += 2
        if i < n and jetons[i][:2] == ('OP', '('):
            continue
        if '.'.join(chemin) not in noms:
            noms.append('.'.join(chemin))
    return noms

def valeur_courte(v):
    texte = f'"{v}"' if isinstance(v, str) else to_text(v)
    return texte if len(texte) <= 60 else texte[:57] + '...'

def message_promesse(texte, paires, explication=None, appel=None):
    """« promesse non tenue : a >= 0, mais a vaut -974, dans age(3000) »"""
    detail = texte
    montrees = [f'{n} vaut {valeur_courte(v)}' for n, v in paires
                if v is None or isinstance(v, (bool, int, float, str, list, dict))][:4]
    if montrees:
        detail += ', mais ' + ' et '.join(montrees)
    if appel:
        detail += f", dans {appel[0]}({', '.join(valeur_courte(a) for a in appel[1])})"
    if explication is not None:
        return f'promesse non tenue : {to_text(explication)} ({detail})'
    return f'promesse non tenue : {detail}'

# ============================================================
#  PARSER (transforme les jetons en arbre de syntaxe)
# ============================================================

class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def next(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def check(self, ttype, value=None):
        tok = self.peek()
        if tok[0] != ttype:
            return False
        if value is not None and tok[1] != value:
            return False
        return True

    def accept(self, ttype, value=None):
        if self.check(ttype, value):
            return self.next()
        return None

    def expect(self, ttype, value=None, what=None):
        tok = self.peek()
        if not self.check(ttype, value):
            attendu = what or value or ttype
            trouve = tok[1] if tok[1] is not None else tok[0]
            trouve = {'NEWLINE': 'une fin de ligne', 'EOF': 'la fin du fichier'}.get(trouve, trouve)
            raise LazError(f"j'attendais « {attendu} » mais j'ai trouvé « {trouve} »", tok[2])
        return self.next()

    def skip_newlines(self):
        while self.check('NEWLINE'):
            self.next()

    # ---------- programme ----------

    def parse_program(self):
        stmts = []
        self.skip_newlines()
        while not self.check('EOF'):
            stmts.append(self.parse_statement())
            self.skip_newlines()
        return ('block', stmts)

    def parse_block(self):
        self.skip_newlines()
        self.expect('OP', '{', '{')
        stmts = []
        self.skip_newlines()
        while not self.check('OP', '}'):
            if self.check('EOF'):
                raise LazError("il manque une accolade fermante }", self.peek()[2])
            stmts.append(self.parse_statement())
            self.skip_newlines()
        self.expect('OP', '}', '}')
        return ('block', stmts)

    # ---------- instructions ----------

    def parse_statement(self):
        tok = self.peek()
        line = tok[2]

        if self.accept('LAZ'):
            name = self.expect('IDENT', what='un nom de variable')[1]
            self.expect('OP', '=', '=')
            value = self.parse_expression()
            return ('declare', name, value, line)

        if self.accept('GARDE'):
            name = self.expect('IDENT', what='un nom de variable')[1]
            self.expect('OP', '=', '=')
            value = self.parse_expression()
            return ('garde', name, value, line)

        if self.check('IDENT', 'promet'):
            suite = self.tokens[self.pos + 1]
            if not (suite[0] == 'OP' and suite[1] in ('=', '+=', '-=', '*=', '/=', '.', '[')):
                self.next()
                if suite[0] in ('NEWLINE', 'EOF') or suite[:2] == ('OP', '}'):
                    raise LazError('promet demande une condition, par exemple : promet age >= 0', line)
                debut = self.pos
                cond = self.parse_expression()
                jetons = self.tokens[debut:self.pos]
                explication = self.parse_expression() if self.accept('OP', ',') else None
                return ('promet', cond, texte_jetons(jetons), noms_jetons(jetons), explication, line)

        if self.accept('FONK'):
            name = self.expect('IDENT', what='un nom de fonction')[1]
            self.expect('OP', '(', '(')
            params = []
            if not self.check('OP', ')'):
                params.append(self.expect('IDENT', what='un paramètre')[1])
                while self.accept('OP', ','):
                    params.append(self.expect('IDENT', what='un paramètre')[1])
            self.expect('OP', ')', ')')
            body = self.parse_block()
            return ('fonk', name, params, body, line)

        if self.accept('KAN'):
            return self.parse_kan(line)

        if self.accept('TANKE'):
            cond = self.parse_expression()
            body = self.parse_block()
            return ('tanke', cond, body, line)

        if self.accept('POU'):
            var = self.expect('IDENT', what='un nom de variable')[1]
            self.expect('DAN', what='dan')
            iterable = self.parse_expression()
            body = self.parse_block()
            return ('pou', var, iterable, body, line)

        if self.accept('REND'):
            if self.check('NEWLINE') or self.check('OP', '}') or self.check('EOF'):
                return ('rend', None, line)
            value = self.parse_expression()
            return ('rend', value, line)

        if self.accept('KASE'):
            return ('kase', line)

        if self.accept('SWIV'):
            return ('swiv', line)

        if self.accept('KLAS'):
            name = self.expect('IDENT', what='un nom de classe')[1]
            parent = None
            if self.accept('HERITE'):
                parent = self.expect('IDENT', what='un nom de classe parente')[1]
            self.skip_newlines()
            self.expect('OP', '{', '{')
            methods = []
            self.skip_newlines()
            while not self.check('OP', '}'):
                if self.check('EOF'):
                    raise LazError('il manque une accolade fermante } pour la klas', self.peek()[2])
                if not self.check('FONK'):
                    raise LazError('dans une klas, on ne met que des fonctions (fonk nom(moi, ...) { ... })', self.peek()[2])
                self.next()
                mline = self.peek()[2]
                mname = self.expect('IDENT', what='un nom de fonction')[1]
                self.expect('OP', '(', '(')
                params = []
                if not self.check('OP', ')'):
                    params.append(self.expect('IDENT', what='un paramètre')[1])
                    while self.accept('OP', ','):
                        params.append(self.expect('IDENT', what='un paramètre')[1])
                self.expect('OP', ')', ')')
                if not params:
                    raise LazError(f"la fonction « {mname} » d'une klas doit avoir « moi » comme premier paramètre", mline)
                body = self.parse_block()
                methods.append((mname, params, body, mline))
                self.skip_newlines()
            self.expect('OP', '}', '}')
            return ('klas', name, parent, methods, line)

        if self.accept('IMPORTE'):
            tok2 = self.peek()
            if tok2[0] != 'STRING':
                raise LazError('importe demande un nom de fichier entre guillemets : importe "outils.laz"', line)
            self.next()
            return ('importe', tok2[1], line)

        if self.accept('ESSAIE'):
            body = self.parse_block()
            self.skip_newlines()
            self.expect('RATTRAPE', what='rattrape')
            errname = self.expect('IDENT', what="un nom pour l'erreur (ex : rattrape probleme { ... })")[1]
            handler = self.parse_block()
            return ('essaie', body, errname, handler, line)

        # expression ou affectation
        expr = self.parse_expression()
        tok2 = self.peek()
        est_compose = tok2[0] == 'OP' and tok2[1] in ('+=', '-=', '*=', '/=')
        if self.check('OP', '=') or est_compose:
            op = self.next()[1]
            value = self.parse_expression()
            if est_compose:
                # x += 5 devient x = x + 5 (pareil pour -= *= /=)
                value = ('binop', op[0], expr, value, line)
            if expr[0] == 'var':
                return ('assign', expr[1], value, line)
            if expr[0] == 'index':
                return ('assign_index', expr[1], expr[2], value, line)
            if expr[0] == 'attr':
                return ('assign_attr', expr[1], expr[2], value, line)
            raise LazError("on ne peut affecter une valeur qu'à une variable, un élément de liste/dico ou une propriété d'objet", line)
        return ('expr', expr, line)

    def parse_kan(self, line):
        cond = self.parse_expression()
        body = self.parse_block()
        else_branch = None
        # autoriser un retour à la ligne avant « sinon »
        save = self.pos
        self.skip_newlines()
        if self.accept('SINON'):
            if self.accept('KAN'):
                else_branch = ('block', [self.parse_kan(self.peek()[2])])
            else:
                else_branch = self.parse_block()
        else:
            self.pos = save
        return ('kan', cond, body, else_branch, line)

    # ---------- expressions ----------

    def parse_expression(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while True:
            if self.accept('OU') or (self.check('OP', '||') and self.next()):
                right = self.parse_and()
                left = ('or', left, right)
            else:
                break
        return left

    def parse_and(self):
        left = self.parse_not()
        while True:
            if self.accept('ET') or (self.check('OP', '&&') and self.next()):
                right = self.parse_not()
                left = ('and', left, right)
            else:
                break
        return left

    def parse_not(self):
        if self.accept('NON') or (self.check('OP', '!') and self.next()):
            return ('not', self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_range()
        tok = self.peek()
        if tok[0] == 'OP' and tok[1] in ('==', '!=', '<', '>', '<=', '>='):
            op = self.next()[1]
            right = self.parse_range()
            return ('cmp', op, left, right, tok[2])
        return left

    def parse_range(self):
        left = self.parse_additive()
        tok = self.peek()
        if tok[0] == 'OP' and tok[1] == '..':
            self.next()
            right = self.parse_additive()
            return ('range', left, right, tok[2])
        return left

    def parse_additive(self):
        left = self.parse_term()
        while True:
            tok = self.peek()
            if tok[0] == 'OP' and tok[1] in ('+', '-'):
                op = self.next()[1]
                right = self.parse_term()
                left = ('binop', op, left, right, tok[2])
            else:
                break
        return left

    def parse_term(self):
        left = self.parse_unary()
        while True:
            tok = self.peek()
            if tok[0] == 'OP' and tok[1] in ('*', '/', '%'):
                op = self.next()[1]
                right = self.parse_unary()
                left = ('binop', op, left, right, tok[2])
            else:
                break
        return left

    def parse_unary(self):
        tok = self.peek()
        if tok[0] == 'OP' and tok[1] == '-':
            self.next()
            return ('neg', self.parse_unary(), tok[2])
        return self.parse_postfix()

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            tok = self.peek()
            if tok[0] == 'OP' and tok[1] == '(':
                self.next()
                args = []
                if not self.check('OP', ')'):
                    args.append(self.parse_expression())
                    while self.accept('OP', ','):
                        args.append(self.parse_expression())
                self.expect('OP', ')', ')')
                expr = ('call', expr, args, tok[2])
            elif tok[0] == 'OP' and tok[1] == '[':
                self.next()
                index = self.parse_expression()
                self.expect('OP', ']', ']')
                expr = ('index', expr, index, tok[2])
            elif tok[0] == 'OP' and tok[1] == '.':
                self.next()
                name = self.expect('IDENT', what='un nom de propriété')[1]
                expr = ('attr', expr, name, tok[2])
            else:
                break
        return expr

    def parse_primary(self):
        tok = self.peek()

        if tok[0] == 'NUMBER':
            self.next()
            return ('num', tok[1])
        if tok[0] == 'STRING':
            self.next()
            return ('str', tok[1])
        if tok[0] == 'VRAI':
            self.next()
            return ('bool', True)
        if tok[0] == 'FAUX':
            self.next()
            return ('bool', False)
        if tok[0] == 'WALU':
            self.next()
            return ('walu',)
        if tok[0] == 'IDENT':
            self.next()
            return ('var', tok[1], tok[2])
        if tok[0] == 'OP' and tok[1] == '(':
            self.next()
            expr = self.parse_expression()
            self.expect('OP', ')', ')')
            return expr
        if tok[0] == 'OP' and tok[1] == '[':
            self.next()
            items = []
            self.skip_newlines()
            if not self.check('OP', ']'):
                items.append(self.parse_expression())
                while self.accept('OP', ','):
                    self.skip_newlines()
                    items.append(self.parse_expression())
                self.skip_newlines()
            self.expect('OP', ']', ']')
            return ('list', items, tok[2])
        if tok[0] == 'OP' and tok[1] == '{':
            self.next()
            pairs = []
            self.skip_newlines()
            if not self.check('OP', '}'):
                while True:
                    self.skip_newlines()
                    key = self.parse_expression()
                    self.skip_newlines()
                    self.expect('OP', ':', ':')
                    self.skip_newlines()
                    value = self.parse_expression()
                    pairs.append((key, value))
                    self.skip_newlines()
                    if not self.accept('OP', ','):
                        break
                self.skip_newlines()
            self.expect('OP', '}', '}')
            return ('dict', pairs, tok[2])

        trouve = tok[1] if tok[1] is not None else tok[0]
        trouve = {'NEWLINE': 'une fin de ligne', 'EOF': 'la fin du fichier'}.get(trouve, trouve)
        raise LazError(f"expression invalide, je ne comprends pas « {trouve} » (il manque peut-être une valeur)", tok[2])

# ============================================================
#  ENVIRONNEMENT (portée des variables)
# ============================================================

def distance_dl(a, b):
    """Distance de Damerau-Levenshtein (une inversion de deux lettres voisines compte pour une faute)."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cout = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cout)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(a)][len(b)]


PY_DISPONIBLES = 'abs, float, input, int, len, max, min, print, range, round, sorted, str, sum'
PY_INDISPONIBLES = {'enumerate', 'zip', 'map', 'filter', 'list', 'dict', 'set', 'tuple', 'open', 'type',
                    'isinstance', 'any', 'all', 'reversed', 'chr', 'ord', 'pow', 'divmod', 'hex', 'bin',
                    'format', 'bool', 'repr', 'iter', 'next', 'hash', 'id', 'eval', 'exec', 'dir', 'help',
                    'getattr', 'setattr', 'hasattr', 'callable', 'super', 'object', 'frozenset', 'bytes'}


def message_variable_inconnue(env, name):
    """v11.4 : le même message dans les deux moteurs, avec le nom le plus proche s'il y en a un."""
    if MODE_PYTHON['actif'] and name in PY_INDISPONIBLES:
        return f"{name}() n'est pas encore disponible dans le mode Python (disponibles : {PY_DISPONIBLES})"
    seuil = 1 if len(name) <= 4 else 2
    meilleur, meilleure_d = None, seuil + 1
    vus = set()
    e = env
    while e is not None:
        for nom, val in e.vars.items():
            if nom in vus or nom == name or nom.startswith('__'):
                continue
            vus.add(nom)
            if MODE_PYTHON['actif'] and isinstance(val, tuple) and val and val[0] == 'builtin':
                continue
            if abs(len(nom) - len(name)) > seuil:
                continue
            d = distance_dl(name, nom)
            if d < meilleure_d:
                meilleur, meilleure_d = nom, d
        e = e.parent
    if meilleur is not None:
        return f"la variable « {name} » n'existe pas. Tu voulais peut-être dire « {meilleur} » ?"
    if MODE_PYTHON['actif']:
        return f"la variable « {name} » n'existe pas (déclare-la d'abord avec : {name} = ...)"
    return f"la variable « {name} » n'existe pas (déclare-la avec : laz {name} = ...)"


class Env:
    def __init__(self, parent=None):
        self.vars = {}
        self.parent = parent

    def get(self, name, line=None):
        env = self
        while env is not None:
            if name in env.vars:
                return env.vars[name]
            env = env.parent
        raise LazError(message_variable_inconnue(self, name), line)

    def declare(self, name, value):
        self.vars[name] = value

    def assign(self, name, value, line=None):
        env = self
        while env is not None:
            if name in env.vars:
                env.vars[name] = value
                return
            env = env.parent
        raise LazError(message_variable_inconnue(self, name), line)

# ============================================================
#  VALEURS ET FONCTIONS
# ============================================================

class LazFunction:
    def __init__(self, name, params, body, env):
        self.name = name
        self.params = params
        self.body = body
        self.env = env

class LazClass:
    def __init__(self, name, methods, parent=None):
        self.name = name
        self.methods = methods   # dict : nom -> LazFunction
        self.parent = parent

    def find_method(self, name):
        k = self
        while k is not None:
            if name in k.methods:
                return k.methods[name]
            k = k.parent
        return None

class LazInstance:
    def __init__(self, klass):
        self.klass = klass
        self.fields = {}

class BoundMethod:
    def __init__(self, fn, instance):
        self.fn = fn
        self.instance = instance

def texte_decimal(v):
    """v12 : 0.1 + 0.2 s'affiche 0.3, comme dans le playground (10 décimales au plus)."""
    if not math.isfinite(v) or abs(v) >= 1e15:
        return str(v)
    x = v * 1e10
    bas = math.floor(x)
    r = (bas + 1 if x - bas >= 0.5 else bas) / 1e10   # le même arrondi que Math.round en JavaScript
    if r.is_integer():
        return str(int(r))
    if abs(r) < 1e-6:
        return repr(r).replace('e-0', 'e-')
    return f'{r:.10f}'.rstrip('0') if abs(r) < 1e-4 else repr(r)

def to_text(value):
    if value is None:
        return 'walu'
    if value is True:
        return 'vrai'
    if value is False:
        return 'faux'
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        return texte_decimal(value)
    if isinstance(value, list):
        return '[' + ', '.join(
            f'"{v}"' if isinstance(v, str) else to_text(v) for v in value
        ) + ']'
    if isinstance(value, dict):
        parts = []
        for k, v in value.items():
            ks = f'"{k}"' if isinstance(k, str) else to_text(k)
            vs = f'"{v}"' if isinstance(v, str) else to_text(v)
            parts.append(f'{ks}: {vs}')
        return '{' + ', '.join(parts) + '}'
    if isinstance(value, LazFunction):
        return f'<fonk {value.name}>'
    if isinstance(value, LazClass):
        return f'<klas {value.name}>'
    if isinstance(value, LazInstance):
        return f'<objet {value.klass.name}>'
    if isinstance(value, BoundMethod):
        return f'<fonk {value.fn.name}>'
    return str(value)

def is_truthy(value):
    if value is None or value is False:
        return False
    if value is True:
        return True
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, (str, list, dict)):
        return len(value) > 0
    return True

INTERP_RE = re.compile(r'\{([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\}')

def interpolate(s, env):
    """Interpolation v4.0 : "Salut {nom}" remplace {nom} par la variable.
    {{ et }} donnent des accolades littérales ; une variable inconnue reste telle quelle."""
    if '{' not in s:
        return s
    s2 = s.replace('{{', '\x00').replace('}}', '\x01')
    def rep(m):
        parts = m.group(1).split('.')   # v11.2 : {moi.nom}, {joueur.arme.nom}
        e = env
        while e is not None:
            if parts[0] in e.vars:
                val = e.vars[parts[0]]
                break
            e = e.parent
        else:
            return m.group(0)
        for p in parts[1:]:
            if isinstance(val, LazInstance) and p in val.fields:
                val = val.fields[p]
            else:
                return m.group(0)       # chemin inconnu : le texte reste tel quel
        return to_text(val)
    s2 = INTERP_RE.sub(rep, s2)
    return s2.replace('\x00', '{').replace('\x01', '}')

def check_number(value, line, contexte='cette opération'):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LazError(f"{contexte} demande un nombre, pas « {to_text(value)} »", line)
    return value

# ============================================================
#  FONCTIONS INTÉGRÉES
# ============================================================

def make_builtins(env, interp=None):

    def b_vox(args, line):
        print(' '.join(to_text(a) for a in args))
        return None

    def b_demand(args, line):
        if interp is not None and interp.en_defi:
            raise DefiImpossible('defie() ne sait pas tester une fonction qui pose des questions avec demand()', line)
        prompt = to_text(args[0]) if args else ''
        try:
            return input(prompt)
        except EOFError:
            return ''

    def b_nombre(args, line):
        _need(args, 1, 'nombre', line)
        v = args[0]
        if isinstance(v, bool):
            return 1 if v else 0
        if isinstance(v, (int, float)):
            return v
        try:
            f = float(str(v).strip().replace(',', '.'))
            return int(f) if f.is_integer() else f
        except (ValueError, TypeError):
            raise LazError(f"impossible de convertir « {to_text(v)} » en nombre", line)

    def b_texte(args, line):
        _need(args, 1, 'texte', line)
        return to_text(args[0])

    def b_taille(args, line):
        _need(args, 1, 'taille', line)
        v = args[0]
        if isinstance(v, (str, list, dict)):
            return len(v)
        raise LazError("taille() fonctionne avec un texte, une liste ou un dictionnaire", line)

    def b_ajoute(args, line):
        _need(args, 2, 'ajoute', line)
        if not isinstance(args[0], list):
            raise LazError("ajoute() demande une liste en premier argument", line)
        args[0].append(args[1])
        return args[0]

    def b_retire(args, line):
        _need(args, 2, 'retire', line)
        c = args[0]
        if isinstance(c, dict):
            key = args[1]
            if isinstance(key, bool) or not isinstance(key, (str, int, float)):
                raise LazError("les clés d'un dictionnaire doivent être des textes ou des nombres", line)
            if key not in c:
                raise LazError(f"la clé « {to_text(key)} » n'existe pas dans le dictionnaire", line)
            return c.pop(key)
        if isinstance(c, list):
            idx = int(check_number(args[1], line, 'retire()'))
            if idx < -len(c) or idx >= len(c):
                raise LazError(f"position {idx} hors de la liste (taille {len(c)})", line)
            return c.pop(idx)
        raise LazError("retire() demande une liste ou un dictionnaire en premier argument", line)

    # --- v11.7 : graine(n), un hasard reproductible ---
    # Sans graine, le hasard vient de la machine. Avec graine(n), les tirages
    # (hasard, mesure, mesure_repetee) suivent le générateur mulberry32, écrit
    # à l'identique dans le moteur JavaScript : mêmes tirages sur les deux moteurs.
    graine_etat = {'a': None}

    def _alea():
        a = graine_etat['a']
        if a is None:
            return random.random()
        M = 0xFFFFFFFF
        a = (a + 0x6D2B79F5) & M
        graine_etat['a'] = a
        t = ((a ^ (a >> 15)) * (1 | a)) & M
        t = ((t + ((t ^ (t >> 7)) * (61 | t))) & M) ^ t
        return ((t ^ (t >> 14)) & M) / 4294967296

    def b_graine(args, line):
        _need(args, 1, 'graine', line)
        n = check_number(args[0], line, 'graine()')
        if isinstance(n, float) and not math.isfinite(n) or n != int(n) or abs(n) > 9007199254740991:
            raise LazError('graine() attend un nombre entier, par exemple graine(42)', line)
        graine_etat['a'] = int(n) % 4294967296
        return None

    def b_hasard(args, line):
        _need(args, 2, 'hasard', line)
        a = int(check_number(args[0], line, 'hasard()'))
        b = int(check_number(args[1], line, 'hasard()'))
        lo, hi = min(a, b), max(a, b)
        if graine_etat['a'] is None:
            return random.randint(lo, hi)
        return lo + int(math.floor(_alea() * (hi - lo + 1)))

    # --- v12 : defie(ma_fonction), Larkhré attaque ton code ---
    # Il l'appelle avec beaucoup de valeurs et cherche à casser une promesse.
    # S'il y arrive, il cherche ensuite le cas le plus simple qui casse encore.
    # Si tu donnes les valeurs possibles et qu'il y en a peu, il les essaie TOUTES.
    DEFI_BORDS = [0, 1, -1, 2, -2, 3, 10, -10, 100, -100, 1000, -1000]
    DEFI_ECHELLES = [10, 100, 1000, 10000]

    def b_defie(args, line):
        _need(args, 1, 'defie', line)
        f = args[0]
        if interp is None:
            raise LazError("defie() n'existe pas en version traduite : lance directement « larkhre fichier.laz »", line)
        if not isinstance(f, LazFunction):
            raise LazError("defie() attend une fonction : defie(ma_fonction), sans parenthèses après son nom", line)
        if interp.en_defi:
            raise DefiImpossible('defie() ne peut pas se lancer pendant un autre défi', line)
        nb_params = len(f.params)
        if nb_params == 0:
            raise LazError(f"defie() a besoin d'une fonction avec au moins un paramètre : « {f.name} » n'en a pas", line)
        essais, domaines = 1000, list(args[1:])
        if domaines and isinstance(domaines[0], (int, float)) and not isinstance(domaines[0], bool):
            essais = domaines.pop(0)
            if essais != int(essais) or not 1 <= essais <= 100000:
                raise LazError('defie() : le nombre d\'essais va de 1 à 100000, par exemple defie(ma_fonction, 5000)', line)
            essais = int(essais)
        for d in domaines:
            if not isinstance(d, list) or not d:
                raise LazError('defie() : les valeurs possibles se donnent en intervalle ou en liste, par exemple defie(ma_fonction, 1..100)', line)
        if domaines and len(domaines) != nb_params:
            raise LazError(f"defie() : « {f.name} » a {nb_params} paramètre(s), mais tu as donné {len(domaines)} intervalle(s) ou liste(s)", line)
        combinaisons = 1
        for d in domaines:
            combinaisons *= len(d)
        complet = bool(domaines) and combinaisons <= essais

        # une « position » par paramètre : un rang dans la liste, ou le nombre lui-même
        def valeurs(pos):
            choisies = [domaines[k][p] for k, p in enumerate(pos)] if domaines else list(pos)
            return [list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v for v in choisies]

        def au_hasard(numero):
            if domaines:
                return [int(math.floor(_alea() * len(d))) for d in domaines]
            if nb_params == 1 and numero < len(DEFI_BORDS):
                return [DEFI_BORDS[numero]]
            pos = []
            for _ in range(nb_params):
                if _alea() < 0.3:
                    pos.append(DEFI_BORDS[int(math.floor(_alea() * len(DEFI_BORDS)))])
                else:
                    e = DEFI_ECHELLES[int(math.floor(_alea() * len(DEFI_ECHELLES)))]
                    pos.append(int(math.floor(_alea() * (2 * e + 1))) - e)
            return pos

        effort = [0]   # instructions dépensées : on s'arrête avant de faire attendre trop longtemps

        def tente(pos):
            """None si la fonction tient, sinon l'erreur."""
            interp.pas = MAX_PAS - 200000      # chaque essai a droit à 200 000 instructions
            try:
                interp.call_function(f, valeurs(pos))
            except DefiImpossible:
                raise
            except LazError as e:
                return e
            except RecursionError:
                return LazError('récursion trop profonde (boucle infinie ?)', None)
            finally:
                effort[0] += interp.pas - (MAX_PAS - 200000)
            return None

        def meme_genre(a, b):
            return a.line == b.line and a.message.split(' : ')[0] == b.message.split(' : ')[0]

        # l'état du programme est remis en place après le défi
        avant = dict(interp.globals.vars)
        contenus = [(v, v.copy()) for v in avant.values() if isinstance(v, (list, dict))]
        pas, vitesse, histoire, vues = interp.pas, interp.vitesse, list(interp.histoire), interp.promesses_vues
        interp.en_defi, interp.vitesse, interp.promesses_vues = True, 0, 0
        echec = position = None
        faits = 0
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                suite = itertools.product(*[range(len(d)) for d in domaines]) if complet else None
                while faits < (combinaisons if complet else essais) and effort[0] < MAX_PAS:
                    pos = list(next(suite)) if complet else au_hasard(faits)
                    faits += 1
                    echec = tente(pos)
                    if echec is not None:
                        position = pos
                        break
                simple, erreur, budget = position, echec, 400
                if echec is not None and 'boucle infinie' in echec.message:
                    budget = 15   # chaque essai est long : on cherche moins
                if nb_params == 1 and budget == 400 and echec is not None:
                    for petit in range(min(100, abs(simple[0]))):   # d'abord les toutes petites valeurs
                        e = tente([petit])
                        if e is not None and meme_genre(e, echec):
                            simple, erreur, budget = [petit], e, 0
                            break
                change = echec is not None
                while change and budget > 0:
                    change = False
                    for k in range(nb_params):
                        d = simple[k]
                        while d != 0 and budget > 0:
                            essai = simple[:]
                            essai[k] -= d
                            budget -= 1
                            e = tente(essai)
                            if e is not None and meme_genre(e, echec):
                                simple, erreur, change = essai, e, True
                                d = simple[k]
                            else:
                                d = int(d / 2)
        finally:
            promesses = interp.promesses_vues
            interp.en_defi, interp.vitesse, interp.promesses_vues = False, vitesse, vues
            interp.pas, interp.histoire = pas, histoire
            interp.globals.vars.clear()
            interp.globals.vars.update(avant)
            for v, copie in contenus:
                if isinstance(v, list):
                    v[:] = copie
                else:
                    v.clear()
                    v.update(copie)

        def appel(pos):
            return f"{f.name}({', '.join(valeur_courte(v) for v in valeurs(pos))})"

        coupe = echec is None and faits < (combinaisons if complet else essais)
        if echec is not None:
            print(f"\033[{COULEURS['rouge']}m✘ {f.name} : cassée à l'essai n° {faits}, avec {appel(position)}\033[0m")
            if simple != position:
                print(f"  le cas le plus simple que j'ai trouvé : {appel(simple)}")
            print('  ' + (f'ligne {erreur.line} : ' if erreur.line else '') + erreur.message)
            return False
        bilan = 'toutes les promesses sont tenues' if promesses else 'aucune erreur'
        s = 's' if faits > 1 else ''
        if complet and not coupe:
            print(f"\033[{COULEURS['vert']}m✔ {f.name} : {faits} cas possible{s}, tous essayés, {bilan}\033[0m")
        else:
            print(f"\033[{COULEURS['vert']}m✔ {f.name} : {faits} essai{s}, {bilan}\033[0m")
        if not promesses:
            print("  mais elle n'a fait aucune promesse : ajoute « promet » pour dire ce qui doit être vrai")
        elif coupe:
            print("  je me suis arrêté avant la fin, car la fonction est longue à exécuter : ce n'est pas une preuve")
        elif not complet:
            print("  ce n'est pas une preuve : il existe peut-être un cas que je n'ai pas essayé")
        return True

    def b_arondi(args, line):
        if not args:
            _need(args, 1, 'arondi', line)
        v = check_number(args[0], line, 'arondi()')
        nd = int(check_number(args[1], line, 'arondi()')) if len(args) > 1 else 0
        r = round(v, nd)
        return int(r) if nd == 0 else r

    def b_majus(args, line):
        _need(args, 1, 'majus', line)
        return to_text(args[0]).upper()

    def b_minus(args, line):
        _need(args, 1, 'minus', line)
        return to_text(args[0]).lower()

    def b_koupe(args, line):
        _need(args, 2, 'koupe', line)
        return to_text(args[0]).split(to_text(args[1]))

    def b_tri(args, line):
        _need(args, 1, 'tri', line)
        if not isinstance(args[0], list):
            raise LazError("tri() demande une liste", line)
        try:
            return sorted(args[0])
        except TypeError:
            raise LazError("tri() ne peut pas trier des types mélangés", line)

    def b_tip(args, line):
        _need(args, 1, 'tip', line)
        v = args[0]
        if v is None: return 'walu'
        if isinstance(v, bool): return 'buli'
        if isinstance(v, (int, float)): return 'nombre'
        if isinstance(v, str): return 'texte'
        if isinstance(v, list): return 'liste'
        if isinstance(v, dict): return 'dico'
        if isinstance(v, LazInstance): return v.klass.name
        if isinstance(v, LazClass): return 'klas'
        if isinstance(v, (LazFunction, BoundMethod)): return 'fonk'
        if callable(v): return 'fonk'
        return type(v).__name__  # objets des programmes traduits en Python

    def b_cles(args, line):
        _need(args, 1, 'cles', line)
        if not isinstance(args[0], dict):
            raise LazError('cles() demande un dictionnaire', line)
        return list(args[0].keys())

    def b_valeurs(args, line):
        _need(args, 1, 'valeurs', line)
        if not isinstance(args[0], dict):
            raise LazError('valeurs() demande un dictionnaire', line)
        return list(args[0].values())

    def b_contient(args, line):
        _need(args, 2, 'contient', line)
        c, x = args[0], args[1]
        if isinstance(c, dict):
            return x in c
        if isinstance(c, list):
            return x in c
        if isinstance(c, str):
            return to_text(x) in c
        raise LazError('contient() demande un texte, une liste ou un dictionnaire en premier argument', line)

    def b_colle(args, line):
        _need(args, 2, 'colle', line)
        if not isinstance(args[0], list):
            raise LazError('colle() demande une liste en premier argument', line)
        return to_text(args[1]).join(to_text(x) for x in args[0])

    def b_remplace(args, line):
        _need(args, 3, 'remplace', line)
        return to_text(args[0]).replace(to_text(args[1]), to_text(args[2]))

    def b_lis_fichier(args, line):
        _need(args, 1, 'lis_fichier', line)
        chemin = to_text(args[0])
        try:
            with open(chemin, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            raise LazError(f"fichier introuvable : {chemin}", line)
        except OSError as e:
            raise LazError(f"impossible de lire « {chemin} » : {e}", line)

    def b_ecris_fichier(args, line):
        _need(args, 2, 'ecris_fichier', line)
        chemin = to_text(args[0])
        try:
            with open(chemin, 'w', encoding='utf-8') as f:
                f.write(to_text(args[1]))
            return None
        except OSError as e:
            raise LazError(f"impossible d'écrire « {chemin} » : {e}", line)

    def b_ajoute_fichier(args, line):
        _need(args, 2, 'ajoute_fichier', line)
        chemin = to_text(args[0])
        try:
            with open(chemin, 'a', encoding='utf-8') as f:
                f.write(to_text(args[1]))
            return None
        except OSError as e:
            raise LazError(f"impossible d'écrire « {chemin} » : {e}", line)

    def b_fichier_existe(args, line):
        _need(args, 1, 'fichier_existe', line)
        return os.path.exists(to_text(args[0]))

    # --- nouveautés v3.0 : la couleur ! ---

    COULEURS = {
        'rouge': '31', 'vert': '32', 'jaune': '33', 'bleu': '34',
        'violet': '35', 'cyan': '36', 'blanc': '37', 'or': '93',
        'gris': '90', 'rose': '95', 'noir': '30',
    }
    STYLES = {'gras': '1', 'souligne': '4', 'souligné': '4'}

    def b_vox_couleur(args, line):
        _need(args, 2, 'vox_couleur', line)
        couleur = to_text(args[-1]).lower()
        if couleur not in COULEURS:
            dispo = ', '.join(sorted(COULEURS))
            raise LazError(f"couleur inconnue « {couleur} » (disponibles : {dispo})", line)
        texte_v = ' '.join(to_text(a) for a in args[:-1])
        print(f"\033[{COULEURS[couleur]}m{texte_v}\033[0m")
        return None

    def b_stylise(args, line):
        _need(args, 2, 'stylise', line)
        style = to_text(args[1]).lower()
        code = COULEURS.get(style) or STYLES.get(style)
        if code is None:
            dispo = ', '.join(sorted(list(COULEURS) + ['gras', 'souligne']))
            raise LazError(f"style inconnu « {style} » (disponibles : {dispo})", line)
        return f"\033[{code}m{to_text(args[0])}\033[0m"

    def b_efface_ecran(args, line):
        print('\033[2J\033[H', end='')
        return None

    def b_echoue(args, line):
        _need(args, 1, 'echoue', line)
        raise LazError(to_text(args[0]), line)

    def b_ralenti(args, line):
        _need(args, 1, 'ralenti', line)
        v = check_number(args[0], line, 'ralenti()')
        if interp is not None:
            interp.vitesse = min(3, max(0, v))
        # en mode traduit (turbo), ralenti() est ignoré — logique !
        return None

    # --- nouveautés v6.0 : le mode JEU (temps réel) ! ---
    # chaque_image(f) enregistre une fonction appelée ~30 fois par seconde.
    # Le programme principal se termine, PUIS la boucle de jeu démarre :
    # une fenêtre s'ouvre (Python) ou la toile s'anime (playground).

    SONS_CONNUS = ('clic', 'defaite', 'explosion', 'moteur', 'piece', 'saut', 'victoire')

    def b_chaque_image(args, line):
        _need(args, 1, 'chaque_image', line)
        f = args[0]
        if not isinstance(f, LazFunction):
            raise LazError("chaque_image() attend une fonction : chaque_image(ma_fonction) — sans parenthèses après son nom", line)
        if interp is None:
            raise LazError("le mode jeu n'existe pas en version traduite : lance directement « larkhre fichier.laz »", line)
        interp.frame_fn = f
        return None

    def b_touche_pressee(args, line):
        _need(args, 1, 'touche_pressee', line)
        nom = to_text(args[0]).lower()
        if interp is not None and interp.jeu_touches is not None:
            return nom in interp.jeu_touches
        return False

    def b_arrete_jeu(args, line):
        if interp is not None:
            interp.jeu_fini = True
        return None

    def b_joue_son(args, line):
        _need(args, 1, 'joue_son', line)
        if interp is not None and interp.en_defi:
            return None
        nom = to_text(args[0]).lower()
        if nom not in SONS_CONNUS:
            raise LazError(f"son inconnu « {nom} » (disponibles : {', '.join(SONS_CONNUS)})", line)
        if interp is not None and interp.jeu_son is not None:
            try:
                interp.jeu_son(nom)
            except Exception:
                pass
        return None

    # --- nouveauté v8.0 : Larkhré PARLE ! ---
    # v11.6 : réglages de la voix (nom, vitesse, hauteur)
    reglage_voix = {'nom': '', 'vitesse': 0.95, 'hauteur': 1.0}

    def _voix_disponibles():
        """Les voix françaises installées sur l'ordinateur ; une liste vide si on ne sait pas les lister."""
        try:
            if sys.platform == 'win32':
                r = subprocess.run(['PowerShell', '-NoProfile', '-Command',
                                    "Add-Type -AssemblyName System.Speech; "
                                    "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | "
                                    "ForEach-Object { $_.VoiceInfo.Culture.Name + '|' + $_.VoiceInfo.Name }"],
                                   capture_output=True, text=True, timeout=20)
                return [l.split('|', 1)[1].strip() for l in r.stdout.splitlines()
                        if '|' in l and l.lower().startswith('fr')]
            if sys.platform == 'darwin':
                r = subprocess.run(['say', '-v', '?'], capture_output=True, text=True, timeout=20)
                voix = []
                for l in r.stdout.splitlines():
                    m = re.match(r'^(.+?)\s{2,}(fr[_-][A-Za-z]+)', l)
                    if m:
                        voix.append(m.group(1).strip())
                return voix
            r = subprocess.run(['espeak', '--voices=fr'], capture_output=True, text=True, timeout=20)
            return [p.split()[3] for p in r.stdout.splitlines()[1:] if len(p.split()) >= 4]
        except Exception:
            return []

    def b_voix_disponibles(args, line):
        return _voix_disponibles()

    def b_regle_voix(args, line):
        if len(args) < 1 or len(args) > 3:
            raise LazError('regle_voix(nom, vitesse, hauteur) : par exemple regle_voix("Google français", 0.85, 0.8)', line)
        nom = to_text(args[0])
        vitesse = check_number(args[1], line, 'regle_voix()') if len(args) > 1 else 0.95
        hauteur = check_number(args[2], line, 'regle_voix()') if len(args) > 2 else 1
        if vitesse < 0.5 or vitesse > 2:
            raise LazError('regle_voix() : la vitesse va de 0.5 (lent) à 2 (rapide), 1 est la vitesse normale', line)
        if hauteur < 0 or hauteur > 2:
            raise LazError('regle_voix() : la hauteur va de 0 (grave) à 2 (aigu), 1 est la hauteur normale', line)
        choisie = nom
        if nom != '':
            liste = _voix_disponibles()
            if liste:
                petit = nom.lower()
                choisie = next((v for v in liste if v.lower() == petit), None) or \
                    next((v for v in liste if petit in v.lower()), None)
                if choisie is None:
                    raise LazError(f"la voix « {nom} » n'est pas installée sur cet appareil. Voix disponibles : {', '.join(liste)}", line)
        reglage_voix.update(nom=choisie, vitesse=vitesse, hauteur=hauteur)
        return None

    def b_dis(args, line):
        _need(args, 1, 'dis', line)
        if interp is not None and interp.en_defi:
            return None
        texte = ' '.join(to_text(a) for a in args)
        nom, vitesse, hauteur = reglage_voix['nom'], reglage_voix['vitesse'], reglage_voix['hauteur']
        try:
            if sys.platform == 'win32':
                sur = texte.replace("'", ' ').replace('"', ' ')
                choix = ("$s.SelectVoice('" + nom.replace("'", ' ') + "'); ") if nom else ''
                debit = max(-10, min(10, int(round((vitesse - 1) * 10))))
                subprocess.run(['PowerShell', '-NoProfile', '-Command',
                                "Add-Type -AssemblyName System.Speech; "
                                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                                + choix + "$s.Rate = " + str(debit) + "; "
                                "$s.Speak('" + sur + "')"],
                               capture_output=True, timeout=60)
            elif sys.platform == 'darwin':
                subprocess.run(['say'] + (['-v', nom] if nom else []) + ['-r', str(int(175 * vitesse)), texte],
                               capture_output=True, timeout=60)
            else:
                for cmd in (['spd-say', '-w', '-r', str(int((vitesse - 1) * 100)), '-p', str(int((hauteur - 1) * 100)), texte],
                            ['espeak', '-v', nom or 'fr', '-s', str(int(175 * vitesse)), '-p', str(int(50 * hauteur)), texte]):
                    try:
                        subprocess.run(cmd, capture_output=True, timeout=60)
                        break
                    except FileNotFoundError:
                        continue
        except Exception:
            pass
        return None

    # --- nouveauté v9.0 : Larkhré ECOUTE (reconnaissance vocale) ---
    def b_ecoute(args, line):
        prompt = to_text(args[0]) if args else ''
        # Sur ordinateur : pas encore de micro — on bascule sur le clavier.
        try:
            reponse = input('🎤 ' + prompt + " (l'écoute vocale marche dans le playground — ici, tape ta réponse) ")
        except EOFError:
            reponse = ''
        return reponse

    # --- aides internes du mode Python (v11) ---
    def b_plage(args, line):
        _need(args, 1, 'range', line)
        vals = [int(check_number(a, line, 'range()')) for a in args]
        if len(vals) == 1:
            return list(range(vals[0]))
        if len(vals) == 2:
            return list(range(vals[0], vals[1]))
        if vals[2] == 0:
            raise LazError('range() : le pas ne peut pas être zéro', line)
        return list(range(vals[0], vals[1], vals[2]))

    def b_ent(args, line):
        _need(args, 1, 'int', line)
        v = args[0]
        if isinstance(v, bool):
            return 1 if v else 0
        if isinstance(v, (int, float)):
            return int(v)
        if isinstance(v, str):
            try:
                return int(float(v.strip().replace(',', '.')))
            except ValueError:
                raise LazError(f"impossible de convertir « {to_text(v)} » en nombre entier", line)
        raise LazError('int() attend un nombre ou un texte', line)

    def b_abs(args, line):
        _need(args, 1, 'abs', line)
        return abs(check_number(args[0], line, 'abs()'))

    # --- v11.4 : sum(), min(), max() pour le mode Python ---
    def _valeurs_numeriques(args, line, nom):
        if len(args) == 1 and isinstance(args[0], list):
            valeurs = args[0]
        elif len(args) == 1 and isinstance(args[0], dict):
            valeurs = list(args[0].keys())
        else:
            valeurs = list(args)
        if not valeurs:
            raise LazError(f"{nom}() a reçu une liste vide", line)
        return valeurs

    def b_somme(args, line):
        if len(args) not in (1, 2) or not isinstance(args[0], list):
            raise LazError("sum() attend une liste de nombres, par exemple sum([1, 2, 3])", line)
        total = args[1] if len(args) == 2 else 0
        total = check_number(total, line, 'sum()')
        for v in args[0]:
            total = total + check_number(v, line, 'sum()')
        return total

    def _comparable(valeurs, line, nom):
        if all(isinstance(v, str) for v in valeurs):
            return valeurs
        return [check_number(v, line, nom) for v in valeurs]

    def b_min(args, line):
        return min(_comparable(_valeurs_numeriques(args, line, 'min'), line, 'min()'))

    def b_max(args, line):
        return max(_comparable(_valeurs_numeriques(args, line, 'max'), line, 'max()'))

    # --- nouveautés v10.0 : Larkhré QUANTIQUE ! ---
    # Un vrai simulateur quantique pédagogique : vecteur d'état complet,
    # portes H/X/Z/CNOT, mesure avec effondrement. Jusqu'à 10 qubits.
    etat_q = {'n': 0, 'amp': [], 'journal': [], 'bits': {}}   # journal : les portes appliquées ; bits : les résultats de mesure

    def _quantique_requis(line):
        if etat_q['n'] == 0:
            raise LazError("appelle d'abord qubits(n) pour créer ton registre quantique", line)

    def _bit(idx, q):
        return (idx >> (etat_q['n'] - 1 - q)) & 1

    def _verifie_qubit(v, line, nom):
        q = check_number(v, line, nom)
        q = int(q)
        if q < 0 or q >= etat_q['n']:
            raise LazError(f"{nom} : le qubit {q} n'existe pas (registre de {etat_q['n']} qubits, numérotés de 0 à {etat_q['n'] - 1})", line)
        return q

    def b_qubits(args, line):
        _need(args, 1, 'qubits', line)
        n = int(check_number(args[0], line, 'qubits()'))
        if n < 1 or n > 10:
            raise LazError('qubits() : entre 1 et 10 qubits (chaque qubit DOUBLE la mémoire du simulateur !)', line)
        etat_q['n'] = n
        etat_q['amp'] = [0j] * (2 ** n)
        etat_q['amp'][0] = 1 + 0j
        etat_q['journal'] = []
        etat_q['bits'] = {}
        return None

    def _porte_1q(q, m00, m01, m10, m11):
        amp = etat_q['amp']
        pas = 2 ** (etat_q['n'] - 1 - q)
        for i in range(len(amp)):
            if (i // pas) % 2 == 0:
                j = i + pas
                a0, a1 = amp[i], amp[j]
                amp[i] = m00 * a0 + m01 * a1
                amp[j] = m10 * a0 + m11 * a1

    def b_superpose(args, line):
        _need(args, 1, 'superpose', line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, 'superpose()')
        r = 1 / (2 ** 0.5)
        _porte_1q(q, r, r, r, -r)
        etat_q['journal'].append(('h', q))
        return None

    def b_porte_x(args, line):
        _need(args, 1, 'porte_x', line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, 'porte_x()')
        _porte_1q(q, 0, 1, 1, 0)
        etat_q['journal'].append(('x', q))
        return None

    def b_porte_z(args, line):
        _need(args, 1, 'porte_z', line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, 'porte_z()')
        _porte_1q(q, 1, 0, 0, -1)
        etat_q['journal'].append(('z', q))
        return None

    # --- v11.8 : les portes Y, S, T et les rotations (angle en degrés) ---
    def b_porte_y(args, line):
        _need(args, 1, 'porte_y', line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, 'porte_y()')
        _porte_1q(q, 0, -1j, 1j, 0)
        etat_q['journal'].append(('y', q))
        return None

    def b_porte_s(args, line):
        _need(args, 1, 'porte_s', line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, 'porte_s()')
        _porte_1q(q, 1, 0, 0, 1j)
        etat_q['journal'].append(('s', q))
        return None

    def b_porte_t(args, line):
        _need(args, 1, 'porte_t', line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, 'porte_t()')
        r = 1 / (2 ** 0.5)
        _porte_1q(q, 1, 0, 0, complex(r, r))
        etat_q['journal'].append(('t', q))
        return None

    def _rotation(args, line, nom, axe):
        _need(args, 2, nom, line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, nom + '()')
        degres = check_number(args[1], line, nom + '()')
        if isinstance(degres, float) and not math.isfinite(degres):
            raise LazError(f"{nom}() : l'angle est un nombre de degrés, par exemple {nom}(0, 90)", line)
        demi = degres * math.pi / 360
        c, s = math.cos(demi), math.sin(demi)
        if axe == 'x':
            _porte_1q(q, c, complex(0, -s), complex(0, -s), c)
        elif axe == 'y':
            _porte_1q(q, c, -s, s, c)
        else:
            _porte_1q(q, complex(c, -s), 0, 0, complex(c, s))
        etat_q['journal'].append(('r' + axe, q, degres))
        return None

    def b_rotation_x(args, line):
        return _rotation(args, line, 'rotation_x', 'x')

    def b_rotation_y(args, line):
        return _rotation(args, line, 'rotation_y', 'y')

    def b_rotation_z(args, line):
        return _rotation(args, line, 'rotation_z', 'z')

    # --- v11.8 : les portes conditionnelles (si la mesure d'un qubit a donné 1) ---
    def _porte_si(args, line, nom, porte):
        _need(args, 2, nom, line)
        _quantique_requis(line)
        m = _verifie_qubit(args[0], line, nom + '()')
        t = _verifie_qubit(args[1], line, nom + '()')
        if m == t:
            raise LazError(f"{nom}() : le qubit mesuré et la cible doivent être différents", line)
        if m not in etat_q['bits']:
            raise LazError(f"{nom}() : mesure d'abord le qubit {m} avec mesure({m})", line)
        if etat_q['bits'][m] == 1:
            if porte == 'x':
                _porte_1q(t, 0, 1, 1, 0)
            else:
                _porte_1q(t, 1, 0, 0, -1)
        etat_q['journal'].append(('si', porte, m, t))
        return None

    def b_porte_x_si(args, line):
        return _porte_si(args, line, 'porte_x_si', 'x')

    def b_porte_z_si(args, line):
        return _porte_si(args, line, 'porte_z_si', 'z')

    def b_intrique(args, line):
        _need(args, 2, 'intrique', line)
        _quantique_requis(line)
        c = _verifie_qubit(args[0], line, 'intrique()')
        t = _verifie_qubit(args[1], line, 'intrique()')
        if c == t:
            raise LazError("intrique() : le qubit de contrôle et la cible doivent être différents", line)
        amp = etat_q['amp']
        pas = 2 ** (etat_q['n'] - 1 - t)
        for i in range(len(amp)):
            if _bit(i, c) == 1 and _bit(i, t) == 0:
                j = i + pas
                amp[i], amp[j] = amp[j], amp[i]
        etat_q['journal'].append(('cx', c, t))
        return None

    def b_mesure(args, line):
        _need(args, 1, 'mesure', line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, 'mesure()')
        amp = etat_q['amp']
        p1 = sum(abs(a) ** 2 for i, a in enumerate(amp) if _bit(i, q) == 1)
        resultat = 1 if _alea() < p1 else 0
        etat_q['journal'].append(('mesure', q))
        etat_q['bits'][q] = resultat
        norme = 0.0
        for i in range(len(amp)):
            if _bit(i, q) != resultat:
                amp[i] = 0j
            else:
                norme += abs(amp[i]) ** 2
        if norme > 0:
            norme = norme ** 0.5
            for i in range(len(amp)):
                amp[i] = amp[i] / norme
        return resultat

    def b_probabilites(args, line):
        _quantique_requis(line)
        n = etat_q['n']
        d = {}
        for i, a in enumerate(etat_q['amp']):
            p = abs(a) ** 2
            if p > 1e-9:
                cle = format(i, '0' + str(n) + 'b')
                d[cle] = round(p, 4)
        return d

    # --- v11.7 : exporte_qasm(), le circuit au format OpenQASM 3 ---
    # Le texte renvoyé décrit les portes appliquées depuis le dernier qubits(n),
    # dans le format que lisent les vrais ordinateurs quantiques.
    def b_exporte_qasm(args, line):
        # exporte_qasm() : OpenQASM 3. exporte_qasm(2) : OpenQASM 2.0, le format de l'éditeur IBM Quantum Composer.
        if len(args) > 1:
            raise LazError('exporte_qasm() prend au plus 1 argument : la version, 2 ou 3', line)
        version = 3
        if args:
            version = check_number(args[0], line, 'exporte_qasm()')
            if version not in (2, 3):
                raise LazError('exporte_qasm() : la version est 2 ou 3, par exemple exporte_qasm(2)', line)
        _quantique_requis(line)
        n = etat_q['n']
        if version == 2:
            lignes = ['OPENQASM 2.0;', 'include "qelib1.inc";',
                      '// Circuit Larkhre (larkhre.github.io)',
                      f'qreg q[{n}];', f'creg c[{n}];']
        else:
            lignes = ['OPENQASM 3.0;', 'include "stdgates.inc";',
                      '// Circuit écrit en Larkhré (larkhre.github.io)',
                      f'qubit[{n}] q;', f'bit[{n}] c;']
        mesure_vue = False
        porte_apres_mesure = False
        corps = []
        for op in etat_q['journal']:
            if op[0] == 'mesure':
                mesure_vue = True
                corps.append(f'measure q[{op[1]}] -> c[{op[1]}];' if version == 2 else f'c[{op[1]}] = measure q[{op[1]}];')
                continue
            if op[0] == 'si':
                if version == 2:
                    raise LazError("exporte_qasm(2) : les portes conditionnelles (porte_x_si, porte_z_si) ne s'exportent qu'en OpenQASM 3 : utilise exporte_qasm()", line)
                corps.append(f'if (c[{op[2]}]) {{ {op[1]} q[{op[3]}]; }}')   # forme acceptée par IBM Quantum Composer
                continue
            if mesure_vue:
                porte_apres_mesure = True
            if op[0] == 'cx':
                corps.append(f'cx q[{op[1]}], q[{op[2]}];')
            elif op[0] in ('rx', 'ry', 'rz'):
                corps.append(f'{op[0]}({to_text(op[2])}*pi/180) q[{op[1]}];')
            else:
                corps.append(f'{op[0]} q[{op[1]}];')
        if porte_apres_mesure and version == 2:
            lignes.append("// Attention : des portes suivent une mesure. Une condition sur son resultat (kan mesure(...)) n'est pas exportee.")
        elif porte_apres_mesure:
            lignes.append("// Attention : des portes suivent une mesure. Si elles dépendaient de son résultat (kan mesure(...)), cette condition n'est pas exportée.")
        lignes.extend(corps)
        if not mesure_vue:
            lignes.append('measure q -> c;' if version == 2 else 'c = measure q;')
        return '\n'.join(lignes)

    # --- v11.8.1 : proba(q), la probabilité qu'un qubit vaille 1 ---
    def b_proba(args, line):
        _need(args, 1, 'proba', line)
        _quantique_requis(line)
        q = _verifie_qubit(args[0], line, 'proba()')
        p1 = sum(abs(a) ** 2 for i, a in enumerate(etat_q['amp']) if _bit(i, q) == 1)
        return round(p1, 4)

    # --- v11.5 : attends(secondes), une pause ---
    def b_attends(args, line):
        _need(args, 1, 'attends', line)
        secondes = check_number(args[0], line, 'attends()')
        if secondes < 0 or secondes > 60:
            raise LazError('attends() : entre 0 et 60 secondes, par exemple attends(1.5)', line)
        if interp is None or not interp.en_defi:
            time.sleep(secondes)
        return None

    # --- nouveautés v11.3 : VOIR l'état et RÉPÉTER l'expérience ---
    def _pourcent(p):
        v = math.floor(p * 1000 + 0.5) / 10
        return str(int(v)) if v == int(v) else str(v)

    def _barre(p):
        plein = int(math.floor(p * 10 + 0.5))
        return '█' * plein + '░' * (10 - plein)

    def b_voir(args, line):
        if len(args) > 1:
            raise LazError('voir() prend au plus 1 argument : les résultats de mesure_repetee()', line)
        if args:
            d = args[0]
            if not isinstance(d, dict) or not d:
                raise LazError('voir() attend les résultats de mesure_repetee(), par exemple voir(resultats)', line)
            total = 0
            for v in d.values():
                total += check_number(v, line, 'voir()')
            print(f'Résultats de {total} mesures :')
            for cle in sorted(d, key=to_text):
                p = d[cle] / total if total else 0
                print(f'|{to_text(cle)}⟩ {_barre(p)} {d[cle]} ({_pourcent(p)}\u00a0%)')
            return None
        _quantique_requis(line)
        n = etat_q['n']
        print(f'État quantique ({n} qubit{"s" if n > 1 else ""}) :')
        for i, a in enumerate(etat_q['amp']):
            p = abs(a) ** 2
            if p > 1e-9:
                print(f'|{format(i, "0" + str(n) + "b")}⟩ {_barre(p)} {_pourcent(p)}\u00a0%')
        return None

    def b_mesure_repetee(args, line):
        _need(args, 1, 'mesure_repetee', line)
        _quantique_requis(line)
        fois = int(check_number(args[0], line, 'mesure_repetee()'))
        if fois < 1 or fois > 100000:
            raise LazError('mesure_repetee() : entre 1 et 100000 répétitions', line)
        n = etat_q['n']
        indices, cumul, total = [], [], 0.0
        for i, a in enumerate(etat_q['amp']):
            p = abs(a) ** 2
            if p > 1e-12:
                total += p
                indices.append(i)
                cumul.append(total)
        comptes = {}
        for _ in range(fois):
            k = bisect.bisect_left(cumul, _alea() * total)
            k = min(k, len(indices) - 1)
            cle = format(indices[k], '0' + str(n) + 'b')
            comptes[cle] = comptes.get(cle, 0) + 1
        return {k: comptes[k] for k in sorted(comptes)}

    # --- nouveautés v7.0 : le MODE INTERFACE ! ---
    # titre / etiquette / bouton / champ construisent une vraie application.
    # Playground : widgets HTML au-dessus de la console.
    # Python : widgets dans la fenêtre Larkhré (tkinter).

    def _interface_requise(line):
        if interp is None:
            raise LazError("le mode interface n'existe pas en version traduite : lance directement « larkhre fichier.laz »", line)

    def _widget(cmd):
        if interp.widget_live is not None:
            interp.widget_live(cmd)
        else:
            interp.interface_cmds.append(cmd)

    def _nouvel_id(prefixe):
        interp.compteur_widget += 1
        return f"{prefixe}_{interp.compteur_widget}"

    def b_titre(args, line):
        _need(args, 1, 'titre', line)
        _interface_requise(line)
        interp.a_interface = True
        _widget({'type': 'titre', 'texte': to_text(args[0])})
        return None

    def b_etiquette(args, line):
        _interface_requise(line)
        interp.a_interface = True
        wid = _nouvel_id('etq')
        _widget({'type': 'etiquette', 'id': wid, 'texte': to_text(args[0]) if args else ''})
        return wid

    def b_bouton(args, line):
        _need(args, 2, 'bouton', line)
        _interface_requise(line)
        if not isinstance(args[1], LazFunction):
            raise LazError('bouton() attend un texte puis une fonction : bouton("OK", mon_action) — sans parenthèses après le nom de la fonction', line)
        interp.a_interface = True
        wid = _nouvel_id('btn')
        interp.actions_boutons[wid] = args[1]
        _widget({'type': 'bouton', 'id': wid, 'texte': to_text(args[0])})
        return wid

    def b_champ(args, line):
        _interface_requise(line)
        interp.a_interface = True
        wid = _nouvel_id('chp')
        _widget({'type': 'champ', 'id': wid, 'placeholder': to_text(args[0]) if args else ''})
        return wid

    def b_valeur_de(args, line):
        _need(args, 1, 'valeur_de', line)
        _interface_requise(line)
        if interp.champ_valeur_fn is not None:
            try:
                return str(interp.champ_valeur_fn(to_text(args[0])))
            except Exception:
                return ''
        return ''

    def b_change_texte(args, line):
        _need(args, 2, 'change_texte', line)
        _interface_requise(line)
        _widget({'type': 'maj', 'id': to_text(args[0]), 'texte': to_text(args[1])})
        return None

    def b_efface_interface(args, line):
        _interface_requise(line)
        interp.actions_boutons.clear()
        _widget({'type': 'efface'})
        return None

    # --- nouveautés v3.1 : le mode dessin ! ---
    # Les commandes s'accumulent, puis sauve_dessin() écrit une image SVG.

    DESSIN_COULEURS = {
        'rouge': '#f87171', 'vert': '#4ade80', 'jaune': '#facc15',
        'bleu': '#60a5fa', 'violet': '#c084fc', 'cyan': '#22d3ee',
        'blanc': '#e6edf3', 'or': '#f0b429', 'gris': '#8b949e',
        'rose': '#f9a8d4', 'noir': '#0d1117',
    }
    etat_dessin = {'toile': None}

    def _couleur_css(nom, line):
        nom = to_text(nom).lower()
        if nom.startswith('#'):
            return nom
        if nom not in DESSIN_COULEURS:
            dispo = ', '.join(sorted(DESSIN_COULEURS))
            raise LazError(f"couleur inconnue « {nom} » (disponibles : {dispo}, ou un code #rrggbb)", line)
        return DESSIN_COULEURS[nom]

    def _nombre_dessin(v, line, quoi):
        return check_number(v, line, quoi)

    def _toile_requise(line):
        if etat_dessin['toile'] is None:
            raise LazError("appelle d'abord toile(largeur, hauteur) pour créer ta zone de dessin", line)
        return etat_dessin['toile']

    def _fmt(v):
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v)

    def b_toile(args, line):
        _need(args, 2, 'toile', line)
        w = _nombre_dessin(args[0], line, 'toile()')
        h = _nombre_dessin(args[1], line, 'toile()')
        if w < 1 or h < 1 or w > 2000 or h > 2000:
            raise LazError('toile() : dimensions entre 1 et 2000', line)
        etat_dessin['toile'] = {'w': w, 'h': h, 'formes': []}
        return None

    def b_fond(args, line):
        _need(args, 1, 'fond', line)
        t = _toile_requise(line)
        t['formes'].append(('fond', _couleur_css(args[0], line)))
        return None

    def b_trace_ligne(args, line):
        _need(args, 5, 'trace_ligne', line)
        t = _toile_requise(line)
        x1, y1, x2, y2 = (_nombre_dessin(a, line, 'trace_ligne()') for a in args[:4])
        t['formes'].append(('ligne', x1, y1, x2, y2, _couleur_css(args[4], line)))
        return None

    def _rect(args, line, plein, nom):
        _need(args, 5, nom, line)
        t = _toile_requise(line)
        x, y, w, h = (_nombre_dessin(a, line, nom + '()') for a in args[:4])
        t['formes'].append(('rect', x, y, w, h, _couleur_css(args[4], line), plein))
        return None

    def b_trace_rect(args, line):
        return _rect(args, line, False, 'trace_rect')

    def b_rect_plein(args, line):
        return _rect(args, line, True, 'rect_plein')

    def _cercle(args, line, plein, nom):
        _need(args, 4, nom, line)
        t = _toile_requise(line)
        x, y, r = (_nombre_dessin(a, line, nom + '()') for a in args[:3])
        t['formes'].append(('cercle', x, y, r, _couleur_css(args[3], line), plein))
        return None

    def b_trace_cercle(args, line):
        return _cercle(args, line, False, 'trace_cercle')

    def b_cercle_plein(args, line):
        return _cercle(args, line, True, 'cercle_plein')

    def b_trace_texte(args, line):
        _need(args, 4, 'trace_texte', line)
        t = _toile_requise(line)
        x = _nombre_dessin(args[0], line, 'trace_texte()')
        y = _nombre_dessin(args[1], line, 'trace_texte()')
        t['formes'].append(('texte', x, y, to_text(args[2]), _couleur_css(args[3], line)))
        return None

    def b_sauve_dessin(args, line):
        _need(args, 1, 'sauve_dessin', line)
        t = _toile_requise(line)
        svg = svg_du_dessin(t)
        chemin = to_text(args[0])
        try:
            with open(chemin, 'w', encoding='utf-8') as f:
                f.write(svg)
        except OSError as e:
            raise LazError(f"impossible d'écrire « {chemin} » : {e}", line)
        return None

    def svg_du_dessin(t):
        W, H = _fmt(t['w']), _fmt(t['h'])
        out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>"]
        out.append(f"<rect width='{W}' height='{H}' fill='#0d1117'/>")
        for f in t['formes']:
            k = f[0]
            if k == 'fond':
                out.append(f"<rect width='{W}' height='{H}' fill='{f[1]}'/>")
            elif k == 'ligne':
                out.append(f"<line x1='{_fmt(f[1])}' y1='{_fmt(f[2])}' x2='{_fmt(f[3])}' y2='{_fmt(f[4])}' stroke='{f[5]}' stroke-width='3' stroke-linecap='round'/>")
            elif k == 'rect':
                remplir = f[5] if f[6] else 'none'
                contour = '' if f[6] else f" stroke='{f[5]}' stroke-width='3'"
                out.append(f"<rect x='{_fmt(f[1])}' y='{_fmt(f[2])}' width='{_fmt(f[3])}' height='{_fmt(f[4])}' fill='{remplir}'{contour}/>")
            elif k == 'cercle':
                remplir = f[4] if f[5] else 'none'
                contour = '' if f[5] else f" stroke='{f[4]}' stroke-width='3'"
                out.append(f"<circle cx='{_fmt(f[1])}' cy='{_fmt(f[2])}' r='{_fmt(f[3])}' fill='{remplir}'{contour}/>")
            elif k == 'texte':
                txt = f[3].replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                out.append(f"<text x='{_fmt(f[1])}' y='{_fmt(f[2])}' fill='{f[4]}' font-family='monospace' font-size='16'>{txt}</text>")
        out.append('</svg>')
        return '\n'.join(out)

    def _need(args, count, name, line):
        if len(args) < count:
            raise LazError(f"{name}() demande au moins {count} argument(s), reçu {len(args)}", line)

    builtins = {
        'vox': b_vox,        # afficher
        'demand': b_demand,  # demander une saisie au clavier
        'nombre': b_nombre,  # convertir en nombre
        'texte': b_texte,    # convertir en texte
        'taille': b_taille,  # longueur d'un texte ou d'une liste
        'ajoute': b_ajoute,  # ajouter à une liste
        'retire': b_retire,  # retirer d'une liste
        'hasard': b_hasard,  # nombre aléatoire entre a et b
        'arondi': b_arondi,  # arrondir
        'majus': b_majus,    # MAJUSCULES
        'minus': b_minus,    # minuscules
        'koupe': b_koupe,    # découper un texte en liste
        'tri': b_tri,        # trier une liste
        'tip': b_tip,        # type d'une valeur
        # --- nouveautés v2.0 ---
        'cles': b_cles,               # clés d'un dictionnaire
        'valeurs': b_valeurs,         # valeurs d'un dictionnaire
        'contient': b_contient,       # x est-il dans le texte/liste/dico ?
        'colle': b_colle,             # assembler une liste en texte
        'remplace': b_remplace,       # remplacer dans un texte
        'lis_fichier': b_lis_fichier,       # lire un fichier
        'ecris_fichier': b_ecris_fichier,   # écrire (écraser) un fichier
        'ajoute_fichier': b_ajoute_fichier, # ajouter à la fin d'un fichier
        'fichier_existe': b_fichier_existe, # le fichier existe-t-il ?
        # --- nouveautés v3.0 ---
        'vox_couleur': b_vox_couleur,       # afficher en couleur
        'stylise': b_stylise,               # colorer/styliser un morceau de texte
        'efface_ecran': b_efface_ecran,     # nettoyer l'écran
        # --- nouveautés v3.1 : le mode dessin ---
        'toile': b_toile,                   # créer la zone de dessin
        'fond': b_fond,                     # peindre le fond
        'trace_ligne': b_trace_ligne,       # ligne
        'trace_rect': b_trace_rect,         # rectangle (contour)
        'rect_plein': b_rect_plein,         # rectangle (rempli)
        'trace_cercle': b_trace_cercle,     # cercle (contour)
        'cercle_plein': b_cercle_plein,     # cercle (rempli)
        'trace_texte': b_trace_texte,       # écrire sur le dessin
        'sauve_dessin': b_sauve_dessin,     # sauvegarder en image SVG
        # --- nouveautés v4.0 ---
        'echoue': b_echoue,                 # lever sa propre erreur (avec essaie/rattrape)
        # --- nouveautés v5.0 ---
        'ralenti': b_ralenti,               # exécution au ralenti, pas à pas
        # --- nouveautés v6.0 : le mode jeu (temps réel) ---
        'chaque_image': b_chaque_image,     # la boucle de jeu (~30 images/s)
        'touche_pressee': b_touche_pressee, # cette touche est-elle enfoncée LA maintenant ?
        'arrete_jeu': b_arrete_jeu,         # terminer la boucle de jeu (ou l'appli)
        'joue_son': b_joue_son,             # jouer un petit son (piece, saut, explosion...)
        'dis': b_dis,                       # v8 : Larkhré parle à voix haute !
        'ecoute': b_ecoute,                 # v9 : Larkhré écoute ta voix (playground)
        # --- aides internes du mode Python (v11) ---
        '__plage': b_plage,                 # range() de Python (fin exclue)
        '__ent': b_ent,                     # int() de Python (troncature)
        '__abs': b_abs,                     # abs() de Python
        '__somme': b_somme,                 # v11.4 : sum() de Python
        '__min': b_min,                     # v11.4 : min() de Python
        '__max': b_max,                     # v11.4 : max() de Python
        # --- nouveautés v10.0 : le mode QUANTIQUE ---
        'qubits': b_qubits,                 # créer le registre quantique (1 à 10 qubits)
        'superpose': b_superpose,           # porte Hadamard : superposition !
        'porte_x': b_porte_x,               # porte X : l'inverseur
        'porte_z': b_porte_z,               # porte Z : le déphaseur
        'intrique': b_intrique,             # porte CNOT : l'intrication !
        'mesure': b_mesure,                 # mesurer un qubit (effondrement)
        'probabilites': b_probabilites,     # les probabilités de chaque état
        'attends': b_attends,               # v11.5 : une pause, en secondes
        'voix_disponibles': b_voix_disponibles,  # v11.6 : les voix françaises de l'appareil
        'regle_voix': b_regle_voix,         # v11.6 : choisir la voix, sa vitesse et sa hauteur
        'voir': b_voir,                     # v11.3 : dessiner l'état (ou des résultats)
        'mesure_repetee': b_mesure_repetee, # v11.3 : répéter l'expérience n fois
        'defie': b_defie,                   # v12 : attaquer une fonction pour casser ses promesses
        'graine': b_graine,                 # v11.7 : un hasard reproductible, identique sur les deux moteurs
        'exporte_qasm': b_exporte_qasm,     # v11.7 : le circuit au format OpenQASM 3
        'porte_y': b_porte_y,               # v11.8 : porte Y
        'porte_s': b_porte_s,               # v11.8 : porte S (quart de tour de phase)
        'porte_t': b_porte_t,               # v11.8 : porte T (huitième de tour de phase)
        'rotation_x': b_rotation_x,         # v11.8 : rotation autour de X, angle en degrés
        'rotation_y': b_rotation_y,         # v11.8 : rotation autour de Y, angle en degrés
        'rotation_z': b_rotation_z,         # v11.8 : rotation autour de Z, angle en degrés
        'porte_x_si': b_porte_x_si,         # v11.8 : X sur la cible si le qubit mesuré vaut 1
        'porte_z_si': b_porte_z_si,         # v11.8 : Z sur la cible si le qubit mesuré vaut 1
        'proba': b_proba,                   # v11.8.1 : probabilité qu'un qubit vaille 1
        # --- nouveautés v7.0 : le mode interface ---
        'titre': b_titre,                   # grand titre de l'application
        'etiquette': b_etiquette,           # texte affiché (renvoie son id)
        'bouton': b_bouton,                 # bouton cliquable relié à une fonction
        'champ': b_champ,                   # zone de saisie (renvoie son id)
        'valeur_de': b_valeur_de,           # lire le contenu d'un champ
        'change_texte': b_change_texte,     # modifier une étiquette / un bouton / un champ
        'efface_interface': b_efface_interface,  # tout effacer
    }
    for name, fn in builtins.items():
        env.declare(name, ('builtin', name, fn))
    if interp is not None:
        interp.etat_dessin = etat_dessin

# ============================================================
#  INTERPRÉTEUR
# ============================================================


# ============================================================
#  v11.0 : LE MODE PYTHON BIENVEILLANT
#  Un second lecteur : du vrai Python (sous-ensemble pédagogique),
#  exécuté par le runtime bienveillant de Larkhré.
#  Activé par « #langue: python » en tête de fichier.
# ============================================================

PY_MOTS = {'def', 'return', 'if', 'elif', 'else', 'while', 'for', 'in',
           'break', 'continue', 'pass', 'and', 'or', 'not',
           'True', 'False', 'None', 'try', 'except', 'as', 'import', 'from'}

PY_FONCTIONS = {'print': 'vox', 'input': 'demand', 'len': 'taille',
                'str': 'texte', 'float': 'nombre', 'int': '__ent',
                'round': 'arondi', 'sorted': 'tri', 'abs': '__abs',
                'sum': '__somme', 'min': '__min', 'max': '__max'}

PY_METHODES = {'append': ('ajoute', 1), 'pop': ('retire', None),
               'upper': ('majus', 0), 'lower': ('minus', 0),
               'split': ('koupe', None), 'replace': ('remplace', 2),
               'join': ('colle', 1)}

PY_OPS2 = ('**', '//', '==', '!=', '<=', '>=', '+=', '-=', '*=', '/=')


def py_tokenize(source):
    tokens = []
    indents = [0]
    lignes = source.split('\n')
    profondeur = 0
    for num, brute in enumerate(lignes, 1):
        # ligne vide ou commentaire seul : on ignore
        depouillee = brute.strip()
        if profondeur == 0:
            if depouillee == '' or depouillee.startswith('#'):
                continue
            # indentation
            larg = 0
            for c in brute:
                if c == ' ':
                    larg += 1
                elif c == '\t':
                    larg += 4
                else:
                    break
            if larg > indents[-1]:
                indents.append(larg)
                tokens.append(('INDENT', None, num))
            while larg < indents[-1]:
                indents.pop()
                tokens.append(('DEDENT', None, num))
            if larg != indents[-1]:
                raise LazError("indentation incohérente : aligne cette ligne avec le bloc auquel elle appartient", num)
        i = 0
        n = len(brute)
        while i < n:
            c = brute[i]
            if c in ' \t':
                i += 1
                continue
            if c == '#':
                break
            # f-string ou string
            est_f = False
            if c in 'fF' and i + 1 < n and brute[i + 1] in '"\'':
                est_f = True
                i += 1
                c = brute[i]
            if c in '"\'':
                quote = c
                i += 1
                buf = ''
                ferme = False
                while i < n:
                    ch = brute[i]
                    if ch == '\\' and i + 1 < n:
                        nxt = brute[i + 1]
                        esc = {'n': '\n', 't': '\t', '"': '"', "'": "'", '\\': '\\'}
                        buf += esc.get(nxt, nxt)
                        i += 2
                        continue
                    if ch == quote:
                        ferme = True
                        i += 1
                        break
                    buf += ch
                    i += 1
                if not ferme:
                    raise LazError(f"chaîne de caractères non fermée (il manque un {quote} )", num)
                if not est_f:
                    buf = buf.replace('{', '{{').replace('}', '}}')
                tokens.append(('STRING', buf, num))
                continue
            if c.isdigit() or (c == '.' and i + 1 < n and brute[i + 1].isdigit()):
                debut = i
                while i < n and (brute[i].isdigit() or brute[i] == '.'):
                    i += 1
                tokens.append(('NUMBER', float(brute[debut:i]), num))
                continue
            if c.isalpha() or c == '_':
                debut = i
                while i < n and (brute[i].isalnum() or brute[i] == '_'):
                    i += 1
                mot = brute[debut:i]
                if mot in PY_MOTS:
                    tokens.append(('KW', mot, num))
                else:
                    tokens.append(('IDENT', mot, num))
                continue
            deux = brute[i:i + 2]
            if deux in PY_OPS2:
                tokens.append(('OP', deux, num))
                i += 2
                continue
            if c in '+-*/%=<>()[]{},:.':
                if c in '([{':
                    profondeur += 1
                elif c in ')]}':
                    profondeur = max(0, profondeur - 1)
                tokens.append(('OP', c, num))
                i += 1
                continue
            if c == ';':
                raise LazError("pas de point-virgule en Python — une instruction par ligne", num)
            raise LazError(f"caractère inconnu : '{c}'", num)
        if profondeur == 0 and tokens and tokens[-1][0] not in ('NEWLINE', 'INDENT', 'DEDENT'):
            tokens.append(('NEWLINE', None, num))
    while len(indents) > 1:
        indents.pop()
        tokens.append(('DEDENT', None, len(lignes)))
    tokens.append(('EOF', None, len(lignes)))
    return tokens


class PyParser:
    """Analyse un sous-ensemble pédagogique de Python et produit
    l'AST Larkhré — mêmes nœuds, même runtime bienveillant."""

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.scopes = [set()]

    def peek(self):
        return self.tokens[self.pos]

    def next(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def check(self, t, v=None):
        tok = self.peek()
        if tok[0] != t:
            return False
        if v is not None and tok[1] != v:
            return False
        return True

    def accept(self, t, v=None):
        if self.check(t, v):
            return self.next()
        return None

    def expect(self, t, v=None, quoi=None):
        tok = self.peek()
        if not self.check(t, v):
            attendu = quoi or v or t
            trouve = tok[1] if tok[1] is not None else {'NEWLINE': 'une fin de ligne', 'EOF': 'la fin du fichier', 'INDENT': 'une indentation', 'DEDENT': 'une fin de bloc'}.get(tok[0], tok[0])
            raise LazError(f"j'attendais « {attendu} » mais j'ai trouvé « {trouve} »", tok[2])
        return self.next()

    def saute_lignes(self):
        while self.check('NEWLINE'):
            self.next()

    def parse_program(self):
        stmts = []
        self.saute_lignes()
        while not self.check('EOF'):
            stmts.append(self.parse_statement())
            self.saute_lignes()
        return ('block', stmts)

    def parse_bloc(self, line):
        self.expect('OP', ':', "les deux-points ':' à la fin de la ligne")
        self.expect('NEWLINE', quoi='un passage à la ligne après les deux-points')
        self.saute_lignes()
        if not self.check('INDENT'):
            raise LazError("le bloc doit être indenté (décalé vers la droite, par exemple de 4 espaces)", self.peek()[2])
        self.next()
        stmts = []
        self.saute_lignes()
        while not self.check('DEDENT') and not self.check('EOF'):
            stmts.append(self.parse_statement())
            self.saute_lignes()
        self.accept('DEDENT')
        return ('block', stmts)

    def declare_ou_assigne(self, nom):
        if nom in self.scopes[-1]:
            return 'assign'
        self.scopes[-1].add(nom)
        return 'declare'

    def parse_statement(self):
        tok = self.peek()
        line = tok[2]
        if tok[0] == 'INDENT':
            raise LazError("cette ligne commence par des espaces en trop. En Python, on ne décale une ligne que dans un bloc (après def, if, for, while…) : efface les espaces au début de la ligne", line)

        if self.accept('KW', 'def'):
            nom = self.expect('IDENT', quoi='un nom de fonction')[1]
            self.expect('OP', '(', '(')
            params = []
            if not self.check('OP', ')'):
                params.append(self.expect('IDENT', quoi='un nom de paramètre')[1])
                while self.accept('OP', ','):
                    params.append(self.expect('IDENT', quoi='un nom de paramètre')[1])
            self.expect('OP', ')', ')')
            self.scopes[-1].add(nom)
            self.scopes.append(set(params))
            corps = self.parse_bloc(line)
            self.scopes.pop()
            return ('fonk', nom, params, corps, line)

        if self.accept('KW', 'if'):
            return self.parse_if(line)

        if self.accept('KW', 'while'):
            cond = self.parse_expression()
            corps = self.parse_bloc(line)
            return ('tanke', cond, corps, line)

        if self.accept('KW', 'for'):
            var = self.expect('IDENT', quoi='un nom de variable')[1]
            if self.check('OP', ','):
                raise LazError("une boucle for avec plusieurs variables (for i, n in ...) n'est pas encore prise en charge : utilise une seule variable, par exemple for n in liste", line)
            self.expect('KW', 'in', 'in')
            iterable = self.parse_expression()
            self.scopes[-1].add(var)
            corps = self.parse_bloc(line)
            return ('pou', var, iterable, corps, line)

        if self.accept('KW', 'return'):
            if self.check('NEWLINE'):
                return ('rend', None, line)
            return ('rend', self.parse_expression(), line)

        if self.accept('KW', 'break'):
            return ('kase', line)
        if self.accept('KW', 'continue'):
            return ('swiv', line)
        if self.accept('KW', 'pass'):
            return ('expr', ('walu',), line)

        if self.accept('KW', 'try'):
            corps = self.parse_bloc(line)
            self.saute_lignes()
            self.expect('KW', 'except', "except (après un try, il faut un except)")
            nom_erreur = 'erreur'
            if self.check('IDENT'):
                self.next()
                if self.accept('KW', 'as'):
                    nom_erreur = self.expect('IDENT', quoi="un nom pour l'erreur")[1]
            self.scopes[-1].add(nom_erreur)
            gestion = self.parse_bloc(line)
            return ('essaie', corps, nom_erreur, gestion, line)

        if self.accept('KW', 'import'):
            module = self.expect('IDENT', quoi='un nom de module')[1]
            if module not in ('random', 'math'):
                raise LazError(f"le module « {module} » n'est pas disponible dans le mode Python pédagogique (disponibles : random, math)", line)
            return ('expr', ('walu',), line)

        if self.accept('KW', 'from'):
            raise LazError("« from ... import ... » n'est pas disponible — utilise « import random » et random.randint(...)", line)

        # affectation ou expression
        expr = self.parse_expression()
        optok = self.peek()
        if optok[0] == 'OP' and optok[1] in ('=', '+=', '-=', '*=', '/='):
            self.next()
            valeur = self.parse_expression()
            if optok[1] != '=':
                valeur = ('binop', optok[1][0], expr, valeur, line)
            if expr[0] == 'var':
                genre = self.declare_ou_assigne(expr[1])
                return (genre, expr[1], valeur, line)
            if expr[0] == 'index':
                return ('assign_index', expr[1], expr[2], valeur, line)
            raise LazError("on ne peut affecter qu'une variable ou une case de liste/dictionnaire", line)
        return ('expr', expr, line)

    def parse_if(self, line):
        cond = self.parse_expression()
        corps = self.parse_bloc(line)
        sinon = None
        pos_sauv = self.pos
        self.saute_lignes()
        if self.accept('KW', 'elif'):
            l2 = self.tokens[self.pos - 1][2]
            sinon = ('block', [self.parse_if(l2)])
        elif self.accept('KW', 'else'):
            l2 = self.tokens[self.pos - 1][2]
            sinon = self.parse_bloc(l2)
        else:
            self.pos = pos_sauv
        return ('kan', cond, corps, sinon, line)

    # ---------- expressions ----------

    def parse_expression(self):
        return self.parse_or()

    def parse_or(self):
        gauche = self.parse_and()
        while self.check('KW', 'or'):
            line = self.next()[2]
            gauche = ('or', gauche, self.parse_and(), line)
        return gauche

    def parse_and(self):
        gauche = self.parse_not()
        while self.check('KW', 'and'):
            line = self.next()[2]
            gauche = ('and', gauche, self.parse_not(), line)
        return gauche

    def parse_not(self):
        if self.check('KW', 'not'):
            line = self.next()[2]
            return ('not', self.parse_not(), line)
        return self.parse_comparaison()

    def parse_comparaison(self):
        gauche = self.parse_addition()
        while self.peek()[0] == 'OP' and self.peek()[1] in ('==', '!=', '<', '>', '<=', '>='):
            op = self.next()
            gauche = ('cmp', op[1], gauche, self.parse_addition(), op[2])
        return gauche

    def parse_addition(self):
        gauche = self.parse_multiplication()
        while self.peek()[0] == 'OP' and self.peek()[1] in ('+', '-'):
            op = self.next()
            gauche = ('binop', op[1], gauche, self.parse_multiplication(), op[2])
        return gauche

    def parse_multiplication(self):
        gauche = self.parse_unaire()
        while self.peek()[0] == 'OP' and self.peek()[1] in ('*', '/', '//', '%'):
            op = self.next()
            gauche = ('binop', op[1], gauche, self.parse_unaire(), op[2])
        return gauche

    def parse_unaire(self):
        if self.check('OP', '-'):
            line = self.next()[2]
            return ('neg', self.parse_unaire(), line)
        return self.parse_puissance()

    def parse_puissance(self):
        base = self.parse_postfixe()
        if self.check('OP', '**'):
            line = self.next()[2]
            return ('binop', '**', base, self.parse_unaire(), line)
        return base

    def parse_postfixe(self):
        expr = self.parse_primaire()
        while True:
            tok = self.peek()
            if self.accept('OP', '('):
                args = []
                if not self.check('OP', ')'):
                    args.append(self.parse_expression())
                    while self.accept('OP', ','):
                        args.append(self.parse_expression())
                self.expect('OP', ')', ')')
                expr = self.traduit_appel(expr, args, tok[2])
                continue
            if self.accept('OP', '['):
                index = self.parse_expression()
                self.expect('OP', ']', ']')
                expr = ('index', expr, index, tok[2])
                continue
            if self.accept('OP', '.'):
                nom = self.expect('IDENT', quoi='un nom de méthode')[1]
                expr = ('pymeth', expr, nom, tok[2])
                continue
            break
        if expr[0] == 'pymeth':
            raise LazError(f"la méthode .{expr[2]} doit être appelée avec des parenthèses", expr[3])
        return expr

    def traduit_appel(self, callee, args, line):
        if callee[0] == 'pymeth':
            _, objet, nom, l2 = callee
            if objet[0] == 'var' and objet[1] == 'random':
                if nom == 'randint':
                    return ('call', ('var', 'hasard', l2), args, line)
                raise LazError(f"random.{nom} n'est pas disponible (disponible : random.randint(a, b))", line)
            if objet[0] == 'var' and objet[1] == 'math':
                if nom == 'sqrt':
                    return ('binop', '**', args[0], ('num', 0.5), line)
                raise LazError(f"math.{nom} n'est pas disponible (disponible : math.sqrt(x))", line)
            if nom in PY_METHODES:
                cible, nb = PY_METHODES[nom]
                if nom == 'join':
                    return ('call', ('var', 'colle', l2), [args[0], objet], line)
                if nom == 'pop':
                    idx = args[0] if args else ('num', -1.0)
                    return ('call', ('var', 'retire', l2), [objet, idx], line)
                if nom == 'split':
                    sep = args[0] if args else ('str', ' ')
                    return ('call', ('var', 'koupe', l2), [objet, sep], line)
                return ('call', ('var', cible, l2), [objet] + args, line)
            dispo = ', '.join(sorted(PY_METHODES))
            raise LazError(f"la méthode .{nom} n'est pas disponible dans le mode Python pédagogique (disponibles : {dispo})", line)
        if callee[0] == 'var':
            nom = callee[1]
            if nom == 'range':
                return ('call', ('var', '__plage', callee[2]), args, line)
            if nom in PY_FONCTIONS:
                return ('call', ('var', PY_FONCTIONS[nom], callee[2]), args, line)
        return ('call', callee, args, line)

    def parse_primaire(self):
        tok = self.peek()
        line = tok[2]
        if tok[0] == 'NUMBER':
            self.next()
            v = tok[1]
            return ('num', int(v) if v.is_integer() else v)
        if tok[0] == 'STRING':
            self.next()
            return ('str', tok[1])
        if self.accept('KW', 'True'):
            return ('bool', True)
        if self.accept('KW', 'False'):
            return ('bool', False)
        if self.accept('KW', 'None'):
            return ('walu',)
        if tok[0] == 'IDENT':
            self.next()
            return ('var', tok[1], line)
        if self.accept('OP', '('):
            e = self.parse_expression()
            self.expect('OP', ')', ')')
            return e
        if self.accept('OP', '['):
            items = []
            if not self.check('OP', ']'):
                premier = self.parse_expression()
                if self.accept('KW', 'for'):
                    # v11.4 : liste en compréhension [expression for nom in liste if condition]
                    tok = self.next()
                    if tok[0] != 'IDENT' or self.check('OP', ','):
                        raise LazError("dans une liste en compréhension, écris : [expression for nom in liste] (une seule variable après for)", tok[2])
                    self.expect('KW', 'in', 'in')
                    source = self.parse_expression()
                    condition = self.parse_expression() if self.accept('KW', 'if') else None
                    self.expect('OP', ']', ']')
                    return ('listcomp', premier, tok[1], source, condition, line)
                items.append(premier)
                while self.accept('OP', ','):
                    if self.check('OP', ']'):
                        break
                    items.append(self.parse_expression())
            self.expect('OP', ']', ']')
            return ('list', items, line)
        if self.accept('OP', '{'):
            paires = []
            if not self.check('OP', '}'):
                k = self.parse_expression()
                self.expect('OP', ':', ':')
                paires.append((k, self.parse_expression()))
                while self.accept('OP', ','):
                    if self.check('OP', '}'):
                        break
                    k = self.parse_expression()
                    self.expect('OP', ':', ':')
                    paires.append((k, self.parse_expression()))
            self.expect('OP', '}', '}')
            return ('dict', paires, line)
        trouve = tok[1] if tok[1] is not None else {'NEWLINE': 'une fin de ligne', 'EOF': 'la fin du fichier', 'DEDENT': 'une fin de bloc'}.get(tok[0], tok[0])
        raise LazError(f"expression attendue, mais j'ai trouvé « {trouve} »", line)


PY_MODE_RE = re.compile(r'#\s*langue\s*:\s*python', re.IGNORECASE)
MODE_PYTHON = {'actif': False}


def est_mode_python(source):
    return any(PY_MODE_RE.search(l) for l in source.split('\n')[:3])


def parse_python(source):
    return PyParser(py_tokenize(source)).parse_program()


class Interpreter:
    def __init__(self):
        self.globals = Env()
        self.imported = set()
        self.base_dir = '.'
        self.memoire = {}          # v5 : valeurs des variables « garde »
        self.garde_noms = set()
        self.memoire_chemin = None
        self.vitesse = 0           # v5 : ralenti() en secondes par instruction
        self.histoire = []         # v5 : le film des dernières affectations
        self.frame_fn = None       # v6 : la fonction appelée à chaque image du jeu
        self.en_defi = False       # v12 : defie() est en train d'attaquer une fonction
        self.promesses_vues = 0    # v12 : combien de promesses ont été vérifiées
        self.pas = 0               # compteur d'instructions (arrêt des boucles infinies, comme le playground)
        self.jeu_fini = False      # v6 : arrete_jeu() a été appelé
        self.jeu_touches = None    # v6 : touches enfoncées (rempli par la fenêtre de jeu)
        self.jeu_son = None        # v6 : rempli par la fenêtre de jeu
        self.a_interface = False   # v7 : des widgets ont été créés
        self.interface_cmds = []   # v7 : widgets créés avant l'ouverture de la fenêtre
        self.actions_boutons = {}  # v7 : id de bouton -> fonction Larkhré
        self.compteur_widget = 0   # v7 : générateur d'identifiants
        self.widget_live = None    # v7 : rempli par la fenêtre (création/màj en direct)
        self.champ_valeur_fn = None  # v7 : rempli par la fenêtre (lecture des champs)
        make_builtins(self.globals, self)

    def note_histoire(self, line, name, value):
        self.histoire.append((line, name, f'"{value}"' if isinstance(value, str) else to_text(value)))
        if len(self.histoire) > 6:
            self.histoire.pop(0)

    def charge_memoire(self):
        if self.memoire_chemin and os.path.exists(self.memoire_chemin):
            try:
                with open(self.memoire_chemin, 'r', encoding='utf-8') as f:
                    self.memoire = json.load(f)
            except Exception:
                self.memoire = {}

    def sauve_memoire(self):
        if not self.memoire_chemin or not self.garde_noms:
            return
        data = {}
        for n in self.garde_noms:
            if n in self.globals.vars:
                v = self.globals.vars[n]
                try:
                    json.dumps(v)
                    data[n] = v
                except (TypeError, ValueError):
                    pass
        try:
            with open(self.memoire_chemin, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False)
        except OSError:
            pass

    def run(self, source):
        # v11 : le mode PYTHON BIENVEILLANT
        if est_mode_python(source):
            MODE_PYTHON['actif'] = True
            ast = parse_python(source)
            return self.exec_block(ast, self.globals)
        MODE_PYTHON['actif'] = False
        _, langue_map = detecte_langue(source)
        tokens = tokenize(source, langue_map)
        ast = Parser(tokens).parse_program()
        return self.exec_block(ast, self.globals)

    def exec_block(self, block, env):
        result = None
        for stmt in block[1]:
            result = self.exec_stmt(stmt, env)
        return result

    def exec_stmt(self, stmt, env):
        kind = stmt[0]
        self.pas += 1
        if self.pas > MAX_PAS:
            ligne = stmt[-1] if isinstance(stmt[-1], int) else None
            raise LazError('programme trop long — boucle infinie ?', ligne)
        if self.vitesse > 0:
            time.sleep(self.vitesse)

        if kind == 'declare':
            _, name, value_node, line = stmt
            value = self.eval(value_node, env)
            env.declare(name, value)
            self.note_histoire(line, name, value)
            return None

        if kind == 'garde':
            _, name, value_node, line = stmt
            self.garde_noms.add(name)
            if name in self.memoire:
                value = self.memoire[name]
            else:
                value = self.eval(value_node, env)
            env.declare(name, value)
            self.note_histoire(line, name, value)
            return None

        if kind == 'promet':
            _, cond, texte, noms, explication, line = stmt
            self.promesses_vues += 1
            if is_truthy(self.eval(cond, env)):
                return None
            paires, appel = [], None
            for nom in noms:
                racine, *suite = nom.split('.')
                e = env
                while e is not None and racine not in e.vars:
                    e = e.parent
                if e is None:
                    continue
                valeur = e.vars[racine]
                for champ in suite:
                    valeur = valeur.fields.get(champ, env) if isinstance(valeur, LazInstance) else env
                if valeur is not env:   # env sert de marque « introuvable »
                    paires.append((nom, valeur))
            e = env
            while e is not None and appel is None:
                appel, e = getattr(e, 'appel', None), e.parent
            raison = self.eval(explication, env) if explication is not None else None
            raise LazError(message_promesse(texte, paires, raison, appel), line)

        if kind == 'assign':
            _, name, value_node, line = stmt
            value = self.eval(value_node, env)
            env.assign(name, value, line)
            self.note_histoire(line, name, value)
            return None

        if kind == 'assign_index':
            _, target_node, index_node, value_node, line = stmt
            target = self.eval(target_node, env)
            index = self.eval(index_node, env)
            value = self.eval(value_node, env)
            if isinstance(target, dict):
                if isinstance(index, bool) or not isinstance(index, (str, int, float)):
                    raise LazError("les clés d'un dictionnaire doivent être des textes ou des nombres", line)
                target[index] = value
                return None
            if not isinstance(target, list):
                raise LazError("on ne peut modifier par position que les listes et les dictionnaires", line)
            idx = int(check_number(index, line, "l'indexation"))
            if idx < -len(target) or idx >= len(target):
                raise LazError(f"position {idx} hors de la liste (taille {len(target)})", line)
            target[idx] = value
            return None

        if kind == 'assign_attr':
            _, obj_node, name, value_node, line = stmt
            obj = self.eval(obj_node, env)
            if not isinstance(obj, LazInstance):
                raise LazError("on ne peut modifier une propriété (avec le point .) que sur un objet de klas", line)
            obj.fields[name] = self.eval(value_node, env)
            return None

        if kind == 'klas':
            _, name, parent_name, methods, line = stmt
            parent = None
            if parent_name:
                parent = env.get(parent_name, line)
                if not isinstance(parent, LazClass):
                    raise LazError(f"« {parent_name} » n'est pas une klas, impossible d'en hériter", line)
            mdict = {}
            for (mname, params, body, mline) in methods:
                mdict[mname] = LazFunction(mname, params, body, env)
            env.declare(name, LazClass(name, mdict, parent))
            return None

        if kind == 'essaie':
            _, body, errname, handler, line = stmt
            try:
                self.exec_block(body, env)
            except LazError as e:
                env.declare(errname, e.message)
                self.exec_block(handler, env)
            return None

        if kind == 'importe':
            _, path, line = stmt
            full = path if os.path.isabs(path) else os.path.join(self.base_dir, path)
            full = os.path.abspath(full)
            if full in self.imported:
                return None
            self.imported.add(full)
            try:
                with open(full, 'r', encoding='utf-8') as f:
                    src = f.read()
            except FileNotFoundError:
                raise LazError(f"importe : fichier introuvable : {path}", line)
            _, lmap = detecte_langue(src)
            tokens = tokenize(src, lmap)
            ast = Parser(tokens).parse_program()
            self.exec_block(ast, self.globals)
            return None

        if kind == 'fonk':
            _, name, params, body, line = stmt
            env.declare(name, LazFunction(name, params, body, env))
            return None

        if kind == 'kan':
            _, cond, body, else_branch, line = stmt
            if is_truthy(self.eval(cond, env)):
                self.exec_block(body, env)
            elif else_branch is not None:
                self.exec_block(else_branch, env)
            return None

        if kind == 'tanke':
            _, cond, body, line = stmt
            while is_truthy(self.eval(cond, env)):
                try:
                    self.exec_block(body, env)
                except BreakEx:
                    break
                except ContinueEx:
                    continue
            return None

        if kind == 'pou':
            _, var, iterable_node, body, line = stmt
            iterable = self.eval(iterable_node, env)
            if isinstance(iterable, str):
                iterable = list(iterable)
            if isinstance(iterable, dict):
                iterable = list(iterable.keys())
            if not isinstance(iterable, list):
                raise LazError("« pou ... dan ... » demande une liste, un intervalle (1..10), un texte ou un dictionnaire", line)
            env.declare(var, None)
            for item in iterable:
                env.vars[var] = item
                try:
                    self.exec_block(body, env)
                except BreakEx:
                    break
                except ContinueEx:
                    continue
            return None

        if kind == 'rend':
            _, value_node, line = stmt
            value = self.eval(value_node, env) if value_node is not None else None
            raise ReturnEx(value)

        if kind == 'kase':
            raise BreakEx()

        if kind == 'swiv':
            raise ContinueEx()

        if kind == 'expr':
            return self.eval(stmt[1], env)

        raise LazError(f"instruction inconnue : {kind}")

    # ---------- évaluation des expressions ----------

    def eval(self, node, env):
        kind = node[0]

        if kind == 'num':
            return node[1]
        if kind == 'str':
            return interpolate(node[1], env)
        if kind == 'bool':
            return node[1]
        if kind == 'walu':
            return None
        if kind == 'var':
            return env.get(node[1], node[2])
        if kind == 'listcomp':   # v11.4 : [expression for nom in liste if condition]
            _, element, var, source_node, condition, line = node
            iterable = self.eval(source_node, env)
            if isinstance(iterable, str):
                iterable = list(iterable)
            if isinstance(iterable, dict):
                iterable = list(iterable.keys())
            if not isinstance(iterable, list):
                raise LazError("une liste en compréhension parcourt une liste, un texte, un range() ou un dictionnaire", line)
            local = Env(env)
            local.declare(var, None)
            resultat = []
            for item in iterable:
                local.vars[var] = item
                if condition is not None and not is_truthy(self.eval(condition, local)):
                    continue
                resultat.append(self.eval(element, local))
            return resultat
        if kind == 'list':
            return [self.eval(item, env) for item in node[1]]
        if kind == 'dict':
            _, pairs, line = node
            d = {}
            for (knode, vnode) in pairs:
                k = self.eval(knode, env)
                if isinstance(k, bool) or not isinstance(k, (str, int, float)):
                    raise LazError("les clés d'un dictionnaire doivent être des textes ou des nombres", line)
                d[k] = self.eval(vnode, env)
            return d
        if kind == 'attr':
            _, obj_node, name, line = node
            obj = self.eval(obj_node, env)
            if isinstance(obj, LazInstance):
                if name in obj.fields:
                    return obj.fields[name]
                m = obj.klass.find_method(name)
                if m is not None:
                    return BoundMethod(m, obj)
                raise LazError(f"« {name} » n'existe pas dans cet objet de klas {obj.klass.name}", line)
            raise LazError(f"le point (.{name}) s'utilise sur un objet créé avec une klas", line)

        if kind == 'range':
            _, start_node, end_node, line = node
            start = int(check_number(self.eval(start_node, env), line, "l'intervalle .."))
            end = int(check_number(self.eval(end_node, env), line, "l'intervalle .."))
            step = 1 if end >= start else -1
            return list(range(start, end + step, step))

        if kind == 'or':
            left = self.eval(node[1], env)
            if is_truthy(left):
                return left
            return self.eval(node[2], env)

        if kind == 'and':
            left = self.eval(node[1], env)
            if not is_truthy(left):
                return left
            return self.eval(node[2], env)

        if kind == 'not':
            return not is_truthy(self.eval(node[1], env))

        if kind == 'neg':
            _, operand, line = node
            return -check_number(self.eval(operand, env), line, 'le signe -')

        if kind == 'cmp':
            _, op, left_node, right_node, line = node
            left = self.eval(left_node, env)
            right = self.eval(right_node, env)
            if op == '==':
                return left == right
            if op == '!=':
                return left != right
            # comparaisons d'ordre : nombres entre eux, textes entre eux
            if isinstance(left, str) and isinstance(right, str):
                pass
            else:
                check_number(left, line, f"la comparaison {op}")
                check_number(right, line, f"la comparaison {op}")
            if op == '<':  return left < right
            if op == '>':  return left > right
            if op == '<=': return left <= right
            if op == '>=': return left >= right

        if kind == 'binop':
            _, op, left_node, right_node, line = node
            left = self.eval(left_node, env)
            right = self.eval(right_node, env)

            if op == '+':
                if isinstance(left, str) or isinstance(right, str):
                    return to_text(left) + to_text(right)
                if isinstance(left, list) and isinstance(right, list):
                    return left + right
                check_number(left, line, "l'addition +")
                check_number(right, line, "l'addition +")
                return left + right

            check_number(left, line, f"l'opération {op}")
            check_number(right, line, f"l'opération {op}")
            if op == '-':
                return left - right
            if op == '*':
                return left * right
            if op == '/':
                if right == 0:
                    raise LazError("division par zéro impossible", line)
                result = left / right
                return int(result) if isinstance(result, float) and result.is_integer() else result
            if op == '%':
                if right == 0:
                    raise LazError("modulo par zéro impossible", line)
                return left % right
            if op == '//':
                if right == 0:
                    raise LazError("division par zéro impossible", line)
                return int(left // right)
            if op == '**':
                return left ** right

        if kind == 'index':
            _, target_node, index_node, line = node
            target = self.eval(target_node, env)
            index = self.eval(index_node, env)
            if isinstance(target, dict):
                if isinstance(index, bool) or not isinstance(index, (str, int, float)):
                    raise LazError("les clés d'un dictionnaire doivent être des textes ou des nombres", line)
                if index not in target:
                    raise LazError(f"la clé « {to_text(index)} » n'existe pas dans le dictionnaire", line)
                return target[index]
            if not isinstance(target, (list, str)):
                raise LazError("on ne peut indexer que les listes, les textes et les dictionnaires", line)
            idx = int(check_number(index, line, "l'indexation"))
            if idx < -len(target) or idx >= len(target):
                raise LazError(f"position {idx} hors limites (taille {len(target)})", line)
            return target[idx]

        if kind == 'call':
            _, callee_node, arg_nodes, line = node
            callee = self.eval(callee_node, env)
            args = [self.eval(a, env) for a in arg_nodes]

            if isinstance(callee, tuple) and callee[0] == 'builtin':
                return callee[2](args, line)

            if isinstance(callee, LazFunction):
                if len(args) != len(callee.params):
                    raise LazError(
                        f"la fonction « {callee.name} » attend {len(callee.params)} argument(s), reçu {len(args)}",
                        line)
                return self.call_function(callee, args)

            if isinstance(callee, BoundMethod):
                fn = callee.fn
                expected = len(fn.params) - 1
                if len(args) != expected:
                    raise LazError(
                        f"la fonction « {fn.name} » attend {expected} argument(s), reçu {len(args)}", line)
                return self.call_function(fn, [callee.instance] + args)

            if isinstance(callee, LazClass):
                inst = LazInstance(callee)
                init = callee.find_method('init')
                if init is not None:
                    expected = len(init.params) - 1
                    if len(args) != expected:
                        raise LazError(
                            f"la klas « {callee.name} » attend {expected} argument(s) pour init, reçu {len(args)}", line)
                    self.call_function(init, [inst] + args)
                elif args:
                    raise LazError(
                        f"la klas « {callee.name} » n'a pas de fonction init : on l'appelle sans argument", line)
                return inst

            raise LazError(f"« {to_text(callee)} » n'est pas une fonction", line)

        raise LazError(f"expression inconnue : {kind}")

    def call_function(self, fn, args):
        call_env = Env(parent=fn.env)
        for param, arg in zip(fn.params, args):
            call_env.declare(param, arg)
        # pour qu'une promesse non tenue dise avec quelles valeurs la fonction a été appelée
        call_env.appel = (fn.name, args[1:] if fn.params[:1] == ['moi'] else args)
        try:
            self.exec_block(fn.body, call_env)
        except ReturnEx as ret:
            return ret.value
        return None

# ============================================================
#  RUNTIME POUR LES PROGRAMMES TRADUITS (v4.0)
# ============================================================

def runtime():
    """Retourne les fonctions intégrées de Larkhré, utilisables par
    les fichiers Python générés par « larkhre --traduire »."""
    env = Env()
    make_builtins(env)
    return {k: v[2] for k, v in env.vars.items()}

BUILTIN_NAMES = frozenset(runtime().keys())

# ============================================================
#  TRADUCTEUR Larkhré -> PYTHON (v4.0)
# ============================================================

PRELUDE_PY = '''# Fichier généré par Larkhré v4.0 (larkhre --traduire)
# Modifie plutôt le fichier .laz d'origine, puis re-traduis.
import sys as _sys, os as _os
try:
    _sys.stdout.reconfigure(encoding='utf-8')
    _sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass
if _sys.platform == 'win32':
    _os.system('')
from larkhre import to_text as _s, is_truthy as _t, LazError, runtime as _runtime, message_promesse as _promesse
import json as _json
_b = _runtime()

def _valeurs(paires):
    trouvees = []
    for nom, lire in paires:
        try:
            trouvees.append((nom, lire()))
        except (NameError, AttributeError):
            pass
    return trouvees

def _mem_charge(fich):
    try:
        with open(fich + '.memoire', 'r', encoding='utf-8') as f:
            return _json.load(f)
    except Exception:
        return {}

def _mem_sauve(fich, data):
    try:
        ok = {}
        for k, v in data.items():
            try:
                _json.dumps(v)
                ok[k] = v
            except Exception:
                pass
        with open(fich + '.memoire', 'w', encoding='utf-8') as f:
            _json.dump(ok, f, ensure_ascii=False)
    except Exception:
        pass

def _add(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return _s(a) + _s(b)
    return a + b

def _div(a, b):
    if b == 0:
        raise LazError('division par zéro impossible')
    r = a / b
    return int(r) if isinstance(r, float) and r.is_integer() else r

def _mod(a, b):
    if b == 0:
        raise LazError('modulo par zéro impossible')
    return a % b

def _rng(a, b):
    a, b = int(a), int(b)
    pas = 1 if b >= a else -1
    return list(range(a, b + pas, pas))

def _iter(x):
    if isinstance(x, str):
        return list(x)
    if isinstance(x, dict):
        return list(x.keys())
    return x

def _ch(brut, v, *noms):
    # v11.2 : {moi.nom} dans un texte ; si le champ n'existe pas, le texte reste tel quel
    for n in noms:
        champs = getattr(v, '__dict__', None)
        if not isinstance(champs, dict) or n not in champs:
            return brut
        v = champs[n]
    return _s(v)

def _idx(t, i):
    if isinstance(t, dict):
        if i not in t:
            raise LazError("la clé « " + _s(i) + " » n'existe pas dans le dictionnaire")
        return t[i]
    i = int(i)
    if i < -len(t) or i >= len(t):
        raise LazError('position ' + _s(i) + ' hors limites (taille ' + _s(len(t)) + ')')
    return t[i]

def _setidx(t, i, v):
    if isinstance(t, dict):
        t[i] = v
    else:
        t[int(i)] = v

'''

RESERVES_TRAD = frozenset(['_s', '_t', '_b', '_add', '_div', '_mod', '_rng',
                           '_iter', '_idx', '_setidx', 'LazError'])

class Traducteur:
    def __init__(self, base_dir='.'):
        self.lines = []
        self.indent = 0
        self.declared = set()
        self.module_names = set()
        self.base_dir = base_dir
        self.imported = set()
        self.garde_noms = set()

    # ---------- utilitaires ----------

    def em(self, text=''):
        self.lines.append('    ' * self.indent + text if text else '')

    def nom(self, name):
        if _pykeyword.iskeyword(name) or name in RESERVES_TRAD:
            return name + '_laz'
        return name

    def collecte(self, stmts):
        """Repère tous les noms définis par le programme (variables, fonctions...)."""
        for s in stmts:
            k = s[0]
            if k == 'garde':
                self.declared.add(s[1])
                self.garde_noms.add(s[1])
            if k == 'declare':
                self.declared.add(s[1])
            elif k == 'assign':
                self.declared.add(s[1])
            elif k == 'fonk':
                self.declared.add(s[1])
                self.declared.update(s[2])
                self.collecte(s[3][1])
            elif k == 'klas':
                self.declared.add(s[1])
                for (mn, params, body, ml) in s[3]:
                    self.declared.update(params)
                    self.collecte(body[1])
            elif k == 'pou':
                self.declared.add(s[1])
                self.collecte(s[3][1])
            elif k == 'tanke':
                self.collecte(s[2][1])
            elif k == 'kan':
                self.collecte(s[2][1])
                if s[3]:
                    self.collecte(s[3][1])
            elif k == 'essaie':
                self.declared.add(s[2])
                self.collecte(s[1][1])
                self.collecte(s[3][1])

    def assignations(self, stmts, trouves):
        """Noms assignés (sans laz) dans un corps de fonction, hors fonctions imbriquées."""
        for s in stmts:
            k = s[0]
            if k == 'assign':
                trouves.add(s[1])
            elif k in ('kan',):
                self.assignations(s[2][1], trouves)
                if s[3]:
                    self.assignations(s[3][1], trouves)
            elif k == 'tanke':
                self.assignations(s[2][1], trouves)
            elif k == 'pou':
                self.assignations(s[3][1], trouves)
            elif k == 'essaie':
                self.assignations(s[1][1], trouves)
                self.assignations(s[3][1], trouves)

    def locales(self, stmts, trouves):
        """Noms déclarés avec laz dans un corps, hors fonctions imbriquées."""
        for s in stmts:
            k = s[0]
            if k == 'declare':
                trouves.add(s[1])
            elif k == 'kan':
                self.locales(s[2][1], trouves)
                if s[3]:
                    self.locales(s[3][1], trouves)
            elif k == 'tanke':
                self.locales(s[2][1], trouves)
            elif k == 'pou':
                trouves.add(s[1])
                self.locales(s[3][1], trouves)
            elif k == 'essaie':
                trouves.add(s[2])
                self.locales(s[1][1], trouves)
                self.locales(s[3][1], trouves)

    # ---------- expressions ----------

    def chaine(self, s):
        if '{' not in s:
            return repr(s)
        s2 = s.replace('{{', '\x00').replace('}}', '\x01')
        if any('.' in m.group(1) for m in INTERP_RE.finditer(s2)):
            return self.chaine_chemins(s2)
        def rep(m):
            name = m.group(1)
            if name in self.declared:
                return '\x02' + self.nom(name) + '\x03'
            return m.group(0)
        s2 = INTERP_RE.sub(rep, s2)
        s2 = s2.replace('\x00', '{').replace('\x01', '}')
        if '\x02' not in s2:
            return repr(s2)
        s3 = s2.replace('{', '{{').replace('}', '}}')
        s3 = s3.replace('\x02', '{_s(').replace('\x03', ')}')
        return 'f' + repr(s3)

    def chaine_chemins(self, s2):
        """v11.2 : un texte qui contient {moi.nom} devient une concaténation de morceaux."""
        def litteral(t):
            return repr(t.replace('\x00', '{').replace('\x01', '}'))
        morceaux, dernier = [], 0
        for m in INTERP_RE.finditer(s2):
            if m.start() > dernier:
                morceaux.append(litteral(s2[dernier:m.start()]))
            parts = m.group(1).split('.')
            base = parts[0]
            if base in self.declared or (base == 'moi' and len(parts) > 1):
                if len(parts) == 1:
                    morceaux.append(f'_s({self.nom(base)})')
                else:
                    noms = ', '.join(repr(self.nom(p)) for p in parts[1:])
                    morceaux.append(f'_ch({m.group(0)!r}, {self.nom(base)}, {noms})')
            else:
                morceaux.append(repr(m.group(0)))
            dernier = m.end()
        if dernier < len(s2):
            morceaux.append(litteral(s2[dernier:]))
        return "''.join((" + ', '.join(morceaux) + ",))"

    def expr(self, node):
        k = node[0]
        if k == 'num':
            return repr(node[1])
        if k == 'str':
            return self.chaine(node[1])
        if k == 'bool':
            return 'True' if node[1] else 'False'
        if k == 'walu':
            return 'None'
        if k == 'var':
            return self.nom(node[1])
        if k == 'list':
            return '[' + ', '.join(self.expr(i) for i in node[1]) + ']'
        if k == 'listcomp':
            _, element, var, source, condition, _l = node
            deja = var in self.declared
            self.declared.add(var)
            texte = f'[{self.expr(element)} for {self.nom(var)} in _iter({self.expr(source)})'
            if condition is not None:
                texte += f' if _t({self.expr(condition)})'
            if not deja:
                self.declared.discard(var)
            return texte + ']'
        if k == 'dict':
            return '{' + ', '.join(f'{self.expr(kk)}: {self.expr(vv)}' for kk, vv in node[1]) + '}'
        if k == 'range':
            return f'_rng({self.expr(node[1])}, {self.expr(node[2])})'
        if k == 'or':
            return f'({self.expr(node[1])} or {self.expr(node[2])})'
        if k == 'and':
            return f'({self.expr(node[1])} and {self.expr(node[2])})'
        if k == 'not':
            return f'(not _t({self.expr(node[1])}))'
        if k == 'neg':
            return f'(-{self.expr(node[1])})'
        if k == 'cmp':
            return f'({self.expr(node[2])} {node[1]} {self.expr(node[3])})'
        if k == 'binop':
            op, a, b = node[1], self.expr(node[2]), self.expr(node[3])
            if op == '+':
                return f'_add({a}, {b})'
            if op == '/':
                return f'_div({a}, {b})'
            if op == '%':
                return f'_mod({a}, {b})'
            return f'({a} {op} {b})'
        if k == 'index':
            return f'_idx({self.expr(node[1])}, {self.expr(node[2])})'
        if k == 'attr':
            return f'{self.expr(node[1])}.{self.nom(node[2])}'
        if k == 'call':
            callee = node[1]
            args = ', '.join(self.expr(a) for a in node[2])
            if callee[0] == 'var' and callee[1] in BUILTIN_NAMES and callee[1] not in self.declared:
                liste = '[' + args + ']'
                return f'_b[{callee[1]!r}]({liste}, {node[3]})'
            return f'{self.expr(callee)}({args})'
        raise LazError(f'traduction impossible pour : {k}')

    # ---------- instructions ----------

    def emit_block(self, block, extra=None):
        self.indent += 1
        if extra:
            for ligne in extra:
                self.em(ligne)
        if not block[1] and not extra:
            self.em('pass')
        for s in block[1]:
            self.stmt(s)
        self.indent -= 1

    def emit_kan(self, s, prefix='if'):
        _, cond, body, elseb, line = s
        self.em(f'{prefix} _t({self.expr(cond)}):')
        self.emit_block(body)
        if elseb:
            stmts = elseb[1]
            if len(stmts) == 1 and stmts[0][0] == 'kan':
                self.emit_kan(stmts[0], 'elif')
            else:
                self.em('else:')
                self.emit_block(elseb)

    def globales_de(self, body, params):
        assignes, locs = set(), set(params)
        self.assignations(body[1], assignes)
        self.locales(body[1], locs)
        besoins = sorted((assignes - locs) & self.module_names)
        return [f'global {", ".join(self.nom(n) for n in besoins)}'] if besoins else []

    def stmt(self, s):
        k = s[0]
        if k == 'garde':
            self.em(f'{self.nom(s[1])} = _MEM.get({s[1]!r}, {self.expr(s[2])})')
            if self.indent == 0:
                self.module_names.add(s[1])
        elif k == 'promet':
            _, cond, texte, noms, explication, line = s
            paires = ', '.join(f"({n!r}, lambda: {'.'.join(self.nom(x) for x in n.split('.'))})"
                               for n in noms if n.split('.')[0] in self.declared)
            raison = self.expr(explication) if explication is not None else 'None'
            self.em(f'if not _t({self.expr(cond)}):')
            self.em(f'    raise LazError(_promesse({texte!r}, _valeurs([{paires}]), {raison}), {line})')
        elif k == 'declare' or k == 'assign':
            self.em(f'{self.nom(s[1])} = {self.expr(s[2])}')
            if self.indent == 0:
                self.module_names.add(s[1])
        elif k == 'assign_index':
            self.em(f'_setidx({self.expr(s[1])}, {self.expr(s[2])}, {self.expr(s[3])})')
        elif k == 'assign_attr':
            self.em(f'{self.expr(s[1])}.{self.nom(s[2])} = {self.expr(s[3])}')
        elif k == 'expr':
            self.em(self.expr(s[1]))
        elif k == 'kan':
            self.emit_kan(s)
        elif k == 'tanke':
            self.em(f'while _t({self.expr(s[1])}):')
            self.emit_block(s[2])
        elif k == 'pou':
            self.em(f'for {self.nom(s[1])} in _iter({self.expr(s[2])}):')
            self.emit_block(s[3])
        elif k == 'rend':
            self.em(f'return {self.expr(s[1])}' if s[1] is not None else 'return')
        elif k == 'kase':
            self.em('break')
        elif k == 'swiv':
            self.em('continue')
        elif k == 'fonk':
            if self.indent == 0:
                self.module_names.add(s[1])
            params = ', '.join(self.nom(p) for p in s[2])
            self.em(f'def {self.nom(s[1])}({params}):')
            self.emit_block(s[3], extra=self.globales_de(s[3], s[2]))
            self.em()
        elif k == 'klas':
            if self.indent == 0:
                self.module_names.add(s[1])
            parent = f'({self.nom(s[2])})' if s[2] else ''
            self.em(f'class {self.nom(s[1])}{parent}:')
            self.indent += 1
            if not s[2]:
                self.em('def __init__(moi, *_a):')
                self.indent += 1
                self.em("if hasattr(moi, 'init'):")
                self.indent += 1
                self.em('moi.init(*_a)')
                self.indent -= 1
                self.em('elif _a:')
                self.indent += 1
                self.em("raise LazError('cette klas n\\'a pas de fonction init')")
                self.indent -= 2
            for (mn, params, body, ml) in s[3]:
                pstr = ', '.join(self.nom(p) for p in params)
                self.em(f'def {self.nom(mn)}({pstr}):')
                self.emit_block(body, extra=self.globales_de(body, params))
            self.indent -= 1
            self.em()
        elif k == 'importe':
            chemin = s[1] if os.path.isabs(s[1]) else os.path.join(self.base_dir, s[1])
            chemin = os.path.abspath(chemin)
            if chemin in self.imported:
                return
            self.imported.add(chemin)
            try:
                with open(chemin, 'r', encoding='utf-8') as f:
                    src = f.read()
            except FileNotFoundError:
                raise LazError(f'importe : fichier introuvable : {s[1]}', s[2])
            ast = Parser(tokenize(src)).parse_program()
            self.collecte(ast[1])
            self.em(f'# --- importé depuis {s[1]} ---')
            for st in ast[1]:
                self.stmt(st)
            self.em(f'# --- fin de {s[1]} ---')
        elif k == 'essaie':
            self.em('try:')
            self.emit_block(s[1])
            self.em('except Exception as _err:')
            self.indent += 1
            self.em(f"{self.nom(s[2])} = getattr(_err, 'message', None) or str(_err)")
            for st in s[3][1]:
                self.stmt(st)
            self.indent -= 1
        else:
            raise LazError(f'traduction impossible pour : {k}')

    def traduire(self, source):
        _, lmap = detecte_langue(source)
        ast = Parser(tokenize(source, lmap)).parse_program()
        self.collecte(ast[1])
        self.em('_MEM = _mem_charge(__file__)')
        for s in ast[1]:
            self.stmt(s)
        if self.garde_noms:
            noms = ', '.join(f'{n!r}: {self.nom(n)}' for n in sorted(self.garde_noms))
            self.em(f'_mem_sauve(__file__, {{{noms}}})')
        return PRELUDE_PY + '\n'.join(self.lines) + '\n'

def convertir_langue(source, cible):
    """v5.0 : convertit un fichier Larkhré d'une langue de mots-clés à une autre."""
    cible = cible.lower()
    if cible in ('français', 'classique', 'lazarus'):
        cible = 'francais' if cible == 'français' else 'larkhre'
    if cible != 'larkhre' and cible not in LANGUES:
        dispo = ', '.join(['larkhre'] + sorted(LANGUES))
        raise LazError(f"langue inconnue « {cible} » (disponibles : {dispo})")
    _, rmap = detecte_langue(source)
    avant = dict(rmap) if rmap else {}
    cible_map = LANGUES[cible] if cible != 'larkhre' else {k: k for k in KEYWORDS}
    out = []
    i, n = 0, len(source)
    while i < n:
        c = source[i]
        if c == '"':
            j = i + 1
            while j < n and source[j] != '"':
                if source[j] == '\\':
                    j += 1
                j += 1
            j = min(j + 1, n)
            out.append(source[i:j])
            i = j
            continue
        if c == '#' or (c == '/' and i + 1 < n and source[i+1] == '/'):
            j = i
            while j < n and source[j] != '\n':
                j += 1
            out.append(source[i:j])
            i = j
            continue
        if c.isalpha() or c == '_':
            j = i
            while j < n and (source[j].isalnum() or source[j] == '_'):
                j += 1
            w = source[i:j]
            canon = w if w in KEYWORDS else avant.get(w)
            out.append(cible_map.get(canon, w) if canon else w)
            i = j
            continue
        out.append(c)
        i += 1
    texte = ''.join(out)
    lignes = texte.split('\n')
    lignes = [l for idx, l in enumerate(lignes) if not (idx < 3 and LANGUE_RE.search(l))]
    if cible != 'larkhre':
        lignes.insert(0, f'#langue: {cible}')
    return '\n'.join(lignes)

def traduire_fichier(src_path, out_path):
    with open(src_path, 'r', encoding='utf-8') as f:
        source = f.read()
    base = os.path.dirname(os.path.abspath(src_path)) or '.'
    code = Traducteur(base_dir=base).traduire(source)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(code)

# ============================================================
#  POINT D'ENTRÉE
# ============================================================

BANNER = """
  ╔═══════════════════════════════════════════╗
  ║   Larkhré v3.0 — le langage de Ladji      ║
  ║   Tape ton code, ou « sortir » pour quitter ║
  ╚═══════════════════════════════════════════╝
"""

def repl():
    print(BANNER)
    interp = Interpreter()
    buffer = []
    while True:
        try:
            prompt = '....> ' if buffer else 'LAZ> '
            line = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print('\nAu revoir !')
            break

        if not buffer and line.strip() in ('sortir', 'quit', 'exit'):
            print('Au revoir !')
            break

        buffer.append(line)
        code = '\n'.join(buffer)

        # attendre la fin des blocs { }
        if code.count('{') > code.count('}'):
            continue

        buffer = []
        if not code.strip():
            continue
        try:
            result = interp.run(code)
            if result is not None:
                print(to_text(result))
        except LazError as e:
            print(e)
        except RecursionError:
            print('✘ Erreur Larkhré : récursion trop profonde (boucle infinie ?)')

# ============================================================
#  LE MODE JEU (v6.0) — une vraie fenêtre, 30 images par seconde
# ============================================================

def lance_jeu(interp):
    """Ouvre la fenêtre de jeu et fait tourner interp.frame_fn ~30 fois/s."""
    try:
        import tkinter as tk
    except ImportError:
        print("✘ Le mode jeu a besoin de tkinter (la boîte à fenêtres de Python).")
        print("  Windows/Mac : réinstalle Python depuis python.org (tcl/tk est coché par défaut).")
        print("  Linux : sudo apt install python3-tk")
        print("  (Sinon, joue dans le playground : https://larkhre.github.io/code/)")
        return

    NOMS_TOUCHES = {
        'up': 'haut', 'down': 'bas', 'left': 'gauche', 'right': 'droite',
        'space': 'espace', 'return': 'entree', 'escape': 'echap',
    }

    # petits sons (Windows : vrais bips ; ailleurs : silencieux)
    MELODIES = {
        'piece':     [(988, 60), (1319, 120)],
        'saut':      [(330, 40), (494, 40), (659, 60)],
        'explosion': [(150, 80), (110, 80), (80, 140)],
        'clic':      [(700, 40)],
        'moteur':    [(90, 120)],
        'victoire':  [(523, 100), (659, 100), (784, 100), (1047, 220)],
        'defaite':   [(392, 150), (330, 150), (262, 300)],
    }

    def joue_son(nom):
        if sys.platform != 'win32':
            return
        def _bips():
            try:
                import winsound
                for (freq, duree) in MELODIES.get(nom, []):
                    winsound.Beep(freq, duree)
            except Exception:
                pass
        threading.Thread(target=_bips, daemon=True).start()

    t0 = interp.etat_dessin.get('toile')
    larg = int(t0['w']) if t0 else 480
    haut = int(t0['h']) if t0 else 360

    root = tk.Tk()
    if interp.a_interface and interp.frame_fn is None:
        root.title('Larkhré — ton application (fermer pour quitter)')
    else:
        root.title('Larkhré — mode jeu (Échap ou fermer pour quitter)')
    root.resizable(False, False)
    root.configure(bg='#0d1117')

    erreurs = []

    # ----- v7 : la zone des widgets (interface) -----
    widgets_par_id = {}
    cadre = None
    if interp.a_interface:
        cadre = tk.Frame(root, bg='#0d1117', padx=16, pady=12)
        cadre.pack(fill='x')

    def sur_clic(fn):
        try:
            interp.call_function(fn, [])
            if interp.etat_dessin.get('toile'):
                dessine()
        except LazError as e:
            erreurs.append(e)
            interp.jeu_fini = True
        if interp.jeu_fini:
            try:
                root.destroy()
            except Exception:
                pass

    def construit_widget(cmd):
        genre = cmd['type']
        if genre == 'efface':
            for w in list(widgets_par_id.values()):
                try:
                    w.destroy()
                except Exception:
                    pass
            widgets_par_id.clear()
            if cadre is not None:
                for w in cadre.winfo_children():
                    try:
                        w.destroy()
                    except Exception:
                        pass
            return
        if genre == 'maj':
            w = widgets_par_id.get(cmd['id'])
            if w is None:
                return
            try:
                if isinstance(w, tk.Entry):
                    w.delete(0, 'end')
                    w.insert(0, cmd['texte'])
                else:
                    w.config(text=cmd['texte'])
            except Exception:
                pass
            return
        if cadre is None:
            return
        if genre == 'titre':
            w = tk.Label(cadre, text=cmd['texte'], bg='#0d1117', fg='#f0b429',
                         font=('Segoe UI', 14, 'bold'), anchor='w')
            w.pack(fill='x', pady=(2, 8))
        elif genre == 'etiquette':
            w = tk.Label(cadre, text=cmd['texte'], bg='#0d1117', fg='#e6edf3',
                         font=('Segoe UI', 11), anchor='w', justify='left')
            w.pack(fill='x', pady=3)
            widgets_par_id[cmd['id']] = w
        elif genre == 'bouton':
            fn = interp.actions_boutons.get(cmd['id'])
            w = tk.Button(cadre, text=cmd['texte'], bg='#f0b429', fg='#1a1200',
                          activebackground='#ffd970', font=('Segoe UI', 10, 'bold'),
                          relief='flat', padx=14, pady=5,
                          command=(lambda f=fn: sur_clic(f)) if fn else None)
            w.pack(anchor='w', pady=4)
            widgets_par_id[cmd['id']] = w
        elif genre == 'champ':
            w = tk.Entry(cadre, bg='#1c2330', fg='#e6edf3', insertbackground='#e6edf3',
                         font=('Segoe UI', 11), relief='flat')
            w.pack(fill='x', ipady=5, pady=4)
            widgets_par_id[cmd['id']] = w

    if interp.a_interface:
        for cmd in interp.interface_cmds:
            construit_widget(cmd)
        interp.interface_cmds = []
        interp.widget_live = construit_widget
        interp.champ_valeur_fn = lambda wid: (widgets_par_id[wid].get()
                                              if wid in widgets_par_id and isinstance(widgets_par_id[wid], tk.Entry)
                                              else '')

    # ----- la toile (seulement si le programme dessine ou joue) -----
    canvas = None
    if interp.frame_fn is not None or t0 is not None:
        canvas = tk.Canvas(root, width=larg, height=haut, bg='#0d1117', highlightthickness=0)
        canvas.pack()

    interp.jeu_touches = set()
    interp.jeu_son = joue_son

    def normalise(keysym):
        k = keysym.lower()
        return NOMS_TOUCHES.get(k, k)

    root.bind('<KeyPress>', lambda e: interp.jeu_touches.add(normalise(e.keysym)))
    root.bind('<KeyRelease>', lambda e: interp.jeu_touches.discard(normalise(e.keysym)))
    root.protocol('WM_DELETE_WINDOW', lambda: setattr(interp, 'jeu_fini', True))

    POLICE = ('Consolas', 12)
    etat = {'larg': larg, 'haut': haut}

    def dessine():
        nonlocal canvas
        t = interp.etat_dessin.get('toile')
        if not t:
            return
        if canvas is None:
            canvas = tk.Canvas(root, width=int(t['w']), height=int(t['h']),
                               bg='#0d1117', highlightthickness=0)
            canvas.pack()
        w, h = int(t['w']), int(t['h'])
        if w != etat['larg'] or h != etat['haut']:
            etat['larg'], etat['haut'] = w, h
            canvas.config(width=w, height=h)
        canvas.delete('all')
        for f in t['formes']:
            genre = f[0]
            if genre == 'fond':
                canvas.create_rectangle(0, 0, w, h, fill=f[1], outline='')
            elif genre == 'ligne':
                canvas.create_line(f[1], f[2], f[3], f[4], fill=f[5], width=2)
            elif genre == 'rect':
                _, x, y, rw, rh, c, plein = f
                if plein:
                    canvas.create_rectangle(x, y, x + rw, y + rh, fill=c, outline='')
                else:
                    canvas.create_rectangle(x, y, x + rw, y + rh, outline=c, width=2)
            elif genre == 'cercle':
                _, x, y, r, c, plein = f
                if plein:
                    canvas.create_oval(x - r, y - r, x + r, y + r, fill=c, outline='')
                else:
                    canvas.create_oval(x - r, y - r, x + r, y + r, outline=c, width=2)
            elif genre == 'texte':
                canvas.create_text(f[1], f[2], text=f[3], fill=f[4], anchor='sw', font=POLICE)

    def image_suivante():
        quitte_echap = interp.frame_fn is not None and 'echap' in interp.jeu_touches
        if interp.jeu_fini or quitte_echap:
            try:
                root.destroy()
            except Exception:
                pass
            return
        if interp.frame_fn is not None:
            try:
                interp.pas = 0  # chaque image repart de zéro, comme dans le playground
                interp.call_function(interp.frame_fn, [])
                dessine()
            except LazError as e:
                erreurs.append(e)
                try:
                    root.destroy()
                except Exception:
                    pass
                return
            root.after(33, image_suivante)
        else:
            # mode interface pur : on veille juste sur arrete_jeu()
            root.after(60, image_suivante)

    root.after(33, image_suivante)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    interp.jeu_touches = None
    interp.jeu_son = None
    interp.widget_live = None
    interp.champ_valeur_fn = None
    if erreurs:
        raise erreurs[0]


def run_file(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            source = f.read()
    except FileNotFoundError:
        print(f"✘ Fichier introuvable : {path}")
        sys.exit(1)

    interp = Interpreter()
    interp.base_dir = os.path.dirname(os.path.abspath(path)) or '.'
    interp.memoire_chemin = os.path.abspath(path) + '.memoire'
    interp.charge_memoire()
    try:
        interp.run(source)
        # v6/v7 : jeu temps réel ou application à boutons — la fenêtre s'ouvre !
        if interp.frame_fn is not None or interp.a_interface:
            lance_jeu(interp)
    except LazError as e:
        print(e)
        if interp.histoire:
            print("\n— Le film juste avant l'erreur :")
            for (l, n, v) in interp.histoire:
                print(f"   ligne {l} : {n} = {v}")
        sys.exit(1)
    except RecursionError:
        print('✘ Erreur Larkhré : récursion trop profonde (boucle infinie ?)')
        sys.exit(1)
    finally:
        interp.sauve_memoire()

def main():
    # Correctif accents : force l'affichage UTF-8 (notamment sur Windows)
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass
    # Activer les couleurs ANSI dans les consoles Windows
    if sys.platform == 'win32':
        os.system('')
    args = sys.argv[1:]
    if args and args[0] == '--traduire-vers':
        if len(args) < 3:
            print('Utilisation : larkhre --traduire-vers <langue> programme.laz [sortie.laz]')
            print('Langues : larkhre, ' + ', '.join(sorted(LANGUES)))
            sys.exit(1)
        cible, src = args[1], args[2]
        out = args[3] if len(args) > 3 else (src[:-4] if src.endswith('.laz') else src) + f'.{cible}.laz'
        try:
            with open(src, 'r', encoding='utf-8') as f:
                source = f.read()
            with open(out, 'w', encoding='utf-8') as f:
                f.write(convertir_langue(source, cible))
        except FileNotFoundError:
            print(f'✘ Fichier introuvable : {src}')
            sys.exit(1)
        except LazError as e:
            print(e)
            sys.exit(1)
        print(f'✔ Converti en {cible} : {out}')
        return
    if args and args[0] in ('--traduire', '-t'):
        if len(args) < 2:
            print('Utilisation : larkhre --traduire programme.laz [sortie.py]')
            sys.exit(1)
        src = args[1]
        if len(args) > 2:
            out = args[2]
        else:
            out = (src[:-4] if src.endswith('.laz') else src) + '.py'
        try:
            traduire_fichier(src, out)
        except FileNotFoundError:
            print(f'✘ Fichier introuvable : {src}')
            sys.exit(1)
        except LazError as e:
            print(e)
            sys.exit(1)
        print(f'✔ Traduit en Python : {out}')
        print(f'  Exécution (souvent 10× plus rapide) : python {out}')
        return
    if args:
        run_file(args[0])
    else:
        repl()

if __name__ == '__main__':
    main()
