"""Composants partagés par les graphes 2D et les surfaces 3D : liste de fonctions
modifiable (à la façon de la fenêtre Algèbre de GeoGebra) et curseurs de paramètres."""
import json
import math
import os
import string

from PySide6 import QtCore, QtGui, QtWidgets

import expressions as ex
from interface_commune import BORDURE, ERREUR, PanneauLateral, etiquette

COULEURS_COURBES = ["#4cc9f0", "#f72585", "#ffd166", "#06d6a0", "#9d7dff", "#ff8c42",
                    "#ef476f", "#118ab2", "#caffbf", "#ffadad"]
NOMS_AUTO = [c for c in "fghpqrsuvw"]


def charger_etat(chemin, booleens=None):
    """État sauvegardé d'une page (dictionnaire), vérifié champ par champ : une valeur invalide
    (fichier modifié à la main, version différente…) est ignorée plutôt que d'empêcher la page
    de s'ouvrir. booleens : {clé: valeur par défaut} des cases à cocher."""
    try:
        with open(chemin, encoding="utf-8") as f:
            etat = json.load(f)
    except (OSError, ValueError, RecursionError):
        return {}
    if not isinstance(etat, dict):
        return {}
    propre = {k: v for k, v in etat.items() if k not in ("fonctions", "parametres")}
    if isinstance(etat.get("fonctions"), list):
        fonctions = []
        for e in etat["fonctions"]:
            if not isinstance(e, dict) or not isinstance(e.get("texte"), str) or len(e["texte"]) > ex.LONGUEUR_MAX:
                continue
            f = {"texte": e["texte"], "visible": e.get("visible", True) is not False}
            if isinstance(e.get("couleur"), str) and QtGui.QColor(e["couleur"]).isValid():
                f["couleur"] = e["couleur"]
            fonctions.append(f)
        propre["fonctions"] = fonctions
    if isinstance(etat.get("parametres"), dict):
        propre["parametres"] = {
            nom: min(max(float(v), Curseurs.MIN), Curseurs.MAX) for nom, v in etat["parametres"].items()
            if isinstance(nom, str) and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)}
    for cle, defaut in (booleens or {}).items():
        propre[cle] = etat[cle] if isinstance(etat.get(cle), bool) else defaut
    return propre


def sauver_etat(chemin, etat):
    """Écriture atomique : un fichier temporaire remplace l'ancien, qui reste intact en cas d'échec."""
    temporaire = chemin + ".tmp"
    try:
        with open(temporaire, "w", encoding="utf-8") as f:
            json.dump(etat, f, indent=2, ensure_ascii=False)
        os.replace(temporaire, chemin)
    except OSError:
        pass


class LigneFonction(QtWidgets.QWidget):
    """Une fonction de la liste : couleur, visibilité, expression, suppression."""
    modifiee = QtCore.Signal()
    supprimee = QtCore.Signal(object)

    def __init__(self, texte, couleur, visible, variables, equations=False):
        super().__init__()
        self.variables = variables
        self.equations = equations      # équations en x et y permises (plan 2D)
        self.couleur = couleur
        self.expression = None
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        ligne = QtWidgets.QHBoxLayout()
        ligne.setSpacing(6)
        self.bouton_couleur = QtWidgets.QPushButton()
        self.bouton_couleur.setFixedSize(22, 22)
        self.bouton_couleur.setToolTip("Changer de couleur")
        self.bouton_couleur.clicked.connect(self.couleur_suivante)
        self.case = QtWidgets.QCheckBox()
        self.case.setChecked(visible)
        self.case.setToolTip("Afficher / masquer")
        self.case.toggled.connect(lambda _: self.modifiee.emit())
        self.champ = QtWidgets.QLineEdit(texte)
        self.champ.setMaxLength(ex.LONGUEUR_MAX)
        self.champ.setCursorPosition(0)
        self.champ.textChanged.connect(self.texte_change)
        supprimer = QtWidgets.QPushButton("×")
        supprimer.setFixedSize(26, 26)
        supprimer.setToolTip("Supprimer")
        supprimer.clicked.connect(lambda: self.supprimee.emit(self))
        for w in (self.bouton_couleur, self.case):
            ligne.addWidget(w)
        ligne.addWidget(self.champ, 1)
        ligne.addWidget(supprimer)
        v.addLayout(ligne)
        self.erreur = QtWidgets.QLabel("")
        self.erreur.setWordWrap(True)
        self.erreur.setStyleSheet(f"color: {ERREUR}; font-size: 8.5pt; margin-left: 56px;")
        self.erreur.hide()
        v.addWidget(self.erreur)
        self.appliquer_couleur()
        self.lire()

    def appliquer_couleur(self):
        self.bouton_couleur.setStyleSheet(f"background: {self.couleur}; border: 2px solid {BORDURE}; "
                                          f"border-radius: 11px; padding: 0;")

    def couleurs_prises(self):
        """Couleurs des autres lignes (remplacé par la liste qui contient la ligne)."""
        return set()

    def couleur_suivante(self):
        i = COULEURS_COURBES.index(self.couleur) if self.couleur in COULEURS_COURBES else -1
        suivantes = COULEURS_COURBES[i + 1:] + COULEURS_COURBES[:i + 1]
        prises = self.couleurs_prises()
        # la couleur suivante qui n'est pas déjà utilisée (s'il en reste une)
        self.couleur = next((c for c in suivantes if c not in prises), suivantes[0])
        self.appliquer_couleur()
        self.modifiee.emit()

    def lire(self):
        try:
            self.expression = ex.lire(self.champ.text(), self.variables, self.equations)
            self.erreur.hide()
            self.champ.setStyleSheet("")
        except Exception as e:   # (toute erreur : l'ancienne courbe ne doit pas rester affichée)
            self.expression = None
            vide = not self.champ.text().strip()
            self.erreur.setText("" if vide else str(e))
            self.erreur.setVisible(not vide)
            self.champ.setStyleSheet("" if vide else f"border: 1px solid {ERREUR};")

    def signaler_doublon(self, nom):
        """Affiche (ou retire) l'erreur « nom déjà utilisé » ; nom None : pas de doublon."""
        if nom:
            self.erreur.setText(f"le nom {nom} est déjà utilisé par une autre fonction : choisissez-en un autre")
            self.erreur.show()
            self.champ.setStyleSheet(f"border: 1px solid {ERREUR};")
        elif self.expression is not None and self.erreur.isVisible():
            self.erreur.hide()
            self.champ.setStyleSheet("")

    def texte_change(self, _):
        self.lire()
        self.modifiee.emit()

    def etat(self):
        return {"texte": self.champ.text(), "couleur": self.couleur, "visible": self.case.isChecked()}


class ListeFonctions(QtWidgets.QWidget):
    """Liste de fonctions ; émet « changee » à chaque modification (frappe, couleur, ajout…)."""
    changee = QtCore.Signal()

    def __init__(self, variables, exemples, etats, equations=False):
        super().__init__()
        self.variables = variables
        self.equations = equations
        self.exemples = exemples
        self.num_exemple = -1
        self.lignes = []
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.zone_lignes = QtWidgets.QVBoxLayout()
        self.zone_lignes.setSpacing(6)
        v.addLayout(self.zone_lignes)
        ajout = QtWidgets.QHBoxLayout()
        self.champ_nouveau = QtWidgets.QLineEdit()
        self.champ_nouveau.setMaxLength(ex.LONGUEUR_MAX)
        self.champ_nouveau.setPlaceholderText("Nouvelle fonction…  (Entrée pour ajouter)")
        self.champ_nouveau.returnPressed.connect(self.ajouter_saisie)
        exemple = QtWidgets.QPushButton("Exemple ▸")
        exemple.clicked.connect(self.ajouter_exemple)
        ajout.addWidget(self.champ_nouveau, 1)
        ajout.addWidget(exemple)
        v.addLayout(ajout)
        for e in etats:
            self.ajouter(e.get("texte", ""), e.get("couleur"), e.get("visible", True), signaler=False)

    def ajouter(self, texte, couleur=None, visible=True, signaler=True):
        if couleur is None:
            utilisees = {ligne.couleur for ligne in self.lignes}
            couleur = next((c for c in COULEURS_COURBES if c not in utilisees),
                           COULEURS_COURBES[len(self.lignes) % len(COULEURS_COURBES)])
        ligne = LigneFonction(texte, couleur, visible, self.variables, self.equations)
        ligne.couleurs_prises = lambda ligne=ligne: {autre.couleur for autre in self.lignes if autre is not ligne}
        ligne.modifiee.connect(self.changee.emit)
        ligne.supprimee.connect(self.supprimer)
        self.lignes.append(ligne)
        self.zone_lignes.addWidget(ligne)
        if signaler:
            self.changee.emit()
        return ligne

    def ajouter_saisie(self):
        texte = self.champ_nouveau.text().strip()
        if texte:
            self.ajouter(texte)
            self.champ_nouveau.clear()

    def ajouter_exemple(self):
        self.num_exemple = (self.num_exemple + 1) % len(self.exemples)
        self.ajouter(self.exemples[self.num_exemple])

    def supprimer(self, ligne):
        self.lignes.remove(ligne)
        ligne.setParent(None)
        ligne.deleteLater()
        self.changee.emit()

    def vider(self):
        for ligne in list(self.lignes):
            self.lignes.remove(ligne)
            ligne.setParent(None)
            ligne.deleteLater()

    def fonctions(self):
        """[(expression, couleur, visible, nom affiché)] des fonctions lisibles, noms automatiques f, g, h…
        (les équations, comme x² + y² = 4, n'ont pas de nom : leur nom affiché est None)"""
        pris = {ligne.expression.nom for ligne in self.lignes if ligne.expression and ligne.expression.nom}
        libres = [n for n in NOMS_AUTO if n not in pris] + list(string.ascii_uppercase)
        resultat, vus = [], set()
        for ligne in self.lignes:
            if ligne.expression is None:
                continue
            nom_donne = ligne.expression.nom
            ligne.signaler_doublon(nom_donne if nom_donne in vus else None)
            if nom_donne in vus:   # deux fonctions « f » : la seconde est signalée et ignorée
                continue
            if nom_donne:
                vus.add(nom_donne)
            nom = None if ligne.expression.implicite else (ligne.expression.nom or libres.pop(0))
            resultat.append((ligne.expression, ligne.couleur, ligne.case.isChecked(), nom))
        return resultat

    def parametres(self):
        noms = set()
        for ligne in self.lignes:
            if ligne.expression is not None:
                noms.update(ligne.expression.parametres)
        return sorted(noms)

    def etat(self):
        return [ligne.etat() for ligne in self.lignes]


class Curseurs(QtWidgets.QWidget):
    """Un curseur par paramètre (a, b, k…), créé ou retiré au fil des fonctions saisies.
    Le bouton ▶ anime le paramètre en le faisant aller et venir entre ses bornes."""
    changes = QtCore.Signal()
    PAS = 100    # le curseur travaille en centièmes
    MIN, MAX = -10, 10

    def __init__(self, valeurs_initiales=None):
        super().__init__()
        self.valeurs = dict(valeurs_initiales or {})
        self.lignes = {}
        self.sens = {}
        self.v = QtWidgets.QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(4)
        self.minuteur = QtCore.QTimer(self)
        self.minuteur.setInterval(40)
        self.minuteur.timeout.connect(self.animer)
        self.animes = set()

    def mettre_a_jour(self, noms):
        for nom in list(self.lignes):
            if nom not in noms:
                widget = self.lignes.pop(nom)[0]
                widget.setParent(None)
                widget.deleteLater()
                self.animes.discard(nom)
        for nom in noms:
            if nom not in self.lignes:
                self.creer(nom)
        self.setVisible(bool(self.lignes))

    def creer(self, nom):
        valeur = min(max(float(self.valeurs.get(nom, 1.0)), self.MIN), self.MAX)
        self.valeurs[nom] = valeur
        conteneur = QtWidgets.QWidget()
        ligne = QtWidgets.QHBoxLayout(conteneur)
        ligne.setContentsMargins(0, 0, 0, 0)
        texte = QtWidgets.QLabel()
        texte.setMinimumWidth(78)
        curseur = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        curseur.setRange(self.MIN * self.PAS, self.MAX * self.PAS)
        curseur.setValue(int(round(valeur * self.PAS)))
        lecture = QtWidgets.QPushButton("▶")
        lecture.setFixedSize(30, 26)
        lecture.setCheckable(True)
        lecture.setToolTip(f"Animer {nom}")
        ligne.addWidget(texte)
        ligne.addWidget(curseur, 1)
        ligne.addWidget(lecture)
        self.v.addWidget(conteneur)
        self.lignes[nom] = (conteneur, curseur, texte, lecture)
        self.sens[nom] = 1

        def change(v, nom=nom, texte=texte):
            self.valeurs[nom] = v / self.PAS
            texte.setText(f"<b>{nom}</b> = {v / self.PAS:.2f}")
            self.changes.emit()

        curseur.valueChanged.connect(change)
        lecture.toggled.connect(lambda actif, nom=nom: self.basculer_animation(nom, actif))
        self.valeurs[nom] = valeur
        texte.setText(f"<b>{nom}</b> = {valeur:.2f}")

    def basculer_animation(self, nom, actif):
        (self.animes.add if actif else self.animes.discard)(nom)
        self.lignes[nom][3].setText("❚❚" if actif else "▶")
        if self.animes and not self.minuteur.isActive():
            self.minuteur.start()
        elif not self.animes:
            self.minuteur.stop()

    def animer(self):
        for nom in list(self.animes):
            curseur = self.lignes[nom][1]
            v = curseur.value() + self.sens[nom] * 8
            if v >= curseur.maximum() or v <= curseur.minimum():
                self.sens[nom] *= -1
            curseur.setValue(max(curseur.minimum(), min(curseur.maximum(), v)))

    def valeurs_actuelles(self):
        return {nom: self.valeurs[nom] for nom in self.lignes}


def zone_defilante():
    """Panneau de droite avec défilement : renvoie (cadre, disposition verticale du contenu)."""
    panneau = PanneauLateral()
    externe = QtWidgets.QVBoxLayout(panneau)
    externe.setContentsMargins(2, 2, 2, 2)
    defilement = QtWidgets.QScrollArea()
    defilement.setWidgetResizable(True)
    defilement.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    contenu = QtWidgets.QWidget()
    contenu.setObjectName("contenu")
    v = QtWidgets.QVBoxLayout(contenu)
    v.setContentsMargins(18, 14, 18, 12)
    v.setSpacing(6)
    defilement.setWidget(contenu)
    externe.addWidget(defilement)
    return panneau, v


def barre_titre(nom, principale):
    """Bouton « ← Accueil » suivi du titre de la page."""
    barre = QtWidgets.QHBoxLayout()
    retour = QtWidgets.QPushButton("←  Accueil")
    retour.setObjectName("retour")
    retour.setToolTip("Revenir à la page d'accueil (Ctrl+0)")
    retour.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
    retour.clicked.connect(principale.aller_accueil)
    barre.addWidget(retour)
    barre.addSpacing(10)
    barre.addWidget(etiquette(nom, "titre"))
    barre.addStretch(1)
    return barre

