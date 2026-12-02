"""Code d'empaquetage (packaging/construire.py) et comportement de l'application installée."""
import importlib
import os
import re
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "packaging"))

import construire  # noqa: E402

windows = pytest.mark.skipif(sys.platform != "win32", reason="exécutables PE : Windows seulement")


@windows
def test_imports_d_un_exe_windows():
    """Le parseur de la table d'imports PE retrouve les DLL de l'interpréteur Python."""
    imports = [nom.lower() for nom in construire.dll_importees(sys.executable)]
    assert "kernel32.dll" in imports
    noyau = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "kernel32.dll")
    assert construire.dll_importees(noyau)          # une DLL système aussi


def test_dll_fournies_par_windows():
    assert construire.fournie_par_windows("api-ms-win-crt-heap-l1-1-0.dll")
    for redistribuable in ("vcruntime140.dll", "msvcp140.dll", "vcomp140.dll", "libgomp-1.dll"):
        assert not construire.fournie_par_windows(redistribuable)


def test_dependances_d_un_seul_dossier(tmp_path, monkeypatch):
    """Les DLL du moteur sont cherchées dans l'ordre des dossiers, récursivement."""
    a, b = tmp_path / "moteur", tmp_path / "mingw"
    for dossier, noms in ((a, ["moteur.exe", "libgomp-1.dll"]), (b, ["libgomp-1.dll", "libgcc_s_seh-1.dll"])):
        dossier.mkdir()
        for nom in noms:
            (dossier / nom).write_bytes(b"")
    imports = {"moteur.exe": ["libgomp-1.dll", "KERNEL32.dll"], "libgomp-1.dll": ["libgcc_s_seh-1.dll"]}
    monkeypatch.setattr(construire, "dll_importees", lambda chemin: imports.get(os.path.basename(chemin), []))
    monkeypatch.setattr(construire, "fournie_par_windows", lambda nom: nom.lower() == "kernel32.dll")
    with pytest.raises(SystemExit, match="dossiers différents"):   # libgomp de a, libgcc de b : mélange
        construire.dependances(str(a / "moteur.exe"), [str(a), str(b)])
    (a / "libgcc_s_seh-1.dll").write_bytes(b"")
    trouvees = construire.dependances(str(a / "moteur.exe"), [str(a), str(b)])
    assert [os.path.basename(c) for c in trouvees] == ["libgcc_s_seh-1.dll", "libgomp-1.dll"]
    with pytest.raises(SystemExit, match="introuvable"):
        construire.dependances(str(a / "moteur.exe"), [str(b / "vide")])


def test_version_lue_dans_le_code():
    """(sans importer l'interface Qt : ce test tourne aussi là où PySide6 n'est pas testé)"""
    assert re.fullmatch(r"\d+\.\d+\.\d+", construire.version())


@pytest.fixture
def mode_installe(tmp_path, monkeypatch):
    """newton_calcul rechargé comme dans NewtonFractals.exe (PyInstaller) installé dans tmp_path."""
    import newton_calcul as nc

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "Newton Fractals" / "NewtonFractals.exe"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData"))
    yield importlib.reload(nc)
    monkeypatch.undo()
    importlib.reload(nc)


def test_donnees_dans_le_profil_en_mode_installe(mode_installe, tmp_path):
    nc = mode_installe
    assert nc.INSTALLE
    assert nc.DOSSIER_DONNEES == str(tmp_path / "AppData" / "NewtonFractals") and os.path.isdir(nc.DOSSIER_DONNEES)
    assert os.path.dirname(nc.FICHIER_PARAMETRES) == nc.DOSSIER_DONNEES


def test_moteur_livre_en_mode_installe(mode_installe, tmp_path):
    nc = mode_installe
    assert nc.trouver_executable() is None                 # pas de recherche du main.exe de développement
    assert "réinstallez" in nc.message_moteur_introuvable()
    moteur = tmp_path / "Newton Fractals" / "moteur" / "moteur.exe"
    moteur.parent.mkdir(parents=True)
    moteur.write_bytes(b"")
    assert nc.trouver_executable() == str(moteur)
