from __future__ import annotations
import hashlib, os
from pathlib import Path
from config import WORKSPACE,CODE_CHUNK_LINES,INDEX_EXTENSIONS,EXCLUDED_DIRS
from db_manager import get_cache,set_cache
from .embeddings import EmbeddingService
from .vector_store import VectorStore
class CodeIndexer:
    def __init__(self): self.store=VectorStore(); self.embeddings=EmbeddingService()
    def rel(self,p): return os.path.relpath(p,WORKSPACE).replace('\\','/')
    def file_hash(self,p):
        h=hashlib.sha256()
        with open(p,'rb') as f:
            for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
        return h.hexdigest()
    def iter_files(self):
        for p in Path(WORKSPACE).rglob('*'):
            if not p.is_file() or p.name in {'agent_memory.db','TASKS.md','FINAL_REPORT.md'}: continue
            if any(part in EXCLUDED_DIRS for part in p.parts): continue
            if p.suffix.lower() in INDEX_EXTENSIONS: yield p
    def chunks(self,p):
        try: lines=p.read_text(encoding='utf-8').splitlines()
        except Exception: return []
        out=[]
        for s in range(0,len(lines),CODE_CHUNK_LINES):
            e=min(len(lines),s+CODE_CHUNK_LINES); text='\n'.join(lines[s:e]).strip()
            if text: out.append((s+1,e,text))
        return out
    def index_file(self,p):
        rel=self.rel(p); h=self.file_hash(p); marker='__rag_hash__:'+rel
        if get_cache(marker,h) is not None: return False
        self.store.delete_file(rel); chunks=self.chunks(p)
        if chunks:
            docs=[x[2] for x in chunks]; vecs=self.embeddings.encode(docs); ids=[]; metas=[]
            for s,e,_ in chunks:
                ids.append(hashlib.sha1(f'{rel}:{s}:{e}:{h}'.encode()).hexdigest()); metas.append({'path':rel,'start_line':s,'end_line':e,'file_hash':h})
            self.store.add(ids,docs,metas,vecs)
        set_cache(marker,h,'indexed'); return True
    def build(self):
        changed=total=0
        for p in self.iter_files():
            total+=1
            try: changed += int(self.index_file(p))
            except Exception as e: print('[RAG]',p,e)
        return f'RAG indexed: changed={changed}, scanned={total}, vectors={self.store.count()}'
