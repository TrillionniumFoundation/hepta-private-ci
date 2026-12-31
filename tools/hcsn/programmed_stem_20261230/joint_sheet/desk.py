"""Open only a fresh, disposable workbook in an isolated graphical session."""
from pathlib import Path
from contextlib import contextmanager
import os,re,shutil,sys,time
from tempfile import TemporaryDirectory
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_return'))
from apps import Windows,server,demand,_environment,_owned


class Calc(Windows):
    def goto(self,cell):
        demand(re.fullmatch('[A-M](?:[1-9]|1[0-3])',cell),'cell')
        self.guard('calc')
        self.ui.key('Escape','ctrl+Home')
        offset=int(cell[1:])-1
        # Cross the header horizontally before the merged summary row.
        for n,key in ((min(4,offset),'Down'),(ord(cell[0])-65,'Right'),(max(0,offset-4),'Down')):
            if n:
                self.ui.x('key','--repeat',str(n),'--repeat-delay','18',key)
        self.guard('calc')

    def read(self,cell):
        self.goto(cell)
        x=self.ui.copy_cell()
        self.ui.key('Escape')
        return int(x)

    def write(self,cell,value):
        demand(cell in ('F5','D5','J5') and type(value) is int and 0<=value<9999,'edit')
        self.goto(cell)
        self.ui.text(str(value))
        self.ui.key('Return')
        time.sleep(.35)
        self.guard('calc')

    def refresh(self):
        self.guard('calc')
        self.ui.key('ctrl+shift+F9')
        time.sleep(.35)


@contextmanager
def private(room,books):
    demand(len(books)==2 and [b.name for b in books]==['indigo.ods','fern.ods'],'names')
    demand(all(b.parent==room and not b.is_symlink() for b in books),'file')
    tools={n:shutil.which(n,path=os.defpath) for n in ('Xvfb','xdotool','xwd','libreoffice','xclip')}
    demand(all(tools.values()),'dependencies')
    with TemporaryDirectory(dir=room) as tmp:
        work=Path(tmp)
        env=_environment(work)
        with server(work,env,tools) as ui:
            calc=[tools['libreoffice'],'-env:UserInstallation='+(work/'profile').as_uri(),
                  '--nologo','--norestore','--nofirststartwizard','--calc',*map(str,books)]
            with _owned(calc,work,ui.env) as proc:
                ui.target=proc
                windows=[]
                for book in books:
                    win,_,_=ui.window((('--name',book.name),),90)
                    windows.append(Calc(ui,dict(calc=win),(proc,)))
                demand(windows[0].ids!=windows[1].ids,'ambiguous focus')
                time.sleep(.9)
                yield windows
    demand(not work.exists(),'cleanup')
