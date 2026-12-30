"""Repeat the initial one-order integration on five conditions, separately from the locked full suite."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
import tempfile,os,sys,shutil
sys.path.insert(0,str(HERE.parent))
from office import private,document
from hia_theta import _native_lerp
from stock import make,JOBS,read,judge,SCENES
from surface import Surface
from actor import perform,Weights
with tempfile.TemporaryDirectory(dir=HERE) as d:
    root=Path(d)
    os.chdir(root)
    tempfile.tempdir=d
    native=_native_lerp()
    with private(root) as app:
       for scene in ['opposite','stale','after_save','wrong_semantics','bad_cost']:
         os.chdir(root)
         Path(scene).mkdir()
         os.chdir(root/scene)
         path=Path.cwd()/'current.ods'
         draft=Path.cwd()/'draft.ods'
         make(app,scene,path)
         shutil.copyfile(path,draft)
         with document(app,draft) as doc:
            ui=Surface(app,doc,path,SCENES[scene][-1])
            w=Weights(native)
            out=perform(JOBS[0][0],ui,w,'hia')
            print(scene,out,w.trace,ui.events,judge(scene,JOBS[0],read(path)),flush=True)
    os.chdir(HERE)
print('okay')
