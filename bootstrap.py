from __future__ import annotations

import os
import importlib.util
import subprocess
import sys

REQUIRED = {
    "requests": "requests>=2.31.0",
    "chromadb": "chromadb>=1.0.0",
    "sentence_transformers": "sentence-transformers>=3.0.0",
    "ddgs": "ddgs>=9.0.0",
    "psutil": "psutil>=6.0.0",
    "pytest": "pytest>=8.0.0",
}


def missing_packages() -> list[str]:
    return [
        package
        for module, package in REQUIRED.items()
        if importlib.util.find_spec(module) is None
    ]


def ensure_dependencies() -> bool:
    if os.getenv("LOCALFORGE_SKIP_BOOTSTRAP") == "1":
        return True
    missing = missing_packages()
    if not missing:
        return True

    print("=" * 88)
    print("[BOOTSTRAP] Missing dependencies detected")
    print("[BOOTSTRAP] Python:", sys.executable)
    print("[BOOTSTRAP] Installing:", ", ".join(missing))
    print("=" * 88, flush=True)

    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                *missing,
            ],
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        print(f"[BOOTSTRAP ERROR] pip exit code: {exc.returncode}")
        print(
            f'"{sys.executable}" -m pip install {" ".join(missing)}'
        )
        return False

    still_missing = missing_packages()
    if still_missing:
        print("[BOOTSTRAP ERROR] Still missing:", ", ".join(still_missing))
        return False

    print("[BOOTSTRAP] Dependencies ready.", flush=True)
    return True
