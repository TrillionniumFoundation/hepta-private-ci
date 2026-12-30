"""Private 120-row draft test. Never emit raw pairs or per-row traces."""
from pathlib import Path
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import tempfile, subprocess, os, sys, json, selectors, hashlib, threading

ROOT=Path(__file__).resolve().parent
BIN=ROOT/'target/release/examples/av_draft'
PINS=('8f9167c7cba9e2b42ef5c3abd956fc9e31fe75e13dd7ce1fdeb31034aeafd20b',
      'adbb0d41b0df0745972a5094289e3b17b72c031f8c8252b0770ef5d9b0b3e917')
STAGE='--stage-literal'
APPROVE='--approve-private-draft'
COMMIT='--write-approved-private-draft'
RESUME='--recover-approved-private-draft'
WITHDRAW='--withdraw'
DECLINE='--decline'
HALF=8192
E=40+4*HALF
PAD=b'\xa5'

def need(condition,label):
    if not condition:raise RuntimeError(label)

def validate(rows):
    need(type(rows) is list and len(rows)==120 and all(
        type(r) is list and len(r)==2 and all(type(x) is int and 0<=x<=9 for x in r)for r in rows),
        'invalid two-column input')
    return rows

def supplied(files):
    batches=[]
    for f,pin in zip(files,PINS,strict=True):
        path=Path(f)
        need(path.is_file() and not path.is_symlink() and path.stat().st_size==721,'wrong source')
        data=path.read_bytes()
        need(hashlib.sha256(data).hexdigest()==pin,'input commitment mismatch')
        batches.append(validate(json.loads(data)))
    return batches

@contextmanager
def temporary():
    with tempfile.TemporaryDirectory(prefix='av-local-draft-',dir=ROOT) as p:
        yield Path(p)

def proc(path,rows,g,command,flag='',wait=False):
    p=subprocess.Popen([BIN,command,str(g),flag],cwd=path,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
             stderr=subprocess.PIPE,env=dict(os.environ,TMPDIR=str(ROOT)))
    payload=json.dumps(rows,separators=(',',':')).encode()
    try:
        if wait:
            p.stdin.write(payload);p.stdin.close();p.stdin=None
            with selectors.DefaultSelector() as watch:
                watch.register(p.stdout,selectors.EVENT_READ)
                need(watch.select(50),'barrier timeout')
                line=p.stdout.readline()
            need(bool(line),'missing barrier')
            note=json.loads(line)
            need(note.get('barrier')==command and note.get('external_actions')==0,'wrong barrier')
            return p
        raw,err=p.communicate(payload,timeout=50)
        need(raw and not err and p.returncode in (0,2),'private fixture process failed')
        out=json.loads(raw)
        need(out['ok']==(p.returncode==0) and out['external_actions']==0,'wrong exit or effect')
        return out
    except BaseException:
        if p.poll() is None:p.kill()
        p.communicate(timeout=3)
        raise

def ok(path,rows,g,command,flag='',state=None):
    reply=proc(path,rows,g,command,flag)
    need(reply['ok'] and (state is None or reply['phase']==state),'unexpected state for '+command)
    return reply

def image(path):
    return {k.name:hashlib.sha256(k.read_bytes()).digest() for k in path.iterdir()}

def denied(path,rows,g,command,flag='',reason=None):
    before=image(path)
    v=proc(path,rows,g,command,flag)
    need(not v['ok'] and (reason is None or v['error']==reason),'unexpected acceptance or denial at '+command)
    need(before==image(path),'denied call changed storage')
    return v['error']

def interrupt(path,rows,g,cmd,flag,contender,cflag):
    p=proc(path,rows,g,cmd,flag,True)
    try:denied(path,rows,g,contender,cflag,'writer_busy')
    finally:
        p.kill();p.communicate(timeout=5)
        need(p.returncode==-9,'not a real SIGKILL')

def race(path,rows,g,command,flag):
    lock=threading.Barrier(2)
    def once(_):
        lock.wait(timeout=10)
        return proc(path,rows,g,command,flag)
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies=list(pool.map(once,range(2)))
    need(sum(v.get('changed',False) for v in replies)==1,'wrong publication count')
    for r in replies:
        if not r['ok']:need(r['error'] in ('writer_busy','not_approved'),'unexpected concurrent error')
    return {'advanced':1,'others_busy':sum(v.get('error')=='writer_busy' for v in replies),
            'others_unchanged':sum(v.get('changed') is False for v in replies)}

def readback(path,rows,g):
    v=ok(path,rows,g,'verify',state='Draft')
    need(v['stage']==3 and v['verified_rows']==120 and v['verified_fields']==240 and not v['changed'],'bad verification')
    data=(path/f'g{g}.pair').read_bytes()
    w=(path/f'g{g}.witness').read_bytes()
    # Decode independently of the Rust equality check. No row leaves this process.
    n=int.from_bytes(data[40:44],'big')
    body=data[44:44+n]
    need(len(data)==65576 and n==243 and body[:3]==bytes([0xd7,120,2]),'shape mismatch')
    need(data[40:40+n+36]==data[E+32:E+32+n+36] and data[40+n+36:E]==PAD*(4*HALF-n-36)
         and data[E+32+n+36:]==PAD*(4*HALF-n-68),'duplicate, missing or changed draft')
    need(len(w)==560 and w[112:224]!=PAD*112 and w[224:]==PAD*336,'wrong witness count')
    restored=list(zip(body[3::2],body[4::2]))
    a=sum(pair[0]==row[0] for pair,row in zip(restored,rows,strict=True))
    b=sum(pair[1]==row[1] for pair,row in zip(restored,rows,strict=True))
    need(a==b==120,'literal values changed')
    return dict(visible_rows=v['visible_rows'],verified_rows=120,verified_fields=240,
                first_column_exact=a,second_column_exact=b,draft_records=1,witness_records=1)

def no_payload(path,g):
    need((path/f'g{g}.pair').read_bytes()[40:]==PAD*(8*HALF),'preapproval payload')
    need((path/f'g{g}.witness').read_bytes()[112:]==PAD*448,'early witness')

def changed(rows):
    copy=[r.copy() for r in rows]
    copy[0][1]=(copy[0][1]+1)%10
    return copy

def pair_flow(a,b):
    report=[]
    with temporary() as path:
        for g,rows in enumerate((a,b),1):
            ok(path,rows,g,'stage',STAGE,'Pending')
            no_payload(path,g)
            denials={}
            for case,cmd,flag,reason in [
                ('no_approval','write',COMMIT,'not_approved'),('missing_flag','approve','','explicit_command_required'),
                ('premature_read','verify','','not_visible'),('generation_overlap','stage',STAGE,'generation_held')]:
                denials[case]=denied(path,rows,g+(case=='generation_overlap'),cmd,flag,reason)
            denials['wrong_values']=denied(path,changed(rows),g,'approve',APPROVE,'binding_mismatch')
            if g==2:
                denials['stale_generation']=denied(path,a,1,'verify','','stale_generation')
                denials['stale_approval']=denied(path,a,1,'approve',APPROVE,'stale_generation')
            no_payload(path,g)
            ok(path,rows,g,'approve',APPROVE,'Approved')
            no_payload(path,g)
            denials['missing_original']=denied(path,rows,g,'recover',RESUME,'missing_original')
            if g==1:
                interrupt(path,rows,g,'stop_e',COMMIT,'write',COMMIT)
                need(ok(path,rows,g,'status',state='Approved')['stage']==1,'unverified E')
                interrupt(path,rows,g,'stop_fill',RESUME,'recover',RESUME)
                stage=2
            else:
                interrupt(path,rows,g,'stop_w',COMMIT,'recover',RESUME)
                stage=3
            need(ok(path,rows,g,'status',state='Approved')['stage']==stage,'wrong precommit state')
            denials['early_read']=denied(path,rows,g,'verify','','not_visible')
            denials['duplicate_write']=denied(path,rows,g,'write',COMMIT,'recovery_required')
            outcome=race(path,rows,g,'recover',RESUME)
            before=image(path)
            verified=readback(path,rows,g)
            v=ok(path,rows,g,'recover',RESUME,'Draft')
            need(not v['changed'] and before==image(path),'duplicate recovery')
            denials['already_visible']=denied(path,rows,g,'write',COMMIT,'not_approved')
            denials['active_generation']=denied(path,rows,g+1,'stage',STAGE,'generation_held')
            if g==1:interrupt(path,rows,g,'stop_withdraw',WITHDRAW,'recover',RESUME)
            else:ok(path,rows,g,'withdraw',WITHDRAW,'Withdrawn')
            final=ok(path,rows,g,'status',state='Withdrawn')
            need(not final['approval'] and not final['visible_rows'],'still visible')
            denials['withdrawn_read']=denied(path,rows,g,'verify','','not_visible')
            denials['withdrawn_restore']=denied(path,rows,g,'recover',RESUME,'not_approved')
            denials['withdrawn_approval']=denied(path,rows,g,'approve',APPROVE,'not_pending')
            report.append(dict(generation=g,approved_rows=120,readback=verified,interrupts=3 if g==1 else 1,
                concurrent_recovery=outcome,denials=denials,visible_after=0,state=final['phase']))
    return report

def declined(rows):
    with temporary() as path:
        ok(path,rows,1,'stage',STAGE,'Pending')
        ok(path,rows,1,'decline',DECLINE,'Declined')
        denied(path,rows,1,'approve',APPROVE,'not_pending')
        denied(path,rows,1,'write',COMMIT,'not_approved')
        no_payload(path,1)
        return {'state':'Declined','rejected_rows':120,'raw_slots_used':0,'visible_rows':0}

def mutate(path,rows,g,changes,op='recover',flag=RESUME):
    original={k:(path/k).read_bytes() for k in changes}
    def save(f,raw):
        with f.open('wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    try:
        for k,v in changes.items():save(path/k,v)
        return denied(path,rows,g,op,flag)
    finally:
        for k,v in original.items():save(path/k,v)

def flip(b,i):return b[:i]+bytes([b[i]^1])+b[i+1:]

def synthetic_only(rows):
    out={}
    with temporary() as path:
        bad=[rows[:-1],rows+[[1,2]]]+[rows[:-1]+[v] for v in ([1], [1,2,3],[-1,0],[9,10],[0.0,0],[None,2],[False,2],['0',1])]
        out['malformed_rejected']=len([denied(path,v,1,'stage',STAGE) for v in bad])
        need(not list(path.iterdir()),'malformed request left metadata')
        ok(path,rows,1,'stage',STAGE,'Pending')
        interrupt(path,rows,1,'stop_approve',APPROVE,'write',COMMIT)
        no_payload(path,1)
        interrupt(path,rows,1,'stop_h',COMMIT,'recover',RESUME)
        f='g1.pair';w='g1.witness'
        data=(path/f).read_bytes();wit=(path/w).read_bytes();control=(path/'owner').read_bytes()
        samples={'wrong_domain':{f:flip(data,8)},'h_changed':{f:flip(data,84)},
            'E_changed':{f:flip(data,E+80)},'E_deleted':{f:data[:E]+PAD*(4*HALF)},
            'w_changed':{w:flip(wit,17)},'torn_pair':{f:data[:-1]},
            'torn_ledger':{'owner':control[:-1]},'changed_ledger':{'owner':flip(control,23)}}
        faults={k:mutate(path,rows,1,v) for k,v in samples.items()}
        ok(path,rows,1,'recover',RESUME,'Draft')
        readback(path,rows,1)
        faults['acknowledged_witness_lost']=mutate(path,rows,1,{w:wit})
        faults['acknowledged_H_lost']=mutate(path,rows,1,{f:data[:40]+PAD*HALF+data[40+HALF:]})
        out['faults']=faults
    with temporary() as path:
        ok(path,rows,1,'stage',STAGE,'Pending')
        ok(path,rows,1,'approve',APPROVE,'Approved')
        interrupt(path,rows,1,'stop_e',COMMIT,'recover',RESUME)
        ok(path,rows,1,'withdraw',WITHDRAW,'Withdrawn')
        denied(path,rows,1,'recover',RESUME,'not_approved')
        denied(path,rows,1,'verify','','not_visible')
        data=(path/'g1.pair').read_bytes()
        out['withdrawn_prefix_change']=mutate(path,rows,2,{'g1.pair':data[:40]+PAD*(8*HALF)},'stage',STAGE)
        ok(path,rows,2,'stage',STAGE,'Pending')
        ok(path,rows,2,'approve',APPROVE,'Approved')
        interrupt(path,rows,2,'stop_commit',COMMIT,'recover',RESUME)
        readback(path,rows,2)
        ok(path,rows,2,'withdraw',WITHDRAW,'Withdrawn')
        out['withdraw_during_partial']=True
    with temporary() as path:
        ok(path,rows,1,'stage',STAGE,'Pending')
        ok(path,rows,1,'approve',APPROVE,'Approved')
        out['direct_race']=race(path,rows,1,'write',COMMIT)
        readback(path,rows,1)
        ok(path,rows,1,'withdraw',WITHDRAW,'Withdrawn')
    out['extra_kills']=4
    return out

def run(files):
    if files:
        need(len(files)==2,'expected two pinned inputs')
        a,b=supplied(files)
    else:
        a,b=([[i//10%10,i%10]for i in range(120)], [[i%10,(9-i//10)%10]for i in range(120)])
        validate(a);validate(b)
    answer={'source':'two_pinned_predictions' if files else 'synthetic','sha256':hashlib.sha256(BIN.read_bytes()).hexdigest(),
        'host_approval_only':True,'external_actions':0,'shape':[120,2],
        'changed_first':sum(x[0]!=y[0] for x,y in zip(a,b)),
        'changed_second':sum(x[1]!=y[1] for x,y in zip(a,b)),'changed_rows':sum(x!=y for x,y in zip(a,b)),
        'batches':pair_flow(a,b),'declined':declined(a)}
    if not files:answer['synthetic_only']=synthetic_only(a)
    answer['verified_fields']=sum(x['readback']['verified_fields']for x in answer['batches'])
    answer['verified_rows']=sum(x['readback']['verified_rows']for x in answer['batches'])
    answer['interrupted_processes']=sum(x['interrupts']for x in answer['batches'])+answer.get('synthetic_only',{}).get('extra_kills',0)
    answer['temporary_fixture_removed']=True
    return answer

if __name__=='__main__':
    try:print(json.dumps(run(sys.argv[1:]),sort_keys=True,indent=2))
    except RuntimeError as e:raise SystemExit(str(e))from None
    except Exception:raise SystemExit('input or process failure')from None
