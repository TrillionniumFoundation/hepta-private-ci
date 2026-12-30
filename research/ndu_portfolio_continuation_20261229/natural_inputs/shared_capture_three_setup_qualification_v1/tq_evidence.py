"""Incremental bounded records with independent observations before each rejection."""
from pathlib import Path
from .tq_io import write,canonical,deep,bound_time

class Evidence:
    def __init__(self,directory,deadline):
        self.directory=Path(directory);self.directory.mkdir(mode=0o700,parents=True)
        self.deadline=deadline;self.records=[]
    def _save(self,row,phase):
        raw=canonical(row)
        if len(raw)>524288:raise ValueError("individual qualification record cap")
        name=str(len(self.records)-1).zfill(3)+"_"+phase+".json"
        pin=write(self.directory/name,row,maximum=524288)
        return dict(path=name,**pin)
    def check(self,name,passed,details):
        bound_time(self.deadline)
        row=dict(name=name,kind="positive",passed=bool(passed),details=details)
        self.records.append(row);row["evidence"]=self._save(row,"complete")
        if not row["passed"]:raise AssertionError(name)
        return row
    def reject(self,name,action,errors=(ValueError,),observer=None):
        bound_time(self.deadline)
        before=None if observer is None else deep(observer())
        row=dict(name=name,kind="rejection",entered=True,passed=False,before=before)
        self.records.append(row);row["entered_evidence"]=self._save(row,"entered")
        primary=None
        try:action()
        except errors as error:
            row.update(expected_error=True,error_type=type(error).__name__,error=str(error)[:2048])
        except BaseException as error:
            primary=error;row.update(unexpected_error=type(error).__name__,error=str(error)[:2048])
        finally:
            try:
                row["after"]=None if observer is None else deep(observer())
                row["passed"]=bool(row.get("expected_error")) and canonical(before)==canonical(row["after"])
                row["completed_evidence"]=self._save(row,"complete")
            except BaseException as error:
                row["retention_error"]=type(error).__name__+":"+str(error)[:512]
                if primary is None:primary=error
        if primary is not None:raise primary.with_traceback(primary.__traceback__)
        if not row["passed"]:raise AssertionError(name)
        return row
    def summary(self):
        return dict(count=len(self.records),rejections=sum(r["kind"]=="rejection" for r in self.records),
            passed=all(r["passed"] for r in self.records),
            records=[{k:r[k] for k in ("name","kind","passed","evidence","entered_evidence","completed_evidence") if k in r}
                     for r in self.records])
