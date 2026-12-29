"""Retain failed relocated-Cargo-home trials. Keep the original offline cache and a new private target."""
from pathlib import Path
import os,sys,subprocess as sp,shutil,json,collections
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import drive
from preflight import S,W,ORIG,T,TEST,OLD,sha,need,check,emit,fileinfo,write,dump,utc
TARGET=D/'artifacts-local-cargo'
def configuration():
    drive.init()
    drive.T=TARGET
    os.environ.update(CARGO_HOME=str(W/'cargo'),CARGO_TARGET_DIR=str(TARGET))
    before=json.loads((D/'staged.json').read_bytes())
    need(check(S,False)[0]==before['candidate'],'exact staged source')
    return before
def go():
    before=configuration()
    need(not TARGET.exists(),'new destination')
    snapshot=ORIG/'artifacts'
    binary=snapshot/'debug/deps'/TEST
    original=fileinfo(binary);need(original['sha256']==OLD,'baseline')
    sp.check_call(['cp','-a','--reflink=auto',str(snapshot),str(TARGET)])
    exe=TARGET/'debug/deps'/TEST
    need(fileinfo(exe)==original and not exe.samefile(binary),'own binary')
    need(all(f.resolve().is_relative_to(TARGET)for f in TARGET.rglob('*') if f.is_symlink()),'local outputs')
    print('RELINK',utc(),before['candidate']['tree'],str(TARGET.name),flush=True)
    drive.call('native-local',['cargo','test',*drive.ARGS,'--no-run'])
    drive.check_program()
    need(fileinfo(binary)==original and check(ORIG/'source')[0]==json.loads((D/'prep.json').read_bytes())['tree'],'original unchanged')
    need(check(S,False)[0]==before['candidate'],'new tree unchanged')
    print('LINKED',utc(),fileinfo(exe),flush=True)
def exercise():
    before=configuration()
    drive.exercise()
if __name__=='__main__':{'go':go,'exercise':exercise}[sys.argv[1]]()
