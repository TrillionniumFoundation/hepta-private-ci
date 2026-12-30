"""Direct interventions on the event packet across a byte-identical future."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import tone_stem as m
import tone_cases as gen
import numpy as np

SEED=801233
need=m.need
N=m.N


def contrast(a,b):
    return 'same' if a==b else 'up' if a<b else 'down'


def probe(examples=None):
    rng=np.random.default_rng(SEED)
    w=m.Weights()
    h=m.h.CarryAssembly()
    first=[gen.tone(rng,p,7,'aligned') for p in range(8)]
    gap=gen.silence(64,rng,False)
    end=[gen.tone(rng,p,6,'aligned') for p in range(8)]
    # Build packets by observing the first tone and the complete gap.
    states=[]
    for x in first:
        decoded=m.detect(m.read_wave(gen.pcm(np.concatenate((x,gap)))),w)
        c=m.EventCell(h,w)
        for k in decoded:c.feed(k)
        need(c.y==m.ZERO and c.r==w.vote_initial and c.frames==71,'group closure')
        states.append(c.packet)
    need(len(set(states))==8,'distinct memory')
    # Only the scalar crosses this cut. All other state is reset.
    def replay(state,last):
        c=m.EventCell(h,w)
        c.packet=state
        for k in last:c.feed(k)
        value=c.finish()
        return value,m.relations(h,w,value)
    changed=matched=duration=0
    absent=[]
    histories=[]
    events=[]
    suffix_upper=0
    suffixes=set()
    demo={}
    for j,x in enumerate(end):
        last=m.detect(m.read_wave(gen.pcm(x)),w)
        erase,labels=replay(0,last)
        need(not labels and len(m.unpack(erase))==1,'erasure')
        absent.append(erase)
        suffix=gen.pcm(np.concatenate((gap,x)))[44:]
        suffixes.add(suffix)
        conflict=Counter()
        for i,z in enumerate(first):
            full=gen.pcm(np.concatenate((z,gap,x)))
            need(full[44+2*7*N:]==suffix,'identical future')
            a=m.analyze(full,w,h)
            word,pred=replay(states[i],last)
            need(a['packet_q24']==word and a['relations']==pred,'cut')
            histories.append([word,*pred])
            expected=contrast(i,j)
            need(pred==[expected],'relation')
            conflict[expected]+=1
            replacement=m.put(h,w,0,m.token(i,31))
            second,rel=replay(replacement,last)
            need(rel==pred and second!=word and m.unpack(second)[0]==(i,31),'duration-only edit')
            duration+=1
            for donor,state in enumerate(states):
                if donor==i:continue
                modified,result=replay(state,last)
                need(result==[contrast(donor,j)] and m.unpack(modified)[0]==(donor,7)
                     and m.unpack(modified)[1]==(j,6),'pitch edit')
                changed+=int(result!=pred)
                matched+=1
            if i in (1,3,5) and j==3:
                out=m.render(word)
                demo[expected]=dict(packet=word,events=m.unpack(word),
                    source_sha256=sha256(full).hexdigest(),render_sha256=sha256(out).hexdigest())
                events.extend([(expected+'.wav',full),(expected+'_canonical.wav',out)])
        suffix_upper+=max(conflict.values())
    need(suffix_upper==44 and len(suffixes)==8,'group majority')
    if examples is not None:
        examples.mkdir()
        for name,data in events:
            with (examples/name).open('xb') as f:f.write(data)
    return dict(seed=SEED,backend=h.backend,hia_calls=h.calls,input_weights=w.sha256,
        cases=len(histories),same_full_vs_cut=len(histories),erased_unique_futures_without_relation=len(absent),
        observed_donor_states=states,distinct_suffixes=len(suffixes),
        max_correct_suffix_only=suffix_upper,min_first_pitch_bits_for_all_futures=3,
        different_pitch_donor_trials=matched,changed_relations=changed,
        changed_durations_same_relation=duration,examples=demo,
        replay_sha256=sha256(json.dumps(histories,separators=(',',':')).encode()).hexdigest(),
        program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--write-examples',type=Path)
    print(json.dumps(probe(p.parse_args().write_examples),sort_keys=True,indent=1))
