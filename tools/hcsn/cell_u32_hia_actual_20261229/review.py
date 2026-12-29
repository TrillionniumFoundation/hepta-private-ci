"""Independent decimal evaluation and transcript reconstruction for the u32 HIA host."""
import base64
from decimal import Decimal as D, localcontext
from functools import lru_cache
import hashlib
import io
import itertools
import json
import lzma
from pathlib import Path
import struct
import sys
import zipfile

HERE=Path(__file__).resolve().parent
PLAN=HERE.parents[2]/'research/hcsn_cell_u32_hia_20261229'
LOCK='7c664e7902a8003c498ee284ab7ad77abb454b6d6de1010e157bbb1d0367e6c3'
SMALL='108473d9b4c960647e17ef8771d82549fe8b29c5219599ff6b99ed7566e05254'


def check(v,why):
    if not v:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pin(path,h):
    b=path.read_bytes()
    check(sha(b)==h,'identity '+path.name)
    return b


def inflate(s,limit=2**23):
    dec=lzma.LZMADecompressor(memlimit=2**27)
    b=dec.decompress(base64.b85decode(s),max_length=limit)
    check(dec.eof and not dec.unused_data,'archive')
    return b


def previous(path):
    import ast
    record=json.loads(pin(path,SMALL))
    b=inflate(record['arrays_b85'])
    check(sha(b)==record['report']['sha256'],'prior raw file')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        b=z.read('value.npy')
        end=10+int.from_bytes(b[8:10],'little')
        check(ast.literal_eval(b[10:end].decode('ascii'))==
              {'shape':(458,23),'descr':'<f8','fortran_order':False},'prior shape')
        return struct.unpack('<10534d',b[end:])[::23]


def independent(context,k):
    """Find target via closed real optimum and independent discrete comparison.
    Halley roots and a direct centered risk expression. Decimal precision set by caller.
    """
    b,p,price=map(D,context)
    a=D(51)*b/160
    c=(-a).exp()
    den=1-c
    rate=b*price
    z=(c+(c*c+2*rate*den*den/a).sqrt())/2
    stationary=max(D(0),min(D(k),-z.ln()*k/a))
    fee=rate/k
    @lru_cache(None)
    def g(i):
        return (1-(-a*i/k).exp())/den
    def value(i):
        return -(1-g(i))**2-i*fee
    q=int(stationary)
    peak=max(range(max(0,q-1),min(k,q+2)+1),key=value)
    def inv(y):
        x=y/D('1.18')
        for _ in range(9):
            t=(2*x).exp()
            logcosh=((t+1)/2).ln()-x
            diff=D('1.2')*x+D('.075')*logcosh-y
            if abs(diff)<D('1e-94'):
                return x
            slope=D('1.2')+D('.075')*(t-1)/(t+1)
            curve=D('.30')*t/(t+1)**2
            x -= 2*diff*slope/(2*slope*slope-diff*curve)
        raise ArithmeticError('root precision')
    @lru_cache(None)
    def utility(m):
        n,r=divmod(m,4)
        counts=[(n,4-r)]+([(n+1,r)] if r else [])
        squares=sum(w*g(x)**2 for x,w in counts)
        atoms=[]
        for x,w in counts:
            y=max(x,min(x+k-m,peak))
            atoms.append((p*w/4,2*g(x)-1-squares))
            atoms.append(((1-p)*w/4,inv(2*g(y)-1-g(y)**2+g(x)**2-squares-fee*(y-x))))
        mean=sum(weight*t for weight,t in atoms)
        var=sum(weight*(t-mean)**2 for weight,t in atoms)
        return inv(mean-m*fee-D('.15')*((1+2*var).sqrt()-1))
    if k<=32:
        best=max(range(k+1),key=utility)
    else:
        points=set()
        # Split by residue, bracket by ternary comparisons, keep both middle samples on ties.
        for r in range(4):
            lo,hi=0,(k-r)//4
            while hi-lo>5:
                n=(hi-lo)//3
                x,y=lo+n,hi-n
                u,v=utility(4*x+r),utility(4*y+r)
                if u<v:
                    lo=x+1
                elif u>v:
                    hi=y-1
                else:
                    lo,hi=x,y
            points.update(4*j+r for j in range(lo,hi+1))
        best=max(sorted(points),key=utility)
    return utility,best,peak


def transcript(record):
    raw=inflate(record['log_b85'])
    check(sha(raw)==record['transcript'] and raw.endswith(b'\n'),'captured transcript')
    lines=raw.decode('ascii').splitlines()
    check(len(lines)==record['messages']*2,'events')
    return list(zip(lines[::2],lines[1::2]))


def replay(record,plans,shift=0):
    events=iter(transcript(record))
    calls=0
    nonzero=0
    changed=0
    for k,rows,slot in plans:
        cmd,reply=next(events)
        expect='open '+' '.join(map(str,[k,*itertools.chain.from_iterable(rows)]))
        check(cmd==expect,'opening')
        calls+=1
        rem=k-sum(rows[0])-shift
        check(reply==f'ready {rem} {rem} {calls}','observed balance')
        cmd,reply=next(events)
        if slot==4:
            check(cmd=='deadline' and reply==f'expired {rem} {rem} {calls}','deadline')
        else:
            calls+=1
            left=rem-sum(rows[1+slot])
            check(cmd==f'reveal {slot}' and left>=0 and reply==f'settled {rem} {left} {calls}','charge')
            nonzero+=int(left!=rem)
            changed+=int(k!=rem)
    check(next(events,None) is None and record['abi_calls']==calls and record['rejected']==0,'complete')
    return dict(abi_calls=calls,nonzero_late=nonzero,reduced_carry=changed)


def controls(record):
    pins={"base":"67cf397edd3a45d120a8265ff4614c31036b9f2be3b7935299443221d27c749b","shift":"fcf28a47eca9d3817f376397eb4035ceaa9a551cd20b5b0e4275b2509dda9f2d","invalid":"9fcfdd4228d3dde1b9e12bfe9e7862b1bf64ff8e2aa175fc1e046f7b8b39fe8e"}
    check(all(record[k]['transcript']==pin for k,pin in pins.items()),'delta26 transcript identity')
    cases=[]
    for k in (13,65535,4294967295):
        for slot in range(4):
            for debit in (0,4):
                rows=[[0]*4 for _ in range(5)]
                rows[slot+1][slot]=slot+1
                rows[0][slot]=debit
                cases.append((k,rows,slot))
    base=replay(record['base'],cases)
    shift=replay(record['shift'],cases,1)
    check(base['abi_calls']==shift['abi_calls']==48 and
          record['base']['transcript']!=record['shift']['transcript'],'counterfactual')
    valid='open 5 '+' '.join(map(str,[0,0,0,0,3,0,0,0,0,6]+[0]*10))
    invalid='open 2 '+' '.join(map(str,[0,0,0,3,3,0,0,0,0,6]+[0]*10))
    lines=[(t,'rejected 0 0 0') for t in ('reveal 0','deadline','open','open 1','open -1','open 4294967296')]
    lines.append((valid,'ready 5 5 1'))
    lines.extend((t,'rejected 0 0 1') for t in (valid,'reveal 4','reveal 1','reveal 0 5','deadline 5','reveal -1'))
    lines.extend([('reveal 0','settled 5 2 2'),('reveal 1','rejected 0 0 2'),(valid,'ready 5 5 3'),
                  ('deadline','expired 5 5 3'),('reveal 0','rejected 0 0 3'),('deadline','rejected 0 0 3'),
                  (invalid,'rejected 0 0 3')])
    check(transcript(record['invalid'])==lines and record['invalid']['rejected']==16,'rejections')


def run(path,prior,main,research):
    payload=path.read_bytes()
    data=json.loads(payload)
    r=data['report']
    check(data['run']['exit_code']==0 and not r['defects'] and r['ok'] and r['input_freeze']==LOCK,'execution')
    lock=json.loads(pin(PLAN/'FREEZE.json',LOCK))
    spec=json.loads(pin(PLAN/'PRE_RUN.json',lock['files']['PRE_RUN.json']['sha256']))
    src=json.loads(pin(PLAN/'SOURCES.json',lock['files']['SOURCES.json']['sha256']))
    check(data['run']['pack_sha256']==json.loads((PLAN/'TRANSPORT.json').read_bytes())['zip_sha256'],'bundle')
    def source(name,root):
        s=src['inputs'][name]
        return json.loads(pin(root/s['path'],s['sha256']),parse_float=D)
    old=source('OLD_GRID.json',main)['heldout_cartesian']
    new=source('NEW_GRID.json',research)
    contexts=list(itertools.product(old['budget'],old['deadline_probability'],old['service_cost']))+[(1,D('.35'),D('.15'))]
    contexts+=list(itertools.product(new['budget'],new['deadline'],new['cost']))
    axis=[(i,k) for i in range(85) for k in new['old_k' if i<37 else 'new_k']]
    axis+=[(i,k) for i in spec['large_index'] for k in spec['units_large']]
    check(len(axis)==len(set(axis))==522 and r['guard_denials']==7 and r['ambiguity_control'],'scope')
    old_values=previous(prior)
    raw=inflate(data['rows_b85'])
    check(sha(raw)==r['rows_sha256'],'rows')
    rows=json.loads(raw)
    plans=[]
    gaps=[]
    guards=[]
    calls=[]
    errors=[]
    weak=0
    with localcontext() as ctx:
        ctx.prec=108
        for j,((i,k),row) in enumerate(zip(axis,rows,strict=True)):
            check((i,k)==(row['i'],row['k']),'order')
            f,index,target=independent(contexts[i],k)
            if j<458:
                errors.append(abs(D.from_float(old_values[j])-f(index)))
            opts=[row['solution']]
            if j>=458:
                opts.append(row['repeat'])
            else:
                check(row['repeat'] is None,'precision')
            for o in opts:
                lo,hi=D(o['lower']),D(o['upper'])
                m=o['total']
                check(0<=m<=k and o['target']==target,'late peak')
                x=[(m+3-t)//4 for t in range(4)]
                y=[min(k-m,max(0,target-t)) for t in x]
                check(x==o['early'] and y==o['add_target'],'action')
                check(lo<=f(m)<=f(index)<=hi and f(index)-f(m)<=D(o['upper_regret'])<=D('1e-34'),'bounds')
                check(o['target_calls']<=65 and o['evaluated_totals']<=248,'work')
                calls.append(o['evaluated_totals'])
                guards.append(o['target_calls'])
                gaps.append(D(o['upper_regret']))
                weak+=int(o['unresolved_residue_slopes'])
            m=row['solution']['total']
            q=[row['solution']['early']]+[[a if t==s else 0 for t in range(4)]
                  for s,a in enumerate(row['solution']['add_target'])]
            plans.append([i,k,q])
    check(max(errors)<=D('5e-11') and sha(json.dumps(plans,separators=(',',':')).encode())==r['plans_sha256'],'seal')
    check(r['build']['artifact']==src['prior_artifact'] and
          data['host']['pure']['program']==src['prior_artifact']['core_sha256'] and
          data['host']['pure']['cases']==2610,'implementation')
    host=replay(data['host']['main'],[(k,q,j) for _,k,q in plans for j in range(5)])
    check(host['abi_calls']==4698,'calls')
    controls(data['host'])
    return dict(receipt_sha256=sha(payload),freeze_sha256=LOCK,old_cases=458,large=64,
                decimal_precision=108,verified_intervals=len(gaps),maximum_regret_bound=str(max(gaps)),
                maximum_target_calls=max(guards),maximum_total_calls=max(calls),unresolved_residue_slopes=weak,
                physical_old_max_difference=float(max(errors)),host=host,pure=2610,rejected_events=16,
                intervention_pairs=24,three_delta26_control_hashes_match=True,review_reran_hia=False,training_steps=0)


if __name__=='__main__':
    check(len(sys.argv)==5,'review.py NEW_RECEIPT BALANCED_RECEIPT MAIN_ROOT RESEARCH_ROOT')
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
