"""Local observer for a single, explicitly enrolled two-quote subtask.

Construct only inside the owner process with an already authorized host session.
The tools, their arguments, outputs and any user text stay outside this observer.
No method here can send a query, grant consent or open a database.
"""
from contextlib import contextmanager

TOOLS=("search_direct_flight","search_onestop_flight")


def ensure(ok,why):
    if not ok:
        raise ValueError(why)


class Observer:
    __slots__=("_session","_index","_tried","_phase","_suggestion")

    def __init__(self,session):
        self._session=session
        self._index=0
        self._tried=[]
        self._phase="new"
        self._suggestion=None

    def abort(self):
        if self._phase!="closed":
            self._phase="closed"
            self._tried.clear()
            self._suggestion=None
            self._session.cancel()

    @contextmanager
    def _expect(self,phase):
        try:
            ensure(self._phase==phase,"observer phase")
            yield
        except BaseException:
            self.abort()
            raise

    def _send(self,kind,**fields):
        result=self._session.push(dict(kind=kind,seq=self._index,**fields))
        self._index+=1
        if result is None:
            return None
        ensure(result.after_seq==self._index-1,"misaligned suggestion")
        return result.label if result.label in (*TOOLS,"reply") else None

    def begin(self):
        with self._expect("new"):
            self._suggestion=self._send("user",cues=[])
            self._phase="ready"
            return self._suggestion

    def issued(self,tool):
        with self._expect("ready"):
            ensure(type(tool) is str and tool in TOOLS and tool not in self._tried,"quote tool")
            self._tried.append(tool)
            self._suggestion=None
            self._send("assistant",action=tool,parallel=False)
            self._phase="waiting"

    def completed(self,*,verified):
        with self._expect("waiting"):
            ensure(verified is True,"tool outcome unverified")
            self._suggestion=self._send("tool")
            self._phase="ready"
            return self._suggestion

    def finish(self,*,terminal_ok):
        with self._expect("ready"):
            ensure(self._tried and type(terminal_ok) is bool,"terminal")
            self._send("assistant",action="reply",parallel=False)
            status=self._session.finish(success=terminal_ok)
            self._phase="closed"
            self._suggestion=None
            self._tried.clear()
            return status
