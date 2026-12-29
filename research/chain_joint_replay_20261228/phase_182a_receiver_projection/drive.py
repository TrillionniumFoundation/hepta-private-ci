"""Evidence collection from dedicated native artifacts only."""
from pathlib import Path
import os,sys,time,shutil,subprocess as sp,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from preflight import setup,check,fileinfo,write,emit,witness,utc,S,T,IDENTITY,CASE,TEST,OLD,need,meta,sha,dump,gate
TARGET=S/CASE
ARGS=['--locked','--offline','--all-features','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--lib']
BOOT=['bash','scripts/project-preflight.sh']
PREFIX='store::growth::tests::confirmation::'
NEW=PREFIX+'growth_receiver_grid_and_both_recovery_entries'
FIRST=PREFIX+'growth_receivers_converge_after_opposite_admission_orders_and_restart'
def init():
    setup()
    need(sha((D/'prep.json').read_bytes())=='6a78358cfb4480eb83c5014f1d0793e268a2ae5dec56b18140bc66825473708d','prior verified copy')
    guard=D/'guard.py';guard.chmod(0o700)
    os.environ.update(RUSTC_WRAPPER=str(guard))
    need(shutil.disk_usage(D).free>65*2**30,'disk reserve')
def call(k,argv,cwd=S,limit=220):
    before=utc();t0=time.monotonic_ns()
    name=k+'.log'
    with (D/name).open('xb')as fd:
        proc=sp.run(argv,cwd=cwd,stdout=fd,stderr=sp.STDOUT,timeout=limit)
    dt=time.monotonic_ns()-t0;after=utc();raw=(D/name).read_bytes()
    record=dict(name=name,code=proc.returncode,args=[str(v).replace(str(D),'$D') for v in argv],
        cwd=str(cwd.relative_to(D)),begin=before,end=after,nanoseconds=dt,raw=fileinfo(D/name),
        nice=os.nice(0),jobs=int(os.environ['CARGO_BUILD_JOBS']))
    with (D/'timeline.jsonl').open('ab')as f:f.write(dump(record))
    print('CALL',k,record['code'],before,after,len(raw),sha(raw),flush=True)
    if proc.returncode:
        print(raw.decode(errors='replace')[-1000:].replace(str(D),'$D'),flush=True)
    need(proc.returncode==0,k)
    return raw
def before():
    init();need(check(S)[0]['tree']==IDENTITY,'baseline')
    dev=call('dev',BOOT+['--dev'])
    need(json.loads(dev)['result']=='PASS'and json.loads(dev)['packages']==26,'preflight')
    write('gate-before.json',dump(gate(S)))
    need(sha((T/'debug/deps'/TEST).read_bytes())==OLD,'existing fixture')
    need(check(S)[0]['tree']==IDENTITY,'same baseline')
    print('DEV',IDENTITY,flush=True)
def launch():
    init()
    need((D/'gate-before.json').is_file(),'baseline preflight')
    old=check(S)
    need(sha(TARGET.read_bytes())=='14e3f87cd582946ac11b11af10277ca1c13841fb8dc8a715220c50d43ff40041','prior module')
    original=TARGET.read_bytes()
    with TARGET.open('ab')as f:f.write((D/'append.rs').read_bytes())
    call('rustfmt',['rustfmt','--edition','2021','--config','skip_children=true',CASE])
    formatted=TARGET.read_bytes();need(formatted.startswith(original),'append only')
    write('formatted.rs',formatted[len(original):])
    call('stage',['git','add','-f','--',CASE])
    curr,rows=check(S,False)
    need(set(rows)==set(old[1])and [k for k in rows if rows[k]!=old[1][k]]==[CASE],'one test module')
    root=witness.root(json.loads((D/'proof.json').read_bytes()),{CASE:rows[CASE]})
    need(root==curr['tree']==sp.check_output(['git','write-tree','--missing-ok'],cwd=S).decode().strip(),'independent candidate')
    call('staged',BOOT+['--staged'])
    call('format',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--','--check'])
    qualification=gate(S)
    need(dump(qualification)==(D/'gate-before.json').read_bytes(),'qualification unchanged')
    record=dict(candidate=curr,file=meta(formatted),original=meta(original),input=meta((D/'append.rs').read_bytes()),
        change=meta(formatted[len(original):]),qualification=qualification,preparation=sha((D/'prep.json').read_bytes()))
    write('staged.json',dump(record));emit('staged.json','STAGED')
    call('native-build',['cargo','test',*ARGS,'--no-run'])
    check_program()
def check_program():
    exe=T/'debug/deps'/TEST
    need(sha(exe.read_bytes())!=OLD,'new binary')
    names=call('roster',[str(exe),'--list','--format','terse']).decode().splitlines()
    need(names.count(NEW+': test')==names.count(FIRST+': test')==1,'selectors')
    write('binary.json',dump(dict(elf=fileinfo(exe),roster=fileinfo(D/'roster.log'),length=len(names))))
    emit('binary.json','PROGRAM')
def exercise():
    init();q=json.loads((D/'staged.json').read_bytes())
    need(check(S,False)[0]==q['candidate'],'test tree')
    path=T/'debug/deps'/TEST
    executable=json.loads((D/'binary.json').read_bytes())['elf']
    need(fileinfo(path)==executable,'staged program')
    def run(k,case,extra):
        raw=call(k,[str(path),case,'--exact','--nocapture','--test-threads=1',*extra],cwd=S/'trillionnium/crates/trnm-pon-node',limit=460)
        need(b'test result: ok. 1 passed; 0 failed; 0 ignored;'in raw,'one selected')
        return raw
    direct=run('order',FIRST,[])
    need(direct.count(b'PON_RECEIVER_ORDER ')==4,'previous test')
    observed=run('grid',NEW,['--ignored'])
    need(observed.count(b'PON_RECEIVER_GRID ')==60,'sixty runs')
    need(fileinfo(path)==executable and check(S,False)[0]==q['candidate'],'same program and tree')
    print('TESTED',q['candidate']['tree'],executable['sha256'],utc(),flush=True)
if __name__=='__main__':
    {'before':before,'launch':launch,'exercise':exercise}[sys.argv[1]]()
