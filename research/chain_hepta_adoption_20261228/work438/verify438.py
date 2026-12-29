"""Rebuild fixed training-window addresses and count repeated next-byte targets.

No text, training, service or upstream imports. The small one-word seeding and
PCG64 arithmetic here only target the two frozen simulation schedules.
"""
from collections import Counter
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from struct import pack
from bisect import bisect_right
import base64
import json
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
ARM = [[2911,32,100,50],[2931,32,400,100],[2931,28,400,100],[2931,29,400,100]]
LAGS = [0,16,32,64,128,256]
TAPE = ("1532edd365f1fcd82c00261e42ea650736215a73c0556274b149ddc872778d48",
        "e46b479ca5c6ca43020488ce7f1371985ab09ea4c56916fa8650f84b890817e1")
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

def probe(m):
    # m[j][t-1] counts target byte offset t, as distinct from model input t-1.
    prefixes=[exposure(x[512:576]) for x in m[:2]]
    future=m[0][576:848] # input bytes 576..847 predict offsets 577..848
    slices=[future[i:i+16] for i in LAGS]
    need(len(future)==272 and sum(map(len,slices))==96,'probe ranges')
    return dict(prefix_as_inputs=prefixes,future_as_targets=exposure(future),
                individual_targets=[dict(lag=i,**exposure(x)) for i,x in zip(LAGS,slices)],
                combined_targets=exposure(b''.join(slices)))

def overlap(a,b):
    A,B=set(a),set(b)
    return dict(only_pilot=len(A-B),both=len(A&B),only_main=len(B-A),union=len(A|B))

def location_digest(positions):
    """Independent per-window commitment includes row coordinates and step/lane."""
    h=sha256()
    h.update(b"PG11-position-v1\0"+bytes.fromhex(BODY))
    for i,p in enumerate(positions):
        for chapter,n in enumerate(LENGTHS[:8],1):
            if p<n-WIDTH:
                h.update(pack(">IBBII",i//BATCH+1,i%BATCH,chapter,p,WIDTH))
                break
            p-=n-WIDTH
        else:
            raise ValueError("chapter crossing")
    return h.hexdigest()

def expected_probes(x,m):
    item=probe(m)
    item['whole_prefixes_as_64_input_windows']=[x.count(v) for v in [512,LENGTHS[0]-WIDTH+512]]
    for row in item["individual_targets"]:
        # Chapter I, interval [577+lag,593+lag) in zero-based target offsets.
        start=576+row["lag"]
        row["windows_covering_whole_suffix"]=sum(p<=start and start+16<=p+WIDTH for p in x)
        need(row["windows_covering_whole_suffix"]<=row["min_visits"],"contiguous exposure")
    item["full_native_context_could_fit_training_window"]=(64+1<=WIDTH)
    return item

def replay(s,original=None):
    book=s["book"]
    need(book["original_sha256"]==BODY and book["original_bytes"]==174311,"edition")
    need(book["splits"]==dict(train=list(range(1,9)),validation=[9,10],test=[11,12]),"split")
    prev=1532
    for j,(item,n) in enumerate(zip(book["chapters"],LENGTHS),1):
        need(item["chapter"]==j and item["bytes"]==n and item["offset"]==prev and item["end"]==prev+n,"chapters")
        prev+=n
    need(prev==155392 and len(book["chapters"])==12,"footer")
    control=s["control"]
    need(control["receipt"]==RAW and len(control["arms"])==4,"control")
    if original:
        raw=original.read_bytes()
        need(sha(raw)==RAW,"original Colab record")
        q=json.loads(zlib.decompress(base64.b64decode(raw,validate=True)))
        need(q['phase']=='complete' and q["source"]==BODY and q["chapters"]==[e["sha256"] for e in book["chapters"]],"edition and completion")
        need([{k:r[k] for k in ('spec','starts','visits','selected')} for r in q["runs"]]==control['arms'],"direct receipt")
    need(s["literal_shared_stream_flag_line"]==54,"historical streams flag")
    for tag,step,seed,every,n in [('pilot',100,2911,50,6),('memory',400,2931,100,12)]:
        row=s[tag]
        need([row[k] for k in ('steps','seed','batch','length','eval_every','logged_updates_with_scores','lr')]
             ==[step,seed,BATCH,WIDTH,every,n,.003],"historical settings")
        need(row['reported_updates']==[step*BATCH*WIDTH]*3 and row['selected']==[step]*3,"historical selected")
        need(set(row["training_record_fields"]+row["log_keys"]).isdisjoint({'starts','visits','windows','offsets','tape'}),"available fields")
    streams=[]
    arms=[]
    support_sets=[]
    for i,(spec,row) in enumerate(zip(ARM,control["arms"])):
        seed,w,steps,every=spec
        need(row["spec"]==spec and row["selected"]==steps,"declared arms")
        x=schedule(seed,steps)
        r,m=support(x)
        need(r["starts"]==TAPE[bool(i)]==row["starts"] and
             r["visit_histogram"]==row["visits"] and r['visits']==steps*BATCH*WIDTH,
             "actual exposure for each GRU arm")
        arms.append(dict(spec=spec,starts=r['starts'],location_digest=location_digest(x),
                         target_updates=r["visits"],unique_targets=r["seen"],reported_visits_match=True))
        if i<2:
            groups=[]
            for j in range(every,steps+1,every):
                sl=x[:BATCH*j]
                c,_=support(sl)
                groups.append(dict(step=j,starts=tape(sl),seen=c["seen"],updates=c["visits"]))
            r.update(seed=seed,selected_prefixes=groups)
            streams.append((x,r))
            support_sets.append([j for j,val in enumerate(b''.join(m)) if val])
            if i==1:
                pr=expected_probes(x,m)
        else:
            need(x==streams[1][0],"same 400-step windows")
    targets=overlap(*support_sets)
    windows=overlap(*[x for x,r in streams])
    need(targets["union"]<=104061,"support union")
    return dict(legal_start_addresses=sum(n-WIDTH for n in LENGTHS[:8]),
                split_targets=[sum(LENGTHS[j-1]-1 for j in book["splits"][k]) for k in ('train','validation','test')],
                gru_observed=arms,unique_position_streams=2,pilot=streams[0][1],main=streams[1][1],
                overlaps=dict(targets=targets,starts=windows),
                historical_hcsn_starts_proven=False,probe_if_2931_stream=pr,
                source_counts=dict(pilot=len(s['python_pilot']),memory=len(s['python_memory']),shared=len(s['python_shared'])))

def main(original=None):
    raw=(HERE/"origins438.json").read_bytes()
    need(sha(raw)=="514e2fd1b61620b640016f49dfe7b77c00c9189cb9a8253d1c44dcf72cb06b9d","fixed source projection")
    return replay(json.loads(raw),original)

if __name__=="__main__":
    print(json.dumps(main(*(Path(x) for x in sys.argv[1:])),sort_keys=True,indent=2))
