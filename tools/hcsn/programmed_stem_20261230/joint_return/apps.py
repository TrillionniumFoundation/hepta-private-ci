"""Fresh private X server. Only our Xedit task card and Calc scratch ledger."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import select
import shutil
import struct
import sys
from tempfile import TemporaryDirectory
import time
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_desktop'))
from desktop import _environment,_UI,_owned


class Reject(ValueError):
    pass


def demand(ok,why):
    if not ok:
        raise Reject(why)


def raster(buf):
    demand(len(buf)>=100,'empty image')
    h=struct.unpack('>25I',buf[:100])
    w,n=h[4:6]
    demand(h[1:3]==(7,2) and 450<=w<=1280 and 250<=n<=900 and h[7]==0 and
           h[11]==32 and h[12]==4*w and h[14:17]==(0xff0000,0xff00,0xff),'XWD format')
    start=h[0]+12*h[19]
    demand(len(buf)==start+n*h[12],'XWD size')
    return np.frombuffer(buf,'u1',n*h[12],start).reshape(n,w,4)[:,:,1].copy()


class Windows:
    def __init__(self,ui,ids,processes):
        self.ui,self.ids,self.processes=ui,ids,processes
        self.formulas=self.undos=0

    def focus(self,role):
        win=self.ids[role]
        self.ui.x('windowraise',win,'windowfocus','--sync',win)
        time.sleep(.1)
        self.guard(role)

    def guard(self,role):
        self.ui.alive()
        demand(all(p.poll() is None for p in self.processes),'missing application')
        demand(self.ui.x('getwindowfocus').strip()==self.ids[role].encode(),'wrong window')

    def see(self,role):
        self.guard(role)
        raw=self.ui.command('xwd','-silent','-nobdrs','-id',self.ids[role])
        self.guard(role)
        return raster(raw)

    def cell(self,text):
        demand(re.fullmatch(r'[1-9][0-9]{3}|=[1-9][0-9+*^()/\-]{2,45}',text),'entry')
        self.guard('calc')
        self.ui.key('ctrl+Home')
        self.guard('calc')
        self.ui.text(text)
        self.guard('calc')
        self.ui.key('Return')
        time.sleep(.3)
        self.formulas+=int(text.startswith('='))

    def copy(self):
        self.guard('calc')
        self.ui.key('ctrl+Home')
        value=self.ui.copy_cell()
        self.ui.key('Escape','Down')
        time.sleep(.1)
        self.guard('calc')
        return value

    def undo(self):
        self.guard('calc')
        self.ui.key('ctrl+z')
        time.sleep(.15)
        self.ui.key('ctrl+Home','Down')
        self.undos+=1
        time.sleep(.1)


@contextmanager
def server(room,env,tools):
    # Same isolation as joint_desktop, allow longer display allocation.
    rd,wr=os.pipe()
    try:
        cmd=[tools['Xvfb'],'-displayfd',str(wr),'-screen','0','1280x900x24',
             '-nolisten','tcp','-noreset','-auth',env['XAUTHORITY']]
        with _owned(cmd,room,env,fds=(wr,)) as proc:
            os.close(wr)
            wr=None
            demand(select.select([rd],[],[],90)[0],'startup limit')
            raw=os.read(rd,64)
            demand(proc.poll() is None and re.fullmatch(rb'[0-9]{1,5}\n',raw),'new server')
            yield _UI(room,dict(env,DISPLAY=':'+raw.strip().decode('ascii')),tools,proc)
    finally:
        os.close(rd)
        if wr is not None:
            os.close(wr)


@contextmanager
def private(card):
    demand(re.fullmatch(r'(?:[0-9]{5}\n){11,20}',card),'synthetic card')
    scratch=HERE/'.scratch'
    scratch.mkdir(exist_ok=True,mode=0o700)
    programs={name:shutil.which(name,path=os.defpath)
              for name in ('Xvfb','xdotool','xwd','libreoffice','xedit','xclip')}
    demand(all(programs.values()),'missing display tools')
    with TemporaryDirectory(dir=scratch) as tmp:
        room=Path(tmp)
        path=room/'card.txt'
        path.write_text(card,encoding='ascii')
        env=_environment(room)
        with server(room,env,programs) as ui:
            edit=[programs['xedit'],'-geometry','880x640+20+20',str(path)]
            calc=[programs['libreoffice'],'-env:UserInstallation='+(room/'profile').as_uri(),
                  '--nologo','--norestore','--nofirststartwizard','--calc']
            with _owned(edit,room,ui.env) as source:
                ui.target=source
                src,_,_=ui.window((('--class','[Xx]edit'),('--name','[Xx]edit')),10)
                with _owned(calc,room,ui.env) as sink:
                    ui.target=sink
                    dst,_,_=ui.window((('--name','Calc'),('--class','libreoffice-calc')),90)
                    demand(src!=dst,'same window')
                    w=Windows(ui,dict(edit=src,calc=dst),(source,sink))
                    time.sleep(.65)
                    w.focus('calc')
                    ui.key('Escape','Escape')
                    yield w,room
    demand(not room.exists(),'temporary path')
