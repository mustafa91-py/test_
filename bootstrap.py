from __future__ import annotations
import importlib.util, subprocess, sys

REQUIRED = {
    'requests':'requests>=2.31.0',
    'chromadb':'chromadb>=1.0.0',
    'sentence_transformers':'sentence-transformers>=3.0.0',
    'ddgs':'ddgs>=9.0.0',
    'psutil':'psutil>=6.0.0',
    'pytest':'pytest>=8.0.0',
}

def missing():
    return [pkg for module,pkg in REQUIRED.items() if importlib.util.find_spec(module) is None]

def ensure_dependencies():
    pkgs = missing()
    if not pkgs: return True
    print('[BOOTSTRAP] Installing into:', sys.executable)
    try:
        subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check',*pkgs], check=True)
    except subprocess.CalledProcessError as exc:
        print('[BOOTSTRAP] pip failed:', exc.returncode)
        print(sys.executable, '-m pip install', ' '.join(pkgs))
        return False
    return not missing()
