"""One direct rustc --test of the protocol fixture. Select archived rlibs via Cargo's previous direct dependency fingerprints."""
from pathlib import Path
import json,sys,os,subprocess as sp,time,shutil
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import drive
from preflight import S,ORIG,T,TEST,OLD,sha,need,check,emit,fileinfo,write,dump,utc
BIN=D/'test-bin';REF=D/'archived-inputs'
PKG=S/'trillionnium/crates/trnm-pon-node'
def configure():
    drive.init()
    drive.T=BIN
    drive.TEST='grid-single-link'
    baseline=json.loads((D/'staged.json').read_bytes())
    need(check(S,False)[0]==baseline['candidate'],'staged source')
    need(sp.check_output(['rustc','--version'],cwd=PKG).decode().strip()==json.loads((D/'prep.json').read_bytes())['tools']['rustc'],'rustc version')
    os.environ.update(CARGO_MANIFEST_DIR=str(PKG),CARGO_PKG_NAME='trnm-pon-node',CARGO_CRATE_NAME='trnm_pon_node',
        CARGO_TARGET_DIR=str(BIN))
    return baseline
def collect():
    need(not REF.exists()and not BIN.exists(),'fresh test-only destination')
    start=ORIG/'artifacts'
    binary=start/'debug/deps'/TEST
    need(fileinfo(binary)['sha256']==OLD and check(ORIG/'source')[0]==json.loads((D/'prep.json').read_bytes())['tree'],'source cache')
    sp.check_call(['cp','-a','--reflink=auto',str(start),str(REF)])
    need(not binary.samefile(REF/'debug/deps'/TEST)and fileinfo(REF/'debug/deps'/TEST)==fileinfo(binary),'copy')
    need(all(f.resolve().is_relative_to(REF)for f in REF.rglob('*')if f.is_symlink()),'local input')
    (BIN/'debug/deps').mkdir(parents=True)
    return start
def graph():
    p=REF/'debug';original=ORIG/'artifacts/debug'
    f=Path('.fingerprint/trnm-pon-node-171a6ff15b9604cf/test-lib-trnm_pon_node.json')
    raw=(p/f).read_bytes()
    need((original/f).read_bytes()==raw,'retained fingerprint')
    info=json.loads(raw);items={}
    for _,crate,_,h in info['deps']:
        digest=h.to_bytes(8,'little').hex();matches=[];candidate=[]
        for lib in sorted((p/'deps').glob('lib'+crate+'-*.rlib')):
            suffix=lib.stem.rsplit('-',1)[1]
            row,=(p/'.fingerprint').glob('*-'+suffix+'/lib-'+crate)
            fingerprint=row.read_text().strip()
            candidate.append([lib.name,fingerprint])
            if digest==fingerprint:matches.append(lib)
        lib,=matches
        before=original/'deps'/lib.name
        need(not before.samefile(lib)and fileinfo(lib)==fileinfo(before),'independent linked input')
        items[crate]=dict(archive=lib.name,hash64=digest,available=candidate,**fileinfo(lib))
    features=json.loads(info['features'])
    need(len(items)==len(info['deps'])==22 and features==['default','pq-native-openssl','pq-root-v3']and info['rustflags']==[],'previous unit')
    return dict(fingerprint=info,source_sha256=sha(raw),direct=items,features=features)
def argv(graph):
    d=REF/'debug/deps'
    args=['--test','--crate-name','trnm_pon_node','--edition=2021','src/lib.rs','-C','embed-bitcode=no',
       '-C','strip=debuginfo','-C','codegen-units=1','-L','dependency='+str(d)]
    for feat in graph['features']:args+=['--cfg','feature="'+feat+'"']
    for crate,v in sorted(graph['direct'].items()):args+=['--extern',crate+'='+str(d/v['archive'])]
    return args
def go():
    before=configure()
    collect();evidence=graph();write('inputs.json',dump(evidence))
    target=BIN/'debug/deps'/drive.TEST
    need(not target.exists(),'test destination')
    print('SINGLE',utc(),before['candidate']['tree'],len(evidence['direct']),flush=True)
    drive.call('test-link',['rustc',*argv(evidence),'-o',str(target)],cwd=PKG,limit=470)
    drive.check_program()
    need(fileinfo(ORIG/'artifacts/debug/deps'/TEST)['sha256']==OLD,'previous binary preserved')
    need(graph()==evidence and check(S,False)[0]==before['candidate'],'same direct inputs and candidate')
    print('LINKED',utc(),fileinfo(target),flush=True)
def exercise():
    configure()
    drive.exercise()
def lint():
    configure()
    evidence=graph()
    need(dump(evidence)==(D/'inputs.json').read_bytes(),'same inputs')
    drive.call('test-lint',['clippy-driver',*argv(evidence),'--emit=metadata','-o',str(BIN/'grid.rmeta'),'-D','warnings'],cwd=PKG)
if __name__=='__main__':{'go':go,'exercise':exercise,'lint':lint}[sys.argv[1]]()
