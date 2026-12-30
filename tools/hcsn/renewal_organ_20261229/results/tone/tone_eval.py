"""Score a fixed, independently generated wave challenge. No labels enter the cell."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import tone_stem as m
import tone_cases as cases

PIN='2b5ea09589b3a72109c53b781f1899ec39eae1a31e34fed8414ec6b5d4ec9167'
WINDOWS=(1,4,8,16,32,64,128)
need=m.need


def candidate(values):
    # Conventional integer memory, implemented independently of the HIA updates.
    events=[]
    active=[]
    blanks=0
    for j in [*values,-1,-1]:
        if j>=0:
            active.append(j)
            blanks=0
        else:
            blanks+=1
        if blanks==2 and active:
            if len(active)>31 or len(events)>=3:
                return None
            k,n=Counter(active).most_common(1)[0]
            if 3*n<2*len(active):
                return None
            events.append((k,len(active)))
            active=[]
    return events or None


def compare_pitch(events):
    if not events or len(events)<2:
        return None
    order=[]
    for (a,_),(b,_) in zip(events,events[1:]):
        order.append('down' if b<a else 'up' if b>a else 'same')
    return tuple(order)


def predict(raw,w,engine):
    got=m.analyze(raw,w,engine)
    values=m.detect(m.read_wave(raw),w)
    memory=candidate(values)
    need(got.get('events')==memory,'ordinary versus HIA event mismatch')
    need(tuple(got.get('relations',()))==(compare_pitch(memory) or ()),'comparison mismatch')
    windows={k:candidate(values[-k:]) for k in WINDOWS}
    windows['memory']=memory
    return got,windows


def ceiling(group):
    return dict(patterns=len(group),conflicting=sum(len(c)>1 for c in group.values()),
                at_most=sum(max(c.values()) for c in group.values()))


def measure(pred,gold):
    n=len(gold)
    correct=sum(v==g for v,g in zip(pred,gold,strict=True))
    emitted=sum(v is not None for v in pred)
    return dict(n=n,correct=correct,abstained=n-emitted,wrong=emitted-correct)


def packet_measure(data,pred):
    exact=0
    labels=[]
    guesses=[]
    ordinary=[]
    rejected=Counter()
    coverage=0
    detected=frames=0
    for (_,truth,_),(got,views) in zip(data,pred,strict=True):
        reference=views['memory'] or []
        ordinary.append(compare_pitch(reference) if len(reference)==len(truth) else None)
        labels.append(compare_pitch(truth))
        g=got.get('events',[])
        v=tuple(got.get('relations',()))
        guesses.append(v if len(g)==len(truth) else None)
        exact+=g==truth
        coverage+=got['accepted']
        rejected[got.get('reason','wrong_event_count' if len(g)!=len(truth) else 'count_ok')]+=1
        frames+=got['frames']
        detected+=got['detected']
    return dict(event_hia=measure(guesses,labels),ordinary_integer=measure(ordinary,labels),
                exact_pitch_and_active_lengths=exact,any_packet=coverage,frames=frames,
                retained_frames=detected,event_status=rejected,calls=sum(g['hia_calls'] for g,_ in pred))


def pairs(data,pred):
    result=packet_measure(data,pred)
    labels=[compare_pitch(y) for _,y,_ in data]
    event=[tuple(g['relations']) if len(g.get('events',[]))==2 else None for g,_ in pred]
    result['classes']=Counter(y[0] for y in labels)
    result['windows']={}
    for n in WINDOWS:
        strict=[]
        fallback=[]
        groups=defaultdict(Counter)
        for (raw,_,_),(_,windows),lbl in zip(data,pred,labels,strict=True):
            c=windows[n]
            value=compare_pitch(c) if c and len(c)==2 else None
            strict.append(value)
            fallback.append(('same',) if c and len(c)==1 else value)
            # Permit a window observer to know the full duration. Exact bytes, no hash grouping.
            groups[(len(raw),raw[44:][-2*m.N*n:])][lbl]+=1
        bound=ceiling(groups)
        row=dict(strict=measure(strict,labels),same_if_single=measure(fallback,labels),
             suffix_bound=bound,history_gain=sum(e==g and v!=g for e,v,g in zip(event,fallback,labels)),
             history_loss=sum(e!=g and v==g for e,v,g in zip(event,fallback,labels)))
        need(max(row['strict']['correct'],row['same_if_single']['correct'])<=bound['at_most'],'suffix limit')
        result['windows'][str(n)]=row
    result['stateless']=result['windows']['1']['same_if_single']
    return result


def main(save_demo=None):
    raw=(ROOT/'protocol.json').read_bytes()
    need(sha256(raw).hexdigest()==PIN,'protocol identity')
    spec=json.loads(raw)
    for path,h in spec['source'].items():
        need(sha256((ROOT/path).read_bytes()).hexdigest()==h,'source identity')
    need(cases.manifest()==spec['suites'],'challenge differs')
    engine=m.h.CarryAssembly()
    w=m.Weights()
    data={name:list(cases.suite(name)) for name in cases.SEEDS}
    # All predictor calls are complete before the scorer reads reference events.
    frozen={name:[predict(item[0],w,engine) for item in table] for name,table in data.items()}
    h_calls=engine.calls
    report=dict(protocol=PIN,scorer=sha256(Path(__file__).read_bytes()).hexdigest(),
       backend=engine.backend,hia_calls=h_calls,suites={},service_actions=0)
    for name,table in data.items():
        pred=frozen[name]
        report['suites'][name]=(packet_measure if name=='triples' else pairs)(table,pred)
    need(sum(r['calls'] for r in report['suites'].values())==h_calls,'call total')
    for name in ('aligned','triples'):
        s=report['suites'][name]
        need(s['exact_pitch_and_active_lengths']==s['event_hia']['n']==s['event_hia']['correct'],
             'theoretical aligned guarantee')
    ids=[i for i,(_,_,gap) in enumerate(data['aligned']) if gap>=64]
    distant=pairs([data['aligned'][i] for i in ids],[frozen['aligned'][i] for i in ids])
    need(distant['windows']['64']['suffix_bound']['at_most']*3==len(ids),'long-gap limit')
    report['aligned_gap_at_least_64']=distant
    # Render each actual decision once, without the original waveform or its timing offsets.
    n=0
    packets=[]
    for predicted in frozen.values():
        for got,_ in predicted:
            if not got['accepted']:
                continue
            word=got['packet_q24']
            blob=m.render(word)
            back=m.analyze(blob,w,engine)
            need(back['accepted'] and back['packet_q24']==word,'render roundtrip')
            packets.append(word)
            n+=1
    report['render']=dict(accepted=n,distinct=len(set(packets)),word_changes=0,hia_calls=engine.calls-h_calls)
    ix=ids[0]
    inbound=data['aligned'][ix][0]
    packet=frozen['aligned'][ix][0]['packet_q24']
    outbound=m.render(packet)
    report['demo']=dict(word=packet,events=m.unpack(packet),
        input_sha256=sha256(inbound).hexdigest(),output_sha256=sha256(outbound).hexdigest())
    if save_demo is not None:
        save_demo.mkdir()
        for name,body in [('input.wav',inbound),('resynth.wav',outbound)]:
            with (save_demo/name).open('xb') as f:f.write(body)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--write-demo',type=Path)
    a=p.parse_args()
    print(json.dumps(main(a.write_demo),indent=1,sort_keys=True))
