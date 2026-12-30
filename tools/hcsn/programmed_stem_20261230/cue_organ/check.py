"""Desktop replay. No file or device outputs except the caller's requested JSON capture."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from random import Random
from struct import pack, iter_unpack
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
sys.path.insert(0,str(ENGINE))
os.environ['TMPDIR']=tempfile.tempdir=str(HERE)
os.environ['OPENBLAS_NUM_THREADS']=os.environ['OMP_NUM_THREADS']='1'


def require(ok):
    if not ok:
        raise ValueError('cue replay invariant')


pins=json.loads((HERE/'PINS.json').read_bytes())
for path,identity in pins.items():
    require(sha256((ENGINE/path).read_bytes()).hexdigest()==identity)


import numpy as np
import PIL
from digit_form.readout import java,bind,prepare,decide,digest
from emit import render, fingerprint, wave_bytes
from read import Reader,receive,pcm


def source():
    import subprocess
    for attempt in range(3):
        with tempfile.TemporaryDirectory(dir=HERE) as work:
            options='-XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 -Djava.io.tmpdir='+work+' -Duser.home='+work
            os.environ['JAVA_TOOL_OPTIONS']=options
            try:
                panel,votes,stamp=java(Path(work))
                break
            except subprocess.TimeoutExpired:
                if attempt==2:
                    raise
            finally:
                os.environ.pop('JAVA_TOOL_OPTIONS',None)
    registered={}
    used=set()
    triples=bind(panel)
    for ticket,signals in triples:
        registered[ticket]=tuple(map(digest,signals))
    source=[]
    rows=[]
    for pair in triples:
        owner=prepare(pair,'bound')
        reason,d=decide(owner,votes,registered,used)
        _,signals=pair
        row=[votes[m,digest(s)] for m,s in enumerate(signals)]
        rows.append(dict(votes=row,status=reason,output=d))
        if reason=='ok':
            source.append(d)
        else:
            require(reason=='conflict' and d is None)
    require(len(source)==9 and len(set(source))==9 and len(used)==10)
    return source,dict(**stamp,java_source_results=rows,independent_requests=10)


def permute_status(parts,reader,key,digits,seen):
    return receive(parts[::-1],reader,key,digits,seen)


def one(parts,name,func):
    return tuple(c if c.which!=name else c._replace(body=func(c.body)) for c in parts)


def delayed(blob,shift):
    samples=pcm(blob)
    n=8*shift
    return wave_bytes(np.r_[np.zeros(n),samples[:-n]])


def reverse_strokes(blob):
    a=list(iter_unpack('<HHB',blob))
    return b''.join(pack('<HHB',a[i][0],*a[i//8*8+7-i%8][1:]) for i in range(32))


def noisy_strokes(blob,rng):
    out=[]
    for i,(t,x,y) in enumerate(iter_unpack('<HHB',blob)):
        origin=(0,120,280,400)[i//8]
        x=max(origin,min(origin+100,x+rng.randint(-3,3)))
        y=max(0,min(100,y+rng.randint(-3,3)))
        out.append(pack('<HHB',t,x,y))
    return b''.join(out)


def toggle_first_pulse(blob):
    # Flip one BCD bit, preserve all subsequent gaps and the original parity bit.
    stop=blob.index(0,120)
    symbols=blob[stop:]
    width=28 if stop-120==68 else 68
    return (bytes(120)+bytes([192])*width+symbols+bytes(40))[:2880]


def tests(samples,reader):
    rng=Random(12452)
    noise=np.random.default_rng(919)
    def added_noise(blob,scale):
        x=pcm(blob).astype(float)
        x=x+noise.normal(0,scale,len(x))
        return wave_bytes(np.clip(np.rint(x),-32768,32767))
    cases=defaultdict(Counter)
    for i,(key,digits) in enumerate(samples):
        parts=render(key,digits)
        donor,value=samples[(i+1)%len(samples)]
        require(digits!=value and donor!=key)
        other=render(donor,value)
        def observe(title,batch,seen=None):
            outcome=receive(batch,reader,key,digits,set() if seen is None else seen)
            cases[title][outcome]+=1
        for j,c in enumerate(parts):
            foreign=other[j]
            require(c.which==foreign.which and c.body!=foreign.body)
            observe('foreign_handle',parts[:j]+(foreign,)+parts[j+1:])
            observe('foreign_payload',parts[:j]+(foreign._replace(key=key),)+parts[j+1:])
            observe('missing',parts[:j]+parts[j+1:])
            observe('duplicate',parts+(c,))
            observe('empty',parts[:j]+(c._replace(body=b''),)+parts[j+1:])
        observe('entirely_different_time',tuple(c._replace(key=key) for c in other))
        released=set()
        observe('clean',parts,released)
        observe('same_request_twice',parts,released)
        observe('tone_plus_4_ms',one(parts,'tone',lambda b:delayed(b,4)))
        observe('tone_plus_16_ms',one(parts,'tone',lambda b:delayed(b,16)))
        observe('tone_noise_sd_250',one(parts,'tone',lambda b:added_noise(b,250)))
        observe('tone_noise_sd_4000',one(parts,'tone',lambda b:added_noise(b,4000)))
        observe('touch_parity',one(parts,'touch',toggle_first_pulse))
        observe('reverse_stroke_order_within_each_digit',one(parts,'ink',reverse_strokes))
        observe('ink_jitter_3',one(parts,'ink',lambda b:noisy_strokes(b,rng)))
        observe('blank_icon',one(parts,'face',lambda b:bytes(len(b))))
        observe('negate_text',one(parts,'zh',lambda b:'不要'.encode()+b))
        # A swap between equal contents, after rewriting the handle, cannot be observed.
        repeated=render(donor,digits)
        require(all(a.body==b.body for a,b in zip(parts,repeated)))
        observe('same_time_wrong_handle',repeated)
        observe('same_time_reassociated',tuple(c._replace(key=key) for c in repeated))
    return dict(sorted(cases.items()))


def diagnostic(r):
    # A separate renderer-domain test. It does not re-enable the rejected input digit.
    rows=[]
    for d in range(10):
        packet=render(bytes(16),(0,0,0,d),True)
        channel={c.which:c.body for c in packet}
        def last(name,body=None):
            return r.decode(name,channel[name] if body is None else body)[0][-1]
        rows.append(dict(symbol=d,ink=last('ink'),reverse_ink=last('ink',reverse_strokes(channel['ink'])),
                         tone=last('tone'),face=last('face'),touch=last('touch'),speech=last('speech')))
    return rows


def run():
    values,origin=source()
    reader=Reader(ENGINE/'weights/paired.npz')
    primary=Counter()
    oral=Counter()
    seen=set()
    strict_seen=set()
    handles=Random(72552)
    audit=sha256()
    measures=defaultdict(Counter)
    events=[]
    max_tone_error=0
    sample=None
    for digits in product(values,repeat=4):
        # The product order and host ticket seed are fixed independently of class identities.
        key=handles.getrandbits(128).to_bytes(16,'big')
        try:
            parts=render(key,digits,True)
        except ValueError:
            require(10*digits[0]+digits[1]>=24 or digits[2]>=6)
            continue
        events.append((key,digits))
        require(parts[-1].which=='speech')
        core=parts[:-1]
        a=permute_status(core,reader,key,digits,seen)
        b=receive(parts,reader,key,digits,strict_seen,True)
        primary[a]+=1
        oral[b]+=1
        max_tone_error=max(max_tone_error,
            max(abs(t-s) for t,s in zip(reader.decode('tone',core[1].body)[1],(120,760,1600,2240))))
        audit.update(fingerprint(parts))
        for c in parts:
            measures[c.which][len(c.body)]+=1
        if sample is None:
            sample=dict(time=digits,readbacks={c.which:reader.decode(c.which,c.body) for c in parts},
                        sha256={c.which:digest(c.body) for c in parts})
    count=len(events)
    require(len({t for _,t in events})==len({k for k,_ in events})==count)
    require(count==1188 and primary['ok']==len(seen)==count and oral['ok']==len(strict_seen))
    pre=dict(unique_ink=reader.pen_calls,unique_spoken=reader.speech_calls,
             encoder_calls=reader.hia_calls,min_ink_gap_q48=reader.min_gap)
    probes=Random(7702).sample(events,48)
    damage=tests(probes,reader)
    for name,expected in {'foreign_handle':'binding','foreign_payload':'disagree','missing':'shape',
            'duplicate':'shape','same_request_twice':'replay','entirely_different_time':'wrong_time',
            'tone_plus_16_ms':'skew','touch_parity':'decode_touch','clean':'ok'}.items():
        require(set(damage[name])=={expected})
    row=diagnostic(reader)
    bad=0
    for d in [(True,0,0,0),(0,0,0,-1),(0,0,1),(2,4,1,1),(0,1,6,0),(1.,0,0,0)]:
        try:
            render(bytes(16),d)
        except ValueError:
            bad+=1
    require(bad==6)
    return dict(schema='hepta.cue_organ.offline.v1',authority='DENY_ALL',
        device_runs=0,external_actions=0,media_files=0,human_ratings=0,
        numpy=np.__version__,pillow=PIL.__version__,source=origin,
        source_sha256={n:digest((HERE/n).read_bytes()) for n in ['PINS.json','emit.py','read.py','check.py']},
        composition=dict(ordered_with_replacement=len(values)**4,range_refusals=len(values)**4-count,
            simulated_times=count,unreachable_times=1440-count,primary=primary,plus_speech=oral,
            max_tone_start_error_ms=max_tone_error,measurements=pre,
            bytes_per_channel={k:[min(v),max(v)] for k,v in measures.items()},
            total_output_bytes=sum(sum(size*n for size,n in v.items()) for v in measures.values()),
            example=sample,ordered_payload_sha256=audit.hexdigest()),
        challenge_events=len(probes),challenges=damage,synthetic_symbol_controls=row,
        invalid_input_rejections=bad)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
