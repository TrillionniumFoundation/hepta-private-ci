"""Independent arithmetic on archived, finite, paired transfer observations.

No training, input text, upstream imports, network or model execution.
"""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import base64
import json
import math
import re
import struct
import sys
import zlib

DIR=Path(__file__).resolve().parent
TRIAL=DIR.parent/'work458'
PIN={'driver':'21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b',
     'script':'ecd29d285573a74db3f7edad79268b70b7b8ed56152f2ef61394ee2ad90efbe6',
     'plan':'8178e0c6834c73ad803551280c2ca7a141a753eefb3d3d78f12aebb9702a3253',
     'editions':'7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a'}
BOOK='01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e'
SOURCES='67e787934726adf739c514074730deefaaa73a44ddb5061878f874acce39bcd3'
STARTS='e46b479ca5c6ca43020488ce7f1371985ab09ea4c56916fa8650f84b890817e1'
SIZES=[12001,11546,9876,14643,12885,14754,13865,14499,13728,12423,11170,12470]
ARMS=[('hcsn',3),('gru',3),('hcsn',10),('gru',10)]
NAMES=['%s_%03d'%x for x in ARMS]+['bigram']
STEPS=[0,100,200,300,400]
BATCH=8*64
TARGETS=32768
GROUPS=TARGETS//BATCH

def check(ok,tag):
    if not ok:
        raise ValueError(tag)

def sha(b):
    return sha256(b).hexdigest()

def fingerprint(s):
    return isinstance(s,str) and re.fullmatch('[0-9a-f]{64}',s) is not None

def nonnegative(x):
    return type(x) in (int,float) and math.isfinite(x) and x>=0

def avg(v):
    return sum(v,F())/len(v)

def signs(a):
    return {'positive':sum(x>0 for x in a),'zero':sum(x==0 for x in a),'negative':sum(x<0 for x in a)}

def choose_step(rows):
    check([k for k,_ in rows]==STEPS and all(nonnegative(x) for _,x in rows),'validation')
    return min(rows,key=lambda e:(e[1],e[0]))

def choose_rates(runs):
    """Select each architecture only from the same-book validation scores."""
    scores=[choose_step(r['validation'])[1] for r in runs]
    return tuple(min((i,i+2),key=lambda j:(scores[j],runs[j]['milli'])) for i in (0,1))

def radius(deltas):
    """Minimum total variation from equal book weights to a zero weighted mean."""
    check(len(deltas)==3,'three books')
    u=F(1,3)
    m=avg(deltas)
    if m==0:
        return F()
    z=sorted((x if m>0 else -x) for x in deltas)
    if z[0]>0:
        return None
    gap=abs(m)
    cost=F()
    for source in reversed(z[1:]):
        transfer_gain=source-z[0]
        if transfer_gain*u>=gap:
            return cost+gap/transfer_gain
        cost+=u
        gap-=u*transfer_gain
    raise ArithmeticError('convex hull')

def segment_geometry(entry):
    key,size,pin,l,r=entry
    check(fingerprint(pin) and 0<=l<r<=size and r-l>=TARGETS+1,'edition')
    left=l+(r-l-(TARGETS+1))//2
    right=left+TARGETS+1
    check(0<=(r-right)-(left-l)<=1,'central window')
    # Target half-open intervals for the 512 reset blocks cover (left,right).
    endpoints=[left+1+j*64 for j in range(513)]
    check(endpoints[-1]==right and len(set(endpoints))==513,'coverage')
    return key,left,right

def per_book(rows):
    """Return exact per-target averages and the original paired batch loss sums."""
    check(len(rows)==5 and all(len(r)==GROUPS for r in rows),'five complete score columns')
    check(all(nonnegative(x) for r in rows for x in r),'nonnegative scores')
    check(all(struct.unpack('>f',struct.pack('>f',x))[0]==x for r in rows[:4] for x in r),
          'four binary32 batch sums')
    sums=[list(map(F,r)) for r in rows]
    means=[sum(r)/TARGETS for r in sums]
    check(all(avg(r)/BATCH==m for r,m in zip(sums,means)),'batch denominator')
    return means,sums

def pair(scores,minus,subtract):
    """Use matching positions. Book means and exact deletes never use rounded reports."""
    book_delta=[]
    groups=[]
    deleted=[]
    details=[]
    for book,(means,batches) in scores.items():
        x=[(a-b)/BATCH for a,b in zip(batches[minus],batches[subtract])]
        d=avg(x)
        check(d==means[minus]-means[subtract],'paired differences')
        leaves=[(d*GROUPS-a)/(GROUPS-1) for a in x]
        check(avg(leaves)==d and len(leaves)==GROUPS,'drop one batch')
        deleted.append([min(leaves),max(leaves)])
        groups.extend(x)
        book_delta.append(d)
        details.append(dict(book=book,delta=d,batch_signs=signs(x),drop_one_batch_bounds=deleted[-1]))
    check(len(book_delta)==3 and avg(book_delta)==avg(groups),'pooled vs equal weight')
    leave_book=[(sum(book_delta)-d)/2 for d in book_delta]
    check(avg(leave_book)==avg(book_delta),'drop one book')
    bounds=list(map(avg,zip(*deleted)))
    distance=radius(book_delta)
    return dict(contrast=[NAMES[minus],NAMES[subtract]],books=details,
        mean=avg(book_delta),mean_ratio=str(avg(book_delta)),book_signs=signs(book_delta),
        batch_signs=signs(groups),drop_book_means_in_id_order=leave_book,
        drop_one_batch_per_book_bounds=bounds,minimum_book_tv_to_zero=distance,
        zero_reachable=distance is not None)

def denominators():
    v=[x-1 for x in SIZES[8:10]]
    t=[x-1 for x in SIZES[10:]]
    ntrain=sum(x-1 for x in SIZES[:8])
    npositions=sum(x-64 for x in SIZES[:8])
    nupdates=STEPS[-1]*BATCH
    def split(xs):
        full=sum(x//64 for x in xs)
        tails=[x%64 for x in xs if x%64]
        return dict(targets=sum(xs),blocks=full+len(tails),batches=(full+7)//8+len(tails),tail_targets=tails)
    return dict(training_chapter_targets=ntrain,training_65B_positions=npositions,
        train_draws_per_arm=400*8,train_target_visits_per_arm=nupdates,
        train_target_visits_four_arms=4*nupdates,validation_each=split(v),validation_checks_per_arm=len(STEPS),
        test_each=split(t),external_books=3,external_targets_per_book=TARGETS,
        blocks_per_book=TARGETS//64,batches_per_book=GROUPS,batch_targets=BATCH,
        unique_target_positions_in_three_fixed_segments=3*TARGETS,paired_batches_per_comparison=3*GROUPS,
        saved_sums=3*GROUPS*5,scored_target_visits_including_bigram=3*TARGETS*5)

def compare_controls(runs,refs):
    check(len(refs)==4,'prior grid')
    output=[]
    for i,(r,o) in enumerate(zip(runs,refs)):
        check([r['name'],r['milli'],r['seed'],r['parameters']]==[o[k] for k in ['name','milli','seed','parameters']],'prior arm')
        check([x[0] for x in o['validation']]==STEPS,'prior steps')
        diffs=[F(a[1])-F(b[1]) for a,b in zip(r['validation'],o['validation'])]
        winner=choose_step(r['validation'])
        output.append(dict(arm=NAMES[i],reference=o['ref'],selected_step=winner[0],
            validation_best=winner[1],same_book_test=r['test'],prior_test=o['test'],
            new_minus_old_test=F(r['test'])-F(o['test']),new_minus_old_validation=diffs,
            same_selection=o['selected']==winner[0],same_starts=r['starts']==o['starts'],
            same_initial=r['initial']==o['initial'],same_final=r['final']==o['final']))
    return output

def audit(data,editions,controls):
    check(data['schema']=='P458-v1' and all(data[k]==h for k,h in PIN.items()),'pre-registered script')
    runs=data['runs']
    books=data['books']
    check(len(runs)<=4 and len(books)<=3 and (not books or len(runs)==4),'observed counts')
    check([e[0] for e in editions]==[12,1342,84],'fixed order')
    if data['stage']!='complete':
        return dict(stage=data['stage'],observed_runs=len(runs),observed_books=len(books),
                    recorded_groups=[[len(v) for v in b['groups']] for b in books],complete_comparison=False)
    check(len(runs)==4 and len(books)==3 and data['removed'] and 'error' not in data,'complete')
    check(data['book']==BOOK and data['pins']==SOURCES,'recorded input identities')
    check([(r['name'],r['milli']) for r in runs]==ARMS,'fixed arms')
    for r in runs:
        check(r['seed']==2931 and r['starts']==STARTS and r['parameters']==
              {'hcsn':25088,'gru':29312}[r['name']],'fixed setup')
        check(fingerprint(r['initial']) and fingerprint(r['final']) and r['initial']!=r['final'],'parameter evidence')
        check(r['selected']==choose_step(r['validation'])[0] and nonnegative(r['test']),'same-book checkpoint')
    for a,b in [(0,2),(1,3)]:
        check(runs[a]['initial']==runs[b]['initial'],'same architecture start')
    check(data['book']==controls['book'] and controls['samples_per_arm']==400*8,'reference book')
    selected=choose_rates(runs)
    recorded=[]
    scores={}
    for b,row in zip(books,editions):
        k,l,r=segment_geometry(row)
        check((b['id'],b['left'],b['right'])==(k,l,r) and fingerprint(b['segment']),'segment')
        check(type(b['overlap']) is int and 0<=b['overlap']<=512,'match count')
        check(b['parameters_after']==[a['final'] for a in runs],'unchanged after this book')
        scores[k]=per_book(b['groups'])
        recorded.append(dict(id=k,start=l,stop=r,segment_sha256=b['segment'],reported_overlap=b['overlap'],
                             means=dict(zip(NAMES,scores[k][0]))))
    across={}
    for j,n in enumerate(NAMES):
        m=avg([r[0][j] for r in scores.values()])
        check(m==sum(sum(s[1][j]) for s in scores.values())/(3*TARGETS),'pooled denominator')
        across[n]=m
    primary={str(i):pair(scores,t+1,t) for i,t in ((3,0),(10,2))}
    secondary=pair(scores,selected[1],selected[0])
    return dict(stage=data['stage'],complete_comparison=True,denominators=denominators(),
        environment={k:data[k] for k in ('python','numpy','torch','threads','cpu')},
        starts=STARTS,prior_distinct_counts=[controls['distinct_starts_per_arm'],controls['distinct_targets_per_arm']],
        arm_order=NAMES[:4],same_book=compare_controls(runs,controls['prior']),
        recorded_parameter_matches_after_books=sum(len(b['parameters_after']) for b in books),
        books=recorded,equal_book_means=across,primary_gru_minus_hcsn=primary,
        validation_choice=[NAMES[i] for i in selected],secondary_gru_minus_hcsn=secondary,
        bigram_minus_network={NAMES[i]:pair(scores,4,i) for i in range(4)})

def main():
    for key,f in [('script','transfer458.py'),('plan','PROTOCOL458.md'),('editions','editions458.json')]:
        check(sha((TRIAL/f).read_bytes())==PIN[key],key)
    controls=(DIR/'controls459.json').read_bytes()
    check(sha(controls)=='06c2b3a0f48424b8ddf87515f33d20cb80ba139ad0d609cc0d683c92f20af709','prior projection')
    check(sha((DIR/'CHECKS459.md').read_bytes())=='47760b1799e0c7eb529b9a976d56255fb496c095dc58ef9cb27891cfe9411720','audit rules')
    payload=(TRIAL/'transfer458.b64').read_bytes()
    check(sha(payload)=='7ca3f05510efa637e2fcfd843a1c7b566530505ffdf81bd6199ebc14d4f0ba00','archived receipt')
    data=json.loads(zlib.decompress(base64.b64decode(payload.strip(),validate=True)))
    result=audit(data,json.loads((TRIAL/'editions458.json').read_bytes()),json.loads(controls))
    result.update(transfer_sha256=sha(payload),controls_sha256=sha(controls))
    if sys.argv[1:]==['--batches']:
        check(result['complete_comparison'],'only complete grids')
        print('book,batch,targets,'+','.join(NAMES))
        for b in data['books']:
            for i,g in enumerate(zip(*b['groups'])):
                print(b['id'],i+1,BATCH,*(float(F(x)/BATCH) for x in g),sep=',')
    else:
        check(len(sys.argv)==1,'optional --batches')
        print(json.dumps(result,default=float,sort_keys=True,indent=2,allow_nan=False))

if __name__=='__main__':
    main()
