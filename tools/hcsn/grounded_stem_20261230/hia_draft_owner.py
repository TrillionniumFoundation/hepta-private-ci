"""Optional one-process caller. No device calls. Tokens are local object identities, never persisted."""
from dataclasses import dataclass
from threading import Lock
if __package__:
    from . import hia_draft as draft
else:
    import hia_draft as draft


@dataclass(frozen=True,eq=False,slots=True)
class Snapshot:
    revision:int
    state:int


class StaleDraft(RuntimeError):
    pass


class DraftOwner:
    """Serialize consumption before exposing a proposal to a single trusted in-process owner."""
    def __init__(self):
        self._lock=Lock()
        self._current=Snapshot(0,draft.EMPTY)

    def snapshot(self):
        with self._lock:
            return self._current

    def advance(self,expected,event,minute=None):
        with self._lock:
            if expected is not self._current:
                raise StaleDraft("draft already advanced")
            revision=expected.revision+1
            try:
                state,value=draft.vm_step(expected.state,event,minute)
            except Exception:
                self._current=Snapshot(revision,draft.EMPTY)
                raise
            self._current=Snapshot(revision,state)
            return self._current,value


if __name__=="__main__":
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from hashlib import sha256
    from pathlib import Path
    import json

    def need(x):
        if not x:
            raise AssertionError("inconsistent draft owner")

    def check(minute):
        owner=DraftOwner()
        token=owner.snapshot()
        init,_=owner.advance(token,"draft",minute)
        armed,_=owner.advance(init,"ask",minute)
        # Deliberately reusing an obsolete pure input demonstrates why the host owns publication.
        need(draft.vm_step(armed.state,"yes")==draft.vm_step(armed.state,"yes")== (0,minute))
        barrier=Barrier(8)
        def try_one(_):
            barrier.wait(timeout=30)
            try:
                _,issued=owner.advance(armed,"yes",minute)
                return issued
            except StaleDraft:
                return None
        with ThreadPoolExecutor(max_workers=8) as pool:
            attempts=list(pool.map(try_one,range(8)))
        need(attempts.count(None)==7 and attempts.count(minute)==1)
        after=owner.snapshot()
        need(after.state==0)
        for name in ("receipt_fail","yes","ask","yes"):
            after,v=owner.advance(after,name)
            need(after.state==0 and v is None)
        staged,_=owner.advance(after,"draft",minute)
        current,_=owner.advance(staged,"ask")
        need(current.state==armed.state)
        try:
            owner.advance(armed,"yes")
        except StaleDraft:
            pass
        else:
            raise ValueError("ABA")
        token,v=owner.advance(current,"yes")
        need(v==minute and token.state==0)
        fresh,_=owner.advance(token,"draft",minute)
        fresh,_=owner.advance(fresh,"ask")
        try:
            owner.advance(fresh,"invalid")
        except ValueError:
            need(owner.snapshot().state==0)
        else:
            raise ValueError("malformed request")
        return dict(minute=minute,issued=1,stale=7,after_failure=0,after_fresh_consent=1,
                    pure_call_repeats=True,aba_blocked=True,invalid_cleared=True)

    print(json.dumps(dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),
                          cases=[check(x) for x in (0,719,1439)],device_actions=0),sort_keys=True,indent=2))
