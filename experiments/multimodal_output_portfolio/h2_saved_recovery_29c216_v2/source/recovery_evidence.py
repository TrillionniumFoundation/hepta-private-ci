"""R1 graph/load_part unchanged; only its full-raw transport/cache differs."""
from h2_saved_cas import Evidence as OriginalEvidence
import h2_saved_io as io
import recovery_contract as R
from recovery_stream import verify_blob


class Evidence(OriginalEvidence):
    def raw(self,p):
        self.checkpoint();io.require(not self.closed,'open inert original graph')
        digest=p.get('sha256') if type(p) is dict else None
        io.require(digest is not None and io.exact(self.blobs.get(digest),p),
            'cache lookup never bypasses complete descriptor identity')
        if digest in self.cache:
            self.raw_hits+=1;self.cache.move_to_end(digest);return self.cache[digest]
        report,raw=verify_blob(self.root,p,self.blobs,self.checkpoint,retain=True)
        self.raw_misses+=1;self.decompressed_bytes+=report['raw']['bytes']
        # Large values stay live in the current graph but never enter this LRU.
        # Eviction never alters arrays or aliases already owned by that graph.
        if len(raw)<=R.GRAPH_CACHE_BYTES:
            while self.cache and self.cache_bytes+len(raw)>R.GRAPH_CACHE_BYTES:
                _,old=self.cache.popitem(last=False);self.cache_bytes-=len(old)
            self.cache[digest]=raw;self.cache_bytes+=len(raw)
        io.require(self.cache_bytes<=R.GRAPH_CACHE_BYTES,'explicit bounded graph LRU')
        return raw
