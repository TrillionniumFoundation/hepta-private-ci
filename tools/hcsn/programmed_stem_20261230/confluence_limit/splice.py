"""Recompile the joint logical image. Do not superpose patches that share a physical column."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import physical as u
from physical import np,h,need,Readout,KEY,S,BASE,planes,stream,D
from confluence_budget import budget
CELL=(20,383,5)
LOC=(20,2,127)
COLS=np.arange(8)*128+127
ROW=37
ACTIVE='e341701ad2ceb5bccff334ff8454d24a6589af5bee36e996d0b6a1c62180ae70'

def install(rows):
    need(rows[CELL]==0 and not rows[20,383,5:23].any())
    out=rows.copy()
    out[CELL]=1
    return out

def replace(table,rows,regions):
    out=dict(table)
    report={}
    for tag in regions:
        key=f'blocks.{tag}.out.weight'
        before=table[key]
        after=before.copy()
        after[S]=planes(rows[tag])
        after.flags.writeable=False
        out[key]=after
        report[tag]=dict(f32=int((after.view('u4')!=before.view('u4')).sum()),
                         after=h(after.tobytes()),before=h(before.tobytes()))
    return out,report

def words(before,after):
    rows,cols=np.where(before.view('u4')!=after.view('u4'))
    need(np.all(rows==ROW) and np.array_equal(cols,COLS))
    return dict(row=ROW,cols=COLS.tolist(),before=h(before.tobytes()),after=h(after.tobytes()),
                old_hex=before[ROW,COLS].tobytes().hex(),new_hex=after[ROW,COLS].tobytes().hex())

def patch(weight,record,undo=False):
    need(record['row']==ROW and record['cols']==COLS.tolist())
    a,b=('after','before') if undo else ('before','after')
    src,dst=('new_hex','old_hex') if undo else ('old_hex','new_hex')
    need(h(weight.tobytes())==record[a] and weight[ROW,COLS].tobytes().hex()==record[src])
    z=weight.copy()
    z[ROW,COLS]=np.frombuffer(bytes.fromhex(record[dst]),'<f4')
    need(h(z.tobytes())==record[b])
    return z

def check_projected(p):
    # The reserved address is not a digit slot. Test all legal digit queries directly.
    x=budget.append(p.array)
    y=install(x)
    need(not p.array[20,383,5:23].any())
    need(not p.array[20,384:].any() and x[20,389,2]==0)
    need(np.array_equal(y,budget.append(install(p.array))))
    need(np.array_equal(budget.extra(x),budget.extra(y)))
    bad=x.copy()
    bad[20,389,2]=1
    try:budget.Budget(bad)
    except ValueError:pass
    else:raise ValueError('unexpected collision acceptance')
    a,b=budget.Budget(x),budget.Budget(y)
    need(a.tau==b.tau and a.steps==b.steps)
    same=sum(np.array_equal(m,n) for left,right in zip(a.keys+tuple(a.params),b.keys+tuple(b.params),strict=True)
             for m,n in zip(left,right,strict=True))
    need(same==24)
    probes=np.random.default_rng(9814).integers(-(1<<24),(1<<24)+1,size=(5,384),dtype='i8')
    for i in range(3):
        for refine in (True,False):
            need(np.array_equal(a.scores(i,probes,refine=refine),b.scores(i,probes,refine=refine)))
    q=Readout(y.tobytes(),ACTIVE)
    need(np.array_equal(p.previous,q.previous) and np.array_equal(p.decisions,q.decisions))
    need(q.read(*LOC)[5]==1 and p.read(*LOC)[5]==0)
    calls=0
    for op in ('add','sub','mul'):
        for i in range(10):
            for j in range(10):
                for c in range(10 if op=='mul' else 2):
                    need(p.digit(op,i,j,c)==q.digit(op,i,j,c))
                    calls+=1
    for args in [('mul',10,7,0),('mul',0,7,12)]:
        try:q.digit(*args)
        except ValueError:pass
        else:raise ValueError('unreachable slot accepted')
    return x,y,dict(digit_inputs=calls,forbidden_digit_probes=2,operation_slots=int(q.decisions.size),
                   historical_slots=int(q.previous.size),overlap_rejected=True,sensor_arrays=same,
                   sensor_bits=len(budget.extra(y)),probe_rows=5,settings=6)

def build(folder):
    p=Readout((folder/'child.u8').read_bytes(),BASE)
    x,y,summary=check_projected(p)
    table=u.load(folder)
    layers=tuple(k for k,_ in budget.TAIL)
    first,record=replace(table,install(p.array),[20])
    second,record2=replace(table,x,layers)
    merged,rec=replace(second,y,[20])
    other,rec2=replace(first,budget.append(install(p.array)),layers)
    need(all(merged[k].tobytes()==other[k].tobytes() for k in merged))
    a=words(table[KEY],first[KEY])
    b=words(second[KEY],merged[KEY])
    need(np.array_equal(patch(second[KEY],b),merged[KEY]))
    need(patch(merged[KEY],b,True).tobytes()==second[KEY].tobytes())
    try:patch(second[KEY],a)
    except ValueError:pass
    else:raise ValueError('stale patch accepted')
    unsafe=merged[KEY].copy()
    unsafe[ROW,COLS]=first[KEY][ROW,COLS]
    collided=int(np.count_nonzero(unsafe.view('u4')!=merged[KEY].view('u4')))
    # This sign test on the coefficient is only a diagnostic, not a substitute for the forward.
    probes=np.array([20*1024+j for j in COLS])
    compare,_=stream(merged,probes)
    naive,_=stream({**merged,KEY:unsafe},probes)
    err=int(np.count_nonzero((compare>0)!=(naive>0)))
    need(np.array_equal(compare>0,y[20,COLS]))
    meta=dict(base=BASE,budgeted=h(x.tobytes()),exception_only=h(install(p.array).tobytes()),target=ACTIVE,
              added_bit=list(CELL),joint_address=list(LOC),budget=record2,standalone_patch=a,
              combined_patch=b,stale_rejected=True,naive_word_collisions=collided,
              naive_probe_flips=err,equal_after_recompile=True,undo_exact=True,summary=summary,
              original_changes=int(np.count_nonzero(y!=p.array)),
              changed_f32=sum(rec2[l]['f32'] if l!=20 else int(np.count_nonzero(
                    merged[KEY].view('u4')!=table[KEY].view('u4'))) for l in layers))
    return merged,y,meta

def evaluate(folder):
    data,intended,report=build(folder)
    all_scores=[]
    for group in range(32):
        v,_=stream(data,group*1024+np.arange(1024))
        print(group,float(abs(v).min()),file=sys.stderr,flush=True)
        all_scores.append(v)
    z=np.stack(all_scores)
    readback=(z[:24]>0).astype('u1')
    need(np.array_equal(readback,intended) and abs(z[:24]).min()>.90 and abs(z[24:]).max()<.01)
    model=Readout(readback.tobytes(),ACTIVE)
    need(model.read(*LOC)[5]==1)
    budget.Budget(readback)
    report['joint_dense']=dict(total=len(z)*1024,legal_bits=readback.size,errors=int((intended!=readback).sum()),
                              min_abs=float(abs(z[:24]).min()),illegal_max=float(abs(z[24:]).max()),
                              trace=float(z[CELL]),score=h(z.tobytes()),decoded=model.digest)
    return report
if __name__=='__main__':
    if not __debug__:raise ValueError('requires assertions')
    print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=1))
