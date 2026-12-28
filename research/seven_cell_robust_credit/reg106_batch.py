"""A single snapshot for an all-or-none group of V6 reads. One owner per runtime instance."""
from reg104_core import MemoryRuntime,StaleSource
from reg105_read import PackedRuntime
from v6.contracts import MemoryRequest,OPERATIONS,valid_digest


class Batch:
    _binding=None

    def load(self,expected_digest=None):
        if self._binding is None:
            return super().load(expected_digest)
        if expected_digest!=self._binding[1]:
            raise StaleSource("unexpected snapshot in batch")
        return self._binding

    def read_batch(self,items,expected_digest):
        if not isinstance(items,(list,tuple)) or not 1<=len(items)<=144 or not valid_digest(expected_digest):
            raise ValueError("bounded work and active identity required")
        work=tuple((request,op) for request,op in items)
        if any(type(req) is not MemoryRequest or op not in OPERATIONS for req,op in work):
            raise ValueError("typed requests and operations required")
        db=self.source.db
        if self._binding is not None or db.in_transaction or self.artifacts.db.in_transaction:
            raise ValueError("runtime already in use")
        results=[]
        try:
            db.execute("BEGIN")
            try:
                header,pin=super().load(expected_digest)
                wanted=(header["generation"],pin)
                cut=header["source_cut"]
                self._binding=(header,pin)
                for req,op in work:
                    result=self.read(req,op,expected_digest=pin)
                    if (result["status"]!="ok" or result["snapshot_digest"]!=pin
                            or result["generation"]!=wanted[0]):
                        raise StaleSource("cannot deliver the requested batch")
                    results.append(result)
            finally:
                self._binding=None
                db.rollback()
            if self.artifacts.active()!=wanted or self.source.cut!=cut:
                raise StaleSource("snapshot changed before batch release")
        except Exception:
            self.loaded.clear()
            raise
        return results


class ReadBatch(Batch,MemoryRuntime):
    pass


class PackedBatch(Batch,PackedRuntime):
    pass
