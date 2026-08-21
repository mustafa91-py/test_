def _load_indexer():
    from .indexer import CodeIndexer
    return CodeIndexer

def _load_searcher():
    from .search import CodeSearcher
    return CodeSearcher

__all__ = ['_load_indexer', '_load_searcher']
