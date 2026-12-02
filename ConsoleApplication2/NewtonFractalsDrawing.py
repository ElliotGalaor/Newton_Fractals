"""Visualisations mathématiques : point d'entrée de l'interface Qt.

On arrive sur une page d'accueil qui présente les visualisations disponibles :
fractales de Newton, ensemble de Mandelbrot, graphes de fonctions 2D (à la façon de
GeoGebra) et surfaces 3D. On passe de l'une à l'autre par l'accueil, le bouton
« ← Accueil » ou le menu « Visualisations » (Ctrl+0 à Ctrl+4).
Pour les fractales, le calcul C++ (main.exe) tourne en arrière-plan ; après un zoom
ou un déplacement, la vue est recalculée automatiquement en pleine résolution.

Utilisation :
    python NewtonFractalsDrawing.py                         (page d'accueil)
    python NewtonFractalsDrawing.py --vue graphe2d          (ouvre directement une visualisation)
    python NewtonFractalsDrawing.py --bornes -0.3 0.3 -0.3 0.3   (accueil ; la page Newton affichera results.txt)
    python NewtonFractalsDrawing.py --enregistrer fractale.png    (image de Newton seule, sans fenêtre)
    python NewtonFractalsDrawing.py --exe chemin\\vers\\programme.exe

Dans une visualisation :
    molette        zoom centré sur la souris
    clic-glisser   déplacer la vue
    H              revenir à la vue de l'image calculée
    Entrée         (dans un champ) lancer le calcul

Nécessite PySide6, pyqtgraph et PyOpenGL, installés depuis PyPI (python -m pip install
pyside6 pyqtgraph PyOpenGL). Le PySide6 de MSYS2 fonctionne mais est lent à charger (ses
DLL ne sont pas signées : Windows les analyse, parfois les bloque) : si le script est lancé
avec lui et qu'un Python avec le PySide6 officiel existe sur la machine, il se relance
tout seul avec ce dernier.
"""
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys

_SANS_FENETRE = {"-h", "--help", "--version", "--enregistrer"}
if not os.environ.get("NEWTON_FRACTALS_RELANCE") and not getattr(sys, "frozen", False) \
        and not _SANS_FENETRE & {a.split("=")[0] for a in sys.argv[1:]}:   # (une seule fois, et si une fenêtre s'ouvre)
    print("Ouverture de l'interface...", flush=True)   # (le chargement de Qt peut prendre quelques secondes)

import numpy as np


def _vient_de_msys2(chemin):
    return "msys64" in os.path.normcase(chemin or "")


def _relancer_avec_un_autre_python(seulement_officiel=False):
    """Relance ce script avec un autre Python où PySide6 et pyqtgraph se chargent.

    Utilisé quand Qt ne se charge pas avec ce Python (DLL de MSYS2 non signées, bloquées
    par le contrôle d'applications de Windows), et aussi pour préférer le PySide6
    officiel (PyPI) à celui de MSYS2 : avec ce dernier, l'interface met de 7 à 40 secondes
    à s'ouvrir (Windows analyse ses DLL non signées) et pyqtgraph y dessine mal.
    Avec seulement_officiel=True, les Python de MSYS2 ne sont pas essayés."""
    if os.environ.get("NEWTON_FRACTALS_RELANCE"):
        return   # déjà relancé une fois : on n'insiste pas
    candidats = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Python", "bin", "python.exe"),
                 shutil.which("py")]
    for dossier in os.environ.get("PATH", "").split(os.pathsep):
        candidats += [os.path.join(dossier, nom) for nom in ("python.exe", "python3.exe")]
    actuel = os.path.normcase(os.path.abspath(sys.executable))
    vus = set()
    for c in candidats:
        if not c or not os.path.isfile(c) or (seulement_officiel and _vient_de_msys2(c)):
            continue
        cle = os.path.normcase(os.path.abspath(c))
        if cle == actuel or cle in vus:
            continue
        vus.add(cle)
        try:
            essai = subprocess.run([c, "-c", "import PySide6, PySide6.QtWidgets, pyqtgraph, sys; "
                                             "sys.exit('msys64' in PySide6.__file__.lower())"],
                                   capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            continue
        if essai.returncode == 0:
            env = dict(os.environ, NEWTON_FRACTALS_RELANCE="1")
            sys.exit(subprocess.call([c, os.path.abspath(__file__)] + sys.argv[1:], env=env))


# Application empaquetée (NewtonFractals.exe) : Python et Qt sont embarqués, rien à relancer
EMPAQUETE = bool(getattr(sys, "frozen", False))

# PySide6 de MSYS2 : on préfère, s'il existe, un Python avec le PySide6 officiel (bien plus rapide)
_spec = None if EMPAQUETE else importlib.util.find_spec("PySide6")
if _spec is not None and _vient_de_msys2(_spec.origin):
    _relancer_avec_un_autre_python(seulement_officiel=True)

try:
    import pyqtgraph  # noqa: F401  (vérifie que pyqtgraph se charge avec ce Qt)
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError as erreur_qt:
    if not EMPAQUETE:
        _relancer_avec_un_autre_python()
    sys.exit(f"Impossible de charger Qt avec ce Python ({sys.executable}) :\n  {erreur_qt}\n\n"
             "Installe PySide6 et pyqtgraph dans ton Python Windows (leurs DLL sont signées) :\n"
             '  & "$env:LOCALAPPDATA\\Python\\bin\\python.exe" -m pip install pyside6 pyqtgraph PyOpenGL\n'
             "puis relance : python NewtonFractalsDrawing.py")

import mandelbrot_calcul as mc
import newton_calcul as nc
from accueil import PageAccueil
from interface_commune import STYLE, sauver_png_rgb
from vue_graphe2d import VueGraphe2D
from vue_mandelbrot import VueMandelbrot
from vue_newton import VueNewton
from vue_surfaces3d import VueSurfaces3D

TITRE = "Visualisations mathématiques"
NOM_LOGICIEL = "Newton Fractals"
VERSION = "1.1.0"   # (le workflow de release vérifie qu'elle correspond au tag vX.Y.Z)


ICI = os.path.dirname(os.path.abspath(__file__))   # (dans _internal une fois empaqueté)


def chemin_icone():
    return os.path.join(ICI, "icone.png")


def chemin_manuel():
    """Manuel utilisateur : installé avec le logiciel, ou dans docs/manuel en développement."""
    for chemin in (os.path.join(nc.DOSSIER_APPLICATION, "manuel", "index.html"),
                   os.path.join(os.path.dirname(ICI), "docs", "manuel", "index.html")):
        if os.path.isfile(chemin):
            return chemin
    return None


def preparer_mandelbrot():
    """Paramètres de départ de la page Mandelbrot, et dernier résultat s'il est encore valable."""
    p = dict(mc.DEFAUTS)
    memo = nc.charger_parametres(mc.FICHIER_PARAMETRES)
    if memo:
        p.update({k: memo[k] for k in mc.DEFAUTS if k in memo})
    mu = nc.resultat_memorise(memo, mc.lire_binaire)
    if mu is not None:
        p["hauteur"], p["largeur"] = mu.shape
    return p, mu


class FenetrePrincipale(QtWidgets.QMainWindow):
    """Pages empilées : l'accueil et les visualisations (créées à leur première ouverture)."""

    def __init__(self, args, executable):
        super().__init__()
        self.args = args
        self.executable = executable
        self.vues = {}
        self.pile = QtWidgets.QStackedWidget()
        self.accueil = PageAccueil(self.ouvrir)
        self.pile.addWidget(self.accueil)
        self.setCentralWidget(self.pile)
        self.preparer_opengl()

        menu = self.menuBar().addMenu("&Visualisations")
        for texte, raccourci, action in (("Accueil", "Ctrl+0", self.aller_accueil),
                                         ("Fractales de Newton", "Ctrl+1", lambda: self.ouvrir("newton")),
                                         ("Ensemble de Mandelbrot", "Ctrl+2", lambda: self.ouvrir("mandelbrot")),
                                         ("Graphes 2D", "Ctrl+3", lambda: self.ouvrir("graphe2d")),
                                         ("Surfaces 3D", "Ctrl+4", lambda: self.ouvrir("surfaces3d"))):
            a = QtGui.QAction(texte, self)
            a.setShortcut(QtGui.QKeySequence(raccourci))
            a.triggered.connect(action)
            menu.addAction(a)
            if texte in ("Accueil", "Ensemble de Mandelbrot"):
                menu.addSeparator()
        menu.addSeparator()
        quitter = QtGui.QAction("Quitter", self)
        quitter.setShortcut(QtGui.QKeySequence("Ctrl+Q"))
        quitter.triggered.connect(self.close)
        menu.addAction(quitter)

        aide = self.menuBar().addMenu("&Aide")
        manuel = QtGui.QAction("Manuel d'utilisation", self)
        manuel.setShortcut(QtGui.QKeySequence("F1"))
        manuel.triggered.connect(self.ouvrir_manuel)
        aide.addAction(manuel)
        donnees = QtGui.QAction("Ouvrir le dossier des données", self)
        donnees.triggered.connect(lambda: QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(nc.DOSSIER_DONNEES)))
        aide.addAction(donnees)
        aide.addSeparator()
        a_propos = QtGui.QAction(f"À propos de {NOM_LOGICIEL}", self)
        a_propos.triggered.connect(self.a_propos)
        aide.addAction(a_propos)
        self.aller_accueil()

    def closeEvent(self, evenement):
        # Un calcul en cours ne doit pas continuer en arrière-plan après la fermeture
        for vue in self.vues.values():
            if hasattr(vue, "arreter"):
                vue.arreter()
                vue.processus.waitForFinished(2000)
        super().closeEvent(evenement)

    def ouvrir_manuel(self):
        chemin = chemin_manuel()
        if chemin:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(chemin))
        else:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl("https://github.com/ElliotGalaor/Newton_Fractals#readme"))

    def a_propos(self):
        moteur = self.executable or "introuvable"
        QtWidgets.QMessageBox.about(
            self, f"À propos de {NOM_LOGICIEL}",
            f"<h3>{NOM_LOGICIEL} {VERSION}</h3>"
            "<p>Visualisations mathématiques : fractales de Newton, ensemble de Mandelbrot, "
            "graphes 2D et surfaces 3D.</p>"
            "<p>Moteur de calcul C++ (OpenMP), interface Qt (PySide6, pyqtgraph).</p>"
            f"<p><small>Moteur : {moteur}<br>Données : {nc.DOSSIER_DONNEES}</small></p>"
            '<p><a href="https://github.com/ElliotGalaor/Newton_Fractals">'
            "github.com/ElliotGalaor/Newton_Fractals</a></p>")

    def preparer_opengl(self):
        """Widget OpenGL invisible (1 pixel), créé avant le premier affichage de la fenêtre.
        Sans lui, la première ouverture de la page 3D oblige Qt à recréer la fenêtre pour lui
        donner une surface OpenGL : elle se ferme puis se rouvre."""
        try:
            from PySide6.QtOpenGLWidgets import QOpenGLWidget
        except ImportError:
            return   # sans OpenGL, la page 3D affichera de toute façon un message
        self.opengl_invisible = QOpenGLWidget(self)
        self.opengl_invisible.setFixedSize(1, 1)
        self.opengl_invisible.lower()   # sous la page affichée

    def creer_vue(self, nom):
        if nom == "newton":
            p, indices = nc.preparer(self.args)
            return VueNewton(self, p, indices, self.executable)
        if nom == "mandelbrot":
            p, mu = preparer_mandelbrot()
            return VueMandelbrot(self, p, mu, self.executable)
        if nom == "graphe2d":
            return VueGraphe2D(self)
        return VueSurfaces3D(self)

    def ouvrir(self, nom):
        if nom not in self.vues:
            try:
                self.vues[nom] = self.creer_vue(nom)
            except Exception as e:   # (ex. état sauvegardé illisible : on propose de repartir de zéro)
                if not self.reinitialiser_apres_erreur(nom, e):
                    return
                self.vues[nom] = self.creer_vue(nom)
            self.pile.addWidget(self.vues[nom])
        vue = self.vues[nom]
        self.pile.setCurrentWidget(vue)
        self.setWindowTitle(f"{vue.NOM} — {TITRE}")
        self.statusBar().showMessage(getattr(vue, "MESSAGE_STATUT", ""))

    def reinitialiser_apres_erreur(self, nom, erreur):
        """La page n'a pas pu être créée : propose d'effacer ses réglages sauvegardés."""
        import vue_graphe2d
        import vue_surfaces3d
        fichiers = {"graphe2d": [vue_graphe2d.FICHIER_ETAT], "surfaces3d": [vue_surfaces3d.FICHIER_ETAT],
                    "newton": [nc.FICHIER_PARAMETRES], "mandelbrot": [mc.FICHIER_PARAMETRES]}[nom]
        reponse = QtWidgets.QMessageBox.warning(
            self, NOM_LOGICIEL,
            f"La page n'a pas pu s'ouvrir :\n{erreur!r}\n\n"
            "Effacer ses réglages enregistrés et réessayer ?",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No)
        if reponse != QtWidgets.QMessageBox.StandardButton.Yes:
            return False
        for chemin in fichiers:
            try:
                os.remove(chemin)
            except OSError:
                pass
        return True

    def aller_accueil(self):
        self.pile.setCurrentWidget(self.accueil)
        self.setWindowTitle(TITRE)
        self.statusBar().showMessage("Choisissez une visualisation.")


# --- Lancement ----------------------------------------------------------------
def sans_console():
    """Exe installé (sans console) : rien de ce qui est écrit sur la sortie n'est visible."""
    return sys.stdout is None or sys.stderr is None


def afficher(texte, erreur=False):
    """Message en ligne de commande : dans la console, ou dans une boîte de dialogue pour l'exe installé."""
    if not sans_console():
        print(texte, file=sys.stderr if erreur else sys.stdout)
        return
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)   # noqa: F841
    boite = QtWidgets.QMessageBox.critical if erreur else QtWidgets.QMessageBox.information
    boite(None, NOM_LOGICIEL, texte)


# Messages d'argparse (en anglais) → français
_TRADUCTIONS = [("usage: ", "utilisation : "), ("options:", "options :"),
                ("show this help message and exit", "affiche cette aide et quitte"),
                ("show program's version number and exit", "affiche la version et quitte"),
                ("invalid choice", "choix invalide"), ("choose from", "valeurs possibles :"),
                ("expected one argument", "une valeur attendue"), ("expected 4 arguments", "4 valeurs attendues"),
                ("unrecognized arguments", "options inconnues"), ("invalid float value", "nombre invalide"),
                ("invalid int value", "nombre entier invalide"), ("argument ", "option ")]


def _traduire(texte):
    for anglais, francais in _TRADUCTIONS:
        texte = texte.replace(anglais, francais)
    return texte


class Analyseur(argparse.ArgumentParser):
    """Ligne de commande en français, lisible aussi depuis l'exe installé (sans console)."""

    def _print_message(self, message, file=None):
        if message:
            afficher(_traduire(message).rstrip(), erreur=file is sys.stderr)

    def error(self, message):
        afficher(_traduire(f"{self.format_usage()}erreur : {message}").rstrip(), erreur=True)
        sys.exit(2)


def lire_arguments():
    p = Analyseur(description=TITRE)
    p.add_argument("--vue", choices=("accueil", "newton", "mandelbrot", "graphe2d", "surfaces3d"), default=None,
                   help="page ouverte au lancement (par défaut : l'accueil)")
    p.add_argument("--fichier", default=nc.FICHIER_RESULTATS, help="résultat de Newton à afficher (results.txt ou .bin)")
    p.add_argument("--bornes", nargs=4, type=float, metavar=("MIN_X", "MAX_X", "MIN_Y", "MAX_Y"),
                   help="zone du plan complexe de --fichier (affiché à l'ouverture de la page Newton)")
    p.add_argument("--eps", type=float, help="précision utilisée pour --fichier")
    p.add_argument("--iterations", type=int, help="nombre d'itérations utilisé pour --fichier")
    p.add_argument("--polynome", help="polynôme utilisé pour --fichier, ex. \"z^3 - 2z + 2\"")
    p.add_argument("--exe", help="chemin du programme C++ compilé (sinon recherche automatique)")
    p.add_argument("--enregistrer", metavar="IMAGE.png",
                   help="enregistre l'image de Newton (--fichier) dans ce fichier, sans ouvrir la fenêtre")
    p.add_argument("--auto-test", metavar="RAPPORT.json",
                   help="ouvre chaque page, lance les calculs, écrit un rapport et quitte (utilisé par la CI)")
    p.add_argument("--version", action="version", version=f"{NOM_LOGICIEL} {VERSION}")
    return p.parse_args()


def auto_test(fenetre, chemin_rapport):
    """Vérification de bout en bout de l'application (installée ou non) : chaque page s'ouvre,
    le moteur C++ calcule une fractale de Newton et un ensemble de Mandelbrot, les graphes 2D
    tracent leurs courbes. La page 3D est vérifiée sans être affichée (OpenGL est souvent
    absent des machines de test). Renvoie le code de sortie : 0 si tout est bon."""
    import json
    import time

    def attendre(condition, secondes):
        debut = time.time()
        while not condition() and time.time() - debut < secondes:
            QtWidgets.QApplication.processEvents()
            time.sleep(0.02)
        return condition()

    rapport = {"version": VERSION, "moteur": fenetre.executable, "donnees": nc.DOSSIER_DONNEES, "pages": {}}
    for nom in ("newton", "mandelbrot", "graphe2d"):
        try:
            fenetre.ouvrir(nom)
            vue = fenetre.vues[nom]
            if nom == "graphe2d":
                ok = attendre(lambda vue=vue: len(vue.courbes) > 0, 10)
                rapport["pages"][nom] = {"ok": ok, "courbes": len(vue.courbes)}
            elif fenetre.executable is None:
                rapport["pages"][nom] = {"ok": False, "erreur": "moteur de calcul introuvable"}
            else:
                ok = attendre(lambda vue=vue: vue.donnees is not None and vue.calcul_en_cours is None, 120)
                rapport["pages"][nom] = {"ok": ok, "statut": vue.label_statut.text(),
                                         "taille": list(vue.donnees.shape) if vue.donnees is not None else None}
        except Exception as e:   # le rapport doit être écrit quoi qu'il arrive
            rapport["pages"][nom] = {"ok": False, "erreur": repr(e)}
    import vue_surfaces3d
    rapport["pages"]["surfaces3d"] = {"ok": vue_surfaces3d.ERREUR_OPENGL is None,   # pyqtgraph.opengl embarqué
                                      "erreur_opengl": repr(vue_surfaces3d.ERREUR_OPENGL)}
    fenetre.aller_accueil()
    rapport["ok"] = all(page["ok"] for page in rapport["pages"].values())
    with open(chemin_rapport, "w", encoding="utf-8") as f:
        json.dump(rapport, f, indent=2, ensure_ascii=False)
    return 0 if rapport["ok"] else 1


def main():
    args = lire_arguments()
    app = QtWidgets.QApplication(sys.argv)

    if args.enregistrer:
        # Le fichier demandé (--fichier) d'abord ; à défaut, le dernier calcul de l'interface
        def echec(texte):
            afficher(texte, erreur=True)
            sys.exit(1)

        if os.path.isfile(args.fichier):
            indices = nc.lire_fichier_resultat(args.fichier)
        elif args.fichier != nc.FICHIER_RESULTATS:
            echec(f"Fichier introuvable : {args.fichier}")
        else:
            indices = nc.preparer(args)[1]
        if indices is None:
            echec(f"Aucun résultat à enregistrer : {args.fichier} est absent ou illisible")
        if not sauver_png_rgb(nc.table_couleurs()[np.clip(indices, 0, 255)], args.enregistrer):
            echec(f"Enregistrement impossible : {args.enregistrer}")
        afficher(f"Image enregistrée : {args.enregistrer}")
        return

    app.setStyleSheet(STYLE)
    app.setApplicationName(NOM_LOGICIEL)
    app.setApplicationVersion(VERSION)
    if os.path.isfile(chemin_icone()):
        app.setWindowIcon(QtGui.QIcon(chemin_icone()))
    fenetre = FenetrePrincipale(args, nc.trouver_executable(args.exe))
    if args.auto_test:
        fenetre.resize(1400, 850)
        fenetre.show()
        sys.exit(auto_test(fenetre, args.auto_test))
    # On arrive toujours sur l'accueil (même lancé par main.exe : la page Newton affichera
    # alors son résultat à l'ouverture), sauf si --vue demande une page précise
    if args.vue and args.vue != "accueil":
        fenetre.ouvrir(args.vue)
    fenetre.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
