"""Rebuild fixed training-window addresses and count repeated next-byte targets.

No text, training, service or upstream imports. The small one-word seeding and
PCG64 arithmetic here only target the fixed simulation schedules.
"""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from struct import pack
from bisect import bisect_right
import base64
import json
import math
import statistics
from struct import unpack
import sys
import zlib

HERE = Path(__file__).resolve().parent
MASK32 = (1 << 32) - 1
MASK64 = (1 << 64) - 1
MASK128 = (1 << 128) - 1
MULT = 47026247687942121848144207491837523525
LENGTHS = (12001,11546,9876,14643,12885,14754,13865,14499,13728,12423,11170,12470)
WIDTH = 64
BATCH = 8

BODY = "01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"
RAW = "dce5cda807cf03b970d650bf5c64b75a40e2fa6915bfcb8c87191e7ab5762491"

def need(value, name):
    if not value:
        raise ValueError(name)

def sha(data):
    return sha256(data).hexdigest()

def scramble(x):
    x &= MASK32
    return x ^ (x >> 16)

def init(seed):
    """Generate four uint64 words from one nonnegative uint32 seed."""
    need(0 <= seed <= MASK32, 'single-word seed')
    counter = 0x43b0d7e5
    def push(x):
        nonlocal counter
        x ^= counter
        counter = (counter * 0x931e8875) & MASK32
        return scramble(x * counter)
    pool = [push(x) for x in (seed,0,0,0)]
    for j in range(4):
        for k in range(4):
            if k != j:
                pool[k] = scramble(0xca01f9dd*pool[k] - 0x4973f715*push(pool[j]))
    counter = 0x8b51f9dd
    words = []
    for x in pool*2:
        x ^= counter
        counter = (counter*0x58f38ded) & MASK32
        words.append(scramble(x*counter))
    a,b,c,d = [x+(y<<32) for x,y in zip(words[::2],words[1::2])]
    inc = (((c<<64 | d)<<1)+1) & MASK128
    return ((inc+(a<<64 | b))*MULT+inc) & MASK128, inc

def draws(seed, bound):
    """PCG64 XSL-RR followed by bounded uint32 multiply-high sampling."""
    need(1 < bound < 1<<32,'sample space')
    state,inc = init(seed+100000)
    threshold = (1 << 32) % bound
    while True:
        state = (state * MULT + inc) & MASK128
        x = (state ^ (state >> 64)) & MASK64
        rot = state >> 122
        w = ((x >> rot) | (x << ((-rot) % 64))) & MASK64
        for source in (w & MASK32, w >> 32):
            y = source * bound
            if (y & MASK32) >= threshold:
                yield y >> 32

def schedule(seed,steps):
    rng = draws(seed,sum(n-WIDTH for n in LENGTHS[:8]))
    return [next(rng) for _ in range(steps*BATCH)]

def tape(values):
    return sha(b''.join(pack('>I',v) for v in values))

def exposure(marks):
    return dict(n=len(marks),seen=sum(bool(k) for k in marks),visits=sum(marks),
                max_visits=max(marks),min_visits=min(marks))

def histogram(marks):
    c = Counter(marks)
    return [c[i] for i in range(max(c)+1)]

def support(positions):
    """Address x predicts bytes [x+1, x+64]. Use both a sweep and direct slices."""
    ends = list(accumulate(n-WIDTH for n in LENGTHS[:8]))
    changes = [[0]*n for n in LENGTHS[:8]]
    direct = [bytearray(n-1) for n in LENGTHS[:8]]
    counts = [0]*8
    for pos in positions:
        need(0 <= pos < ends[-1],"valid address")
        k=bisect_right(ends,pos)
        off=pos-(ends[k-1] if k else 0)
        counts[k]+=1
        changes[k][off]+=1
        changes[k][off+WIDTH]-=1
        # Independent chapter location via successive subtraction.
        v=pos
        for j,n in enumerate(LENGTHS[:8]):
            if v < n-WIDTH:
                for x in range(v,v+WIDTH):
                    direct[j][x]+=1
                break
            v-=n-WIDTH
    for k,(a,b) in enumerate(zip(changes,direct)):
        need(list(accumulate(a))==list(b)+[0] and sum(b)==counts[k]*WIDTH,"coordinate accounting")
    full=b''.join(direct)
    hist=histogram(full)
    out=dict(n_windows=len(positions),distinct_windows=len(set(positions)),starts=tape(positions),
             visit_histogram=hist,per_chapter=[dict(chapter=i+1,windows=n,**exposure(m))
                                       for i,(m,n) in enumerate(zip(direct,counts))],
             target_occurrences_after_first=sum(full)-(len(full)-hist[0]),
             at_least_two=len(full)-hist[0]-hist[1],**exposure(full))
    return out,direct


# Fixed inputs. No trainer is imported.
PRECISION=1e-5
DIGEST="7df95f8aada0988ad28e6c2dcc49e7609f8952bfa241b7c13cfbf18f96a3ef9b"
LOCKED=[[seed,32,400,100,milli] for seed in (2931,2932,2933) for milli in (3,10)]+[[2931,32,1200,100,3]]
H="49becff9d976743eae1087be2d881ec387abe1fd6e64c74bbb8322eb76bd5511"
PLAN="cef80bace53c4b2e327205b7a523d8695fece5a60e078a38eb93a8f49a2427c8"
CODE="37a5bf511785b1140156e46fe7ee0ed22daee31bd383364bba10e2941047bda5"

def checked(path,expected):
    raw=path.read_bytes()
    need(sha(raw)==expected,path.name)
    return raw

def receipt(raw):
    return json.loads(zlib.decompress(base64.b64decode(raw,validate=True)))

def valid_hash(d):
    return len(d)==64 and bytes.fromhex(d).hex()==d

def first_validation_minimum(history):
    need(len(history)>0 and all(math.isfinite(x) and x>=0 for _,x in history),'validation')
    return min(history,key=lambda row:(row[1],row[0]))[0]

def ordinal(xs):
    return dict(positive=sum(v>0 for v in xs),zero=sum(v==0 for v in xs),negative=sum(v<0 for v in xs))

def batch_summary(t):
    g=t['groups']
    means=t['means']
    need(len(g)==48 and len(means)==370 and t['n']==23638,'test denominators')
    need(all(math.isfinite(x) and x>=0 and unpack('>f',pack('>f',x))[0]==x for x in g+means),'binary32 sums and means')
    sizes=[64]*368+[33,53]
    need(sum(sizes)==23638 and math.fsum(g)/23638==t['nll'],'batch reduction')
    sums=[v*n for v,n in zip(means,sizes)]
    differences=[abs(g[i]-math.fsum(sums[8*i:8*i+8]))/512 for i in range(46)]
    differences.extend(abs(g[i]/sizes[i]-means[i]) for i in (-2,-1))
    need(max(differences)<1e-6,'per-target mean consistency')
    # Complete blocks are ordered first, then the two partial tails.
    # Group 21 (zero-based) includes six blocks of XI and two of XII.
    before=math.fsum(g[:21]+[g[-2]])
    after=math.fsum(g[22:46]+[g[-1]])
    n_by_chapter=[11169,12469]
    intervals=[[k/n,(k+g[21])/n] for k,n in zip((before,after),n_by_chapter)]
    per_chapter=[math.fsum(sums[:174]+[sums[-2]])/11169, math.fsum(sums[174:368]+[sums[-1]])/12469]
    need(all(l<=x<=r for (l,r),x in zip(intervals,per_chapter)),'chapter recovery')
    top=max(means)
    risk=top+math.log(math.fsum(math.exp(2*(m-top)) for m in means)/370)/2
    return dict(nll=t['nll'],targets=t['n'],complete_nll=math.fsum(g[:46])/23552,
                tails_nll=math.fsum(g[-2:])/86,chapter_nll_from_block_means=per_chapter,
                chapter_intervals_on_batch_totals=intervals,max_group_mean_discrepancy=max(differences),
                equal_block_mean=statistics.fmean(means),equal_block_risk_beta2=risk,
                bits_per_target=t['nll']/math.log(2))

def training(r,base):
    seed,width,steps,period,lr=r['spec']
    need(r['parameters']==12*width*width+524*width+256==29312,'parameter count')
    need([a for a,_ in r['validation']]==list(range(0,steps+1,period)),'all evaluation ticks')
    picked=first_validation_minimum(r['validation'])
    need(picked==r['selected'] and r['prefix']!=r['fingerprint'],'selected snapshot')
    need(all(valid_hash(r[k])for k in ('prefix','fingerprint','starts')),'fingerprints')
    a=schedule(seed,steps)
    exposure_summary,_=support(a)
    need(r['starts']==exposure_summary['starts'] and r['visits']==exposure_summary['visit_histogram'],'PCG64 trajectory')
    need(sum(r['visits'])==104061 and sum(j*n for j,n in enumerate(r['visits']))==512*steps,'training updates')
    marker=r['through400']
    need(marker[1]==tape(a[:3200]) and marker[2]==dict(r['validation'])[400],'400-step marker')
    if picked==400:
        need(r['fingerprint']==marker[0],'snapshot through 400')
    need(math.isfinite(r['seconds']) and r['seconds']>0,'elapsed')
    score=batch_summary(r['test'])
    return dict(seed=seed,lr=lr/1000,steps=steps,parameters=r['parameters'],selected=picked,
                validation=r['validation'],seconds=r['seconds'],observations=exposure_summary['visits'],
                distinct_windows=exposure_summary['distinct_windows'],different_targets=exposure_summary['seen'],
                repeated=exposure_summary['target_occurrences_after_first'],starts=r['starts'],
                nll_minus_bigram=score['nll']-base,score=score)

def independent_chapter_bounds(x,y):
    # Groups 0..20 lie in XI; 22..45 lie in XII. A single cross-group
    # (21) is split, with unknown nonnegative allocations for the two arms.
    def outward(v,is_upper):
        z=float(v)
        if (F(z)<v if is_upper else F(z)>v):
            return math.nextafter(z,math.inf if is_upper else -math.inf)
        return z
    out=[]
    for indices,n in [(list(range(21))+[46],11169),(list(range(22,46))+[47],12469)]:
        core=sum(F(x[j])-F(y[j]) for j in indices)
        out.append([outward((core-F(y[21]))/n,False),outward((core+F(x[21]))/n,True)])
    return out

def delta(a,b,ar,br):
    left,right=a['score'],b['score']
    ma,mb=ar['test']['means'],br['test']['means']
    g=[x-y for x,y in zip(ar['test']['groups'],br['test']['groups'])]
    diff=[x-y for x,y in zip(ma,mb)]
    chap=[x-y for x,y in zip(left["chapter_nll_from_block_means"],right["chapter_nll_from_block_means"])]
    # All recorded loss totals are nonnegative. Independently let the whole
    # cross-chapter group belong to one chapter for each arm to get an envelope.
    limits=independent_chapter_bounds(ar['test']['groups'],br['test']['groups'])
    return dict(overall=left['nll']-right['nll'],full_blocks=left['complete_nll']-right['complete_nll'],
                tails=left['tails_nll']-right['tails_nll'],full_block_signs=ordinal(diff[:368]),
                tail_signs=ordinal(diff[-2:]),batch_signs=ordinal(g),equal_block_mean=statistics.fmean(diff),
                equal_block_risk_beta2=left['equal_block_risk_beta2']-right['equal_block_risk_beta2'],
                chapter_deltas_from_block_means=chap,chapter_batch_envelopes=limits)

def reproduce(anchor,prior):
    checks={k:anchor[k]==prior[k] for k in ('parameters','selected','prefix','fingerprint','starts','visits','validation')}
    checks['first_four_spec_fields']=anchor['spec'][:4]==prior['spec']
    dy=[x[1]-y[1] for x,y in zip(anchor['validation'],prior['validation'])]
    z=anchor['test']
    t=prior['test']
    batch_summary(t)
    need(checks['first_four_spec_fields'] and all(x[0]==y[0] for x,y in zip(anchor['validation'],prior['validation'])) and
         len(dy)==len(prior['validation'])==5,'paired source trial')
    err=abs(z['nll']-t['nll'])
    records=dict(equal_fields=checks,test_error=err,validation_differences=dy,
                 plan_passed=err<=PRECISION and all(checks[k]for k in ('parameters','starts','selected')),
                 prior_seconds=prior['seconds'],repeat_seconds=anchor['seconds'])
    for k in ('groups','means'):
        diffs=[abs(u-v)for u,v in zip(z[k],t[k])]
        records[k]=dict(count=len(diffs),exact=sum(x==0 for x in diffs),max_abs=max(diffs))
    return records

def run(data,prior,h):
    for d in (data,prior):
        need(d['phase']=='complete' and d['retrieval']=='official' and d['threads']==2,'complete official observations')
        need([d['source_bytes'],d['source']]==h['book']==[174311,BODY],'book pin')
    need(data['chapters']==prior['chapters'] and len(set(data['chapters']))==12,'chapter pins')
    need(tuple(t[-1]for t in h['chapters'])==LENGTHS and h['split_targets']==dict(train=104061,validation=26149,test=23638),'chapter lengths')
    base=data['bigram']
    need(abs(h['bigram']-base)<1e-10 and abs(prior['bigram']-base)<1e-10,'bigram calibration')
    raw=data['runs']
    need([r['spec'] for r in raw]==LOCKED,'no missing arms')
    rows=[training(r,base)for r in raw]
    baseline,=[u for u in prior['runs'] if u['spec']==[2931,32,400,100]]
    replay=reproduce(raw[0],baseline)
    pairs=[]
    indicators=[]
    for i in (0,2,4):
        old,new=raw[i:i+2]
        need(all(old[k]==new[k] for k in ('prefix','starts','visits')) and old['validation'][0]==new['validation'][0],
             'paired initial weights, windows, starting losses')
        y=delta(rows[i],rows[i+1],old,new)
        indicators.append([a>b for a,b in zip(old['test']['means'][:368],new['test']['means'][:368])])
        pairs.append(dict(seed=rows[i]['seed'],difference=y,
                          validation_deltas=[x[1]-z[1] for x,z in zip(old['validation'],new['validation'])]))
    ds=[p['difference']['overall']for p in pairs]
    votes=Counter(sum(c) for c in zip(*indicators))
    trial_arms=rows[:6]
    v3,v10=[trial_arms[i::2] for i in (0,1)]
    def group(rs):
        return dict(mean_nll=statistics.fmean(r['score']['nll'] for r in rs),
                    median_nll=statistics.median(r['score']['nll'] for r in rs),
                    better_than_bigram=sum(r['nll_minus_bigram']<0 for r in rs),
                    equal_to_bigram=sum(r['nll_minus_bigram']==0 for r in rs))
    anchor,long=raw[0],raw[-1]
    flags=dict(same_initial=anchor['prefix']==long['prefix'],same_through_400_parameters=anchor['through400'][0]==long['through400'][0],
               same_through_400_starts=anchor['through400'][1]==long['through400'][1],
               same_first_5_validation=anchor['validation']==long['validation'][:5])
    long_info=dict(prefix=flags,budget_ratio=rows[-1]['observations']//rows[0]['observations'],
                   selected=long['selected'],earlier_selected=anchor['selected'],
                   distinct_targets_added=rows[-1]['different_targets']-rows[0]['different_targets'],
                   extra_observations=rows[-1]['observations']-rows[0]['observations'],
                   short_minus_long=delta(rows[0],rows[-1],anchor,long))
    default,=[x for x in h['arms'] if x['name']=='default']
    need([default[k] for k in ('seed','parameters','steps','trained_targets')]==[2931,25088,400,204800],'reference arm')
    ref=dict(seed=2931,budget=204800,parameters=25088,selected=default['selected'] if 'selected' in default else min(default['history'],key=lambda v:v[1])[0],
             test_nll=default['test'][0],validation=[[q[0],q[1]]for q in default['history']],
             anchor_gru_minus_hcsn=[rs['score']['nll']-default['test'][0] for rs in rows[:2]],historical_start_digest=False)
    need(len({r['prefix']for r in raw[:6]})==3 and len({r['starts']for r in raw[:6]})==3,'three seeded settings')
    return dict(protocol="P447-v1",inputs=dict(plan=PLAN,script=CODE,P435=RAW,P447=DIGEST,memory=H),
                software={k:data[k]for k in ('python','numpy','torch','threads')},source=data['source'],
                bigram=base,bigram_minus_previous=base-prior['bigram'],reproduction=replay,observations=rows,
                primary=dict(direction='0.003 minus 0.010',pairs=pairs,mean=statistics.fmean(ds),
                             median=statistics.median(ds),lr003=group(v3),lr010=group(v10),
                             full_block_counts_by_number_of_positive_seeds=[votes[i]for i in range(4)]),
                duration=long_info,anchored_descriptive_reference=ref)

def main(raw_path=None):
    parent=HERE.parent
    checked(parent/'work447/TRIAL447.md',PLAN)
    checked(parent/'work447/control447.py',CODE)
    if not raw_path:
        raw_path=parent/'work450b/control447.b64'
        if not raw_path.exists():raw_path=parent/'recap447/control447.b64'
    data=receipt(checked(raw_path,DIGEST))
    prior=receipt(checked(parent/'work437/control435.b64',RAW))
    h=json.loads(checked(parent/'work423/memory423.json',H))
    return run(data,prior,h)

if __name__=='__main__':
    print(json.dumps(main(*(Path(p)for p in sys.argv[1:])),allow_nan=False,sort_keys=True,indent=2))
