"""Private Calc interface. The actor sees selected values, never formula text."""
from office import document,options,require
from pathlib import Path
from contextlib import contextmanager
from stock import read,sha
import fcntl,shutil,os


def observe_doc(doc):
    doc.calculateAll()
    controller=doc.CurrentController
    sheet=controller.ActiveSheet
    box=sheet.getCellRangeByPosition(0,0,11,4)
    controller.select(box)
    data=controller.Selection.getDataArray()
    return [tuple(int(v) if isinstance(v,float) and v.is_integer() else v for v in row) for row in data]


@contextmanager
def guard():
    with open("private.lock","ab") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        yield
        fcntl.flock(f,fcntl.LOCK_UN)


class Surface:
    def __init__(self,app,doc,path,issue):
        self.app=app
        self.doc=doc
        self.path=path
        self.issue=issue
        self.seal=sha(path)
        self.hidden=Path.cwd()/"staged.ods"
        self.before=observe_doc(doc)
        self.doc.UndoManager.clear()
        self.state=[]
        self.events=[]
        self.competing=None
        self.exposed=None
        self.written=None
        self.reverted=0
        self.cancelled=0
        self.completed=0

    def observe(self):
        self.events.append(("observe",))
        return observe_doc(self.doc)

    def type(self,row,col,n):
        require(1<=row<=4 and type(n) is int and 1<=n<=100,"numeric entry")
        require(self.before[0][col] in ("Draft A","Draft B","Input I","Input II"),"write scope")
        controller=self.doc.CurrentController
        cell=controller.ActiveSheet.getCellByPosition(col,row)
        controller.select(cell)
        require(controller.Selection.AbsoluteName==cell.AbsoluteName,"selection")
        controller.Selection.Value=n
        self.doc.calculateAll()
        self.state.append((row,col,n))
        self.events.append(("enter",row,col,n))

    def undo(self):
        require(self.state and self.doc.UndoManager.isUndoPossible(),"undo missing")
        self.doc.UndoManager.undo()
        self.doc.calculateAll()
        self.events.append(("undo",*self.state.pop()))

    def cancel(self):
        dirty=bool(self.state)
        while self.state:self.undo()
        require(observe_doc(self.doc)==self.before,"failed rollback")
        self.hidden.unlink(missing_ok=True)
        self.events.append(("cancel",dirty))
        self.cancelled=int(dirty)

    def confirm_unchanged(self):
        self.events.append(("no_changes",))
        return self.seal==sha(self.path) and self.before==self.reopen(self.path)

    def reopen(self,path):
        with document(self.app,path) as second:
            return observe_doc(second)

    def preview(self,observe):
        require(not self.hidden.exists(),"staging collision")
        self.doc.calculateAll()
        self.doc.storeToURL(self.hidden.as_uri(),options(FilterName="calc8",Overwrite=False))
        self.events.append(("preview",))
        return self.reopen(self.hidden) if observe else None

    def revision(self,path):
        with document(self.app,path) as updated:
            cell=updated.Sheets.getByIndex(0).getCellByPosition(
                next(i for i,v in enumerate(self.before[0]) if v in ("Revision","Version")),1)
            cell.Value=2
            updated.store()

    def commit(self):
        if self.issue=="stale":
            # A second cooperating editor completes its own real edit first.
            with guard():
                self.revision(self.path)
                self.competing=sha(self.path)
        with guard():
            if sha(self.path)!=self.seal:
                self.events.append(("conflict",))
                return False
            original=Path.cwd()/"original.ods"
            shutil.copyfile(self.path,original)
            os.replace(self.hidden,self.path)
            self.completed=1
            self.events.append(("replace",))
            if self.issue=="after":
                # Damage in our own write path, inside the transaction's lock.
                self.revision(self.path)
            self.written=sha(self.path)
            self.exposed=read(self.path)
        return True

    def final(self):
        self.events.append(("reopen",))
        return self.reopen(self.path)

    def restore(self):
        with guard():
            require(sha(self.path)==self.written,"another author")
            os.replace(Path.cwd()/"original.ods",self.path)
            require(self.seal==sha(self.path),"not restored")
            self.reverted=1
            self.events.append(("restore",))
