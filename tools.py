from __future__ import annotations
import hashlib, os, platform, subprocess, sys
from pathlib import Path
from config import WORKSPACE,VENV_DIR,COMMAND_TIMEOUT,PIP_TIMEOUT,ALLOW_DELETE
from db_manager import get_cache,set_cache,log_package_install
try:
    from ddgs import DDGS
except Exception:
    try: from duckduckgo_search import DDGS
    except Exception: DDGS=None

def safe_path(filename):
    text=str(filename or '').strip().replace('\\',os.sep)
    if not text: return 'ERROR: empty path'
    target=os.path.abspath(os.path.join(WORKSPACE,text.lstrip('/\\'))); root=os.path.abspath(WORKSPACE)
    try:
        if os.path.commonpath([target,root])!=root: return 'ERROR: path escapes workspace'
    except ValueError: return 'ERROR: invalid path'
    return target

def rel(p): return os.path.relpath(p,WORKSPACE).replace('\\','/')
def get_hash(p):
    try:
        h=hashlib.sha256()
        with open(p,'rb') as f:
            for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
        return h.hexdigest()
    except Exception:return None

def list_dir():
    out=[]
    for r,ds,fs in os.walk(WORKSPACE):
        ds[:]=[d for d in ds if d not in {'.git','.venv','__pycache__','node_modules','rag','temp'}]
        out.append('DIR '+rel(r)); out += ['  FILE '+rel(os.path.join(r,f)) for f in sorted(fs) if not f.endswith('.db')]
    return '\n'.join(out)

def read_file(filename):
    p=safe_path(filename)
    if p.startswith('ERROR'): return p
    if not os.path.isfile(p): return 'ERROR: file not found'
    h=get_hash(p); c=get_cache(rel(p),h)
    if c is not None:return c
    try: c=Path(p).read_text(encoding='utf-8')
    except Exception as e:return f'ERROR: {e}'
    set_cache(rel(p),h,c); return c

def write_file(filename,content):
    p=safe_path(filename)
    if p.startswith('ERROR'):return p
    try:
        Path(p).parent.mkdir(parents=True,exist_ok=True); Path(p).write_text(str(content),encoding='utf-8'); h=get_hash(p)
        if h:set_cache(rel(p),h,str(content))
        return f'SUCCESS: wrote {rel(p)}'
    except Exception as e:return f'ERROR: write failed: {e}'

def delete_file(filename):
    if not ALLOW_DELETE:return 'ERROR: delete disabled'
    p=safe_path(filename)
    if p.startswith('ERROR'):return p
    try:os.remove(p);return f'SUCCESS: deleted {rel(p)}'
    except Exception as e:return f'ERROR: delete failed: {e}'

def ensure_venv():
    py=os.path.join(VENV_DIR,'Scripts' if os.name=='nt' else 'bin','python.exe' if os.name=='nt' else 'python')
    if os.path.isfile(py):return py
    subprocess.run([sys.executable,'-m','venv',VENV_DIR],cwd=WORKSPACE,check=True,timeout=300,capture_output=True,text=True);return py

def run_command(cmd):
    cmd=str(cmd or '').strip()
    if not cmd:return 'ERROR: empty command'
    low=cmd.lower(); pip=low.startswith('pip ') or low.startswith('pip3 ') or ' -m pip ' in low; actual=cmd
    if pip:
        try:py=ensure_venv()
        except Exception as e:return f'ERROR: venv {e}'
        if low.startswith('pip '):actual=f'"{py}" -m pip {cmd[4:]}'
        elif low.startswith('pip3 '):actual=f'"{py}" -m pip {cmd[5:]}'
        elif low.startswith('python -m pip '):actual=f'"{py}" -m pip {cmd[14:]}'
    try:
        r=subprocess.run(actual,cwd=WORKSPACE,shell=True,capture_output=True,text=True,encoding='utf-8',errors='ignore',timeout=PIP_TIMEOUT if pip else COMMAND_TIMEOUT)
        out=((r.stdout or '')+(r.stderr or '')).strip() or f'exit_code={r.returncode}'
        if pip:log_package_install(cmd,out)
        return out
    except subprocess.TimeoutExpired:return 'ERROR: command timeout'
    except Exception as e:return f'ERROR: {e}'

def rollback_action():
    try:
        r=subprocess.run('git reset --hard HEAD^',cwd=WORKSPACE,shell=True,capture_output=True,text=True,timeout=120);return (r.stdout+r.stderr).strip()
    except Exception as e:return f'ERROR: {e}'

def search_web(query):
    if DDGS is None:return 'ERROR: ddgs unavailable'
    try:return '\n\n'.join(f"[{i}] {x.get('title','')}\n{x.get('href','')}\n{x.get('body','')}" for i,x in enumerate(DDGS().text(query,max_results=6),1)) or 'No results.'
    except Exception as e:return f'ERROR: {e}'

def index_project():
    from rag.indexer import CodeIndexer
    return CodeIndexer().build()

def search_code(query):
    from rag.search import CodeSearcher
    return CodeSearcher().search(query)

def hardware_status():
    p=[]
    try:
        import psutil; v=psutil.virtual_memory();p.append(f'CPU={psutil.cpu_percent():.1f}% RAM={v.percent:.1f}%')
    except Exception as e:p.append(f'psutil={e}')
    if platform.system().lower()=='windows':
        try:
            r=subprocess.run('nvidia-smi --query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu --format=csv,noheader,nounits',shell=True,capture_output=True,text=True,timeout=10);p.append('GPU='+((r.stdout or r.stderr).strip() or 'n/a'))
        except Exception as e:p.append(f'GPU={e}')
    try:
        r=subprocess.run(['ollama','ps'],capture_output=True,text=True,timeout=10);p.append('OLLAMA:\n'+(r.stdout or r.stderr).strip())
    except Exception as e:p.append(f'ollama={e}')
    return '\n'.join(p)
