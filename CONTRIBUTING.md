# Contributing

Thanks for your interest in Newton Fractals! The project follows a simple team workflow.

## Workflow

1. **Open or pick an issue** describing the bug or the feature (templates are provided).
2. **Create a branch** from `main`, named after the type of change:
   `feat/…`, `fix/…`, `test/…`, `ci/…`, `cd/…`, `docs/…`, `perf/…`.
3. **Commit** with a short prefix matching the type (`feat: …`, `fix: …`, `test: …`,
   `ci: …`, `docs: …`), and reference the issue (`Closes #12`).
4. **Open a pull request** — the template asks for a summary and a test plan.
5. **CI must be green**: lint, Linux build and tests, Windows MinGW and MSVC builds, and —
   for pull requests that touch the application or its packaging — the *Installateur Windows*
   job (installer built, installed, updated, self-tested and uninstalled).
6. **Review, then merge** into `main` (merge commit, keeping the branch's commits).

## Releases

1. Update `VERSION` in `ConsoleApplication2/NewtonFractalsDrawing.py` (in a pull request).
2. Once merged, push a matching tag `vX.Y.Z` from `main`.
3. The `Release` workflow checks that the tag matches `VERSION`, runs the full CI, builds and
   tests the Windows installer, then publishes `NewtonFractals-Setup-X.Y.Z.exe` and the source
   archive, with notes generated from the merged pull requests.

See [docs/INSTALLATION.md](docs/INSTALLATION.md) to build the installer locally.

## Development setup

```bash
python -m pip install -r requirements-dev.txt
cd ConsoleApplication2
g++ -O2 -fopenmp -Wall -Wextra -o main main.cpp Tableau.cpp CNum.cpp
cd ..
```

## Before opening a pull request

```bash
ruff check .            # lint
python -m pytest        # tests (engine tests need the compiled main / main.exe)
```

- New logic comes with tests in `tests/`.
- Tests must not write into the project folder (use `tmp_path`).
- The interface tests run off-screen (`QT_QPA_PLATFORM=offscreen`): no display needed.
