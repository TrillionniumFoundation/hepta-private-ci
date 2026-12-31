"""Two adjacent visible cells on a private Calc sheet, paired with a private Xedit card."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import os,re,shutil,sys,time
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_return'))
from apps import Windows,server,demand,Reject,_owned,_environment
from pixels import Decoder,source_row,sheet_font,result_row,digest
from route import LEARN,PERMITS

# Same two disposable applications as joint_return. Only the temporary directory changes.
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



def build(prefix):
    demand(re.fullmatch(r'[1-9][0-9]{2}',prefix),'visit code')
    return '\n'.join(('55555',)+LEARN[:10]+(prefix+'89',)+PERMITS)+'\n'


def source(w,prefix):
    w.focus('edit')
    a=w.see('edit')
    decoder=Decoder(5,7,[(str(d)*5,source_row(a,d)) for d in range(10)])
    demand(decoder.read(source_row(a,10))==prefix+'89','visit row')
    return decoder


def set_id(w,identity):
    demand(re.fullmatch('[1-9][0-9]{2}[1-8]',identity),'id format')
    w.guard('calc')
    w.ui.key('ctrl+Home','Right')
    w.guard('calc')
    w.ui.text(identity)
    w.guard('calc')
    w.ui.key('Return')
    time.sleep(.25)


def pick(a):
    amount=result_row(a)
    demand((a[125:139,125:179]==255).all(),'B1 overflow')
    code=a[125:139,180:212]
    return np.hstack((amount,code))


def read_sheet(w,decoder):
    clip=w.copy()
    previous=None
    for _ in range(14):
        time.sleep(.09)
        pair=pick(w.see('calc'))
        if previous is not None and np.array_equal(pair,previous):
            left,right=decoder.read(pair[:,:32]),decoder.read(pair[:,32:])
            demand(left==clip and left[0]==right[-1],'unpaired sheet')
            return left,right,pair
        previous=pair
    raise Reject('unstable display')
