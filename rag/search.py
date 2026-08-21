from .embeddings import EmbeddingService
from .vector_store import VectorStore
from config import RAG_TOP_K
class CodeSearcher:
    def __init__(self): self.store=VectorStore(); self.embeddings=EmbeddingService()
    def search(self,query,top_k=RAG_TOP_K):
        v=self.embeddings.encode([query])[0]; r=self.store.query(v,max(1,top_k))
        docs=r.get('documents',[[]])[0]; metas=r.get('metadatas',[[]])[0]; ds=r.get('distances',[[]])[0]
        out=[]
        for i,d in enumerate(docs):
            m=metas[i] if i<len(metas) else {}; out.append(f"[{i+1}] {m.get('path')} lines {m.get('start_line')}-{m.get('end_line')} distance={ds[i] if i<len(ds) else '?'}\n{d}")
        return '\n\n'.join(out) if out else 'No semantic code match.'
