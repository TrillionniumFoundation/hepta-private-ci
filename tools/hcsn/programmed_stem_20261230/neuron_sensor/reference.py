"""Numerical checks independent of the Rust driver. No labels are used here."""
from pathlib import Path
import math,struct,json
import reader as H
import sensor as S
from calendar_form.contract import canonical,require
from neuron_consumer import qvi as QV

Q=1<<24


def bit_word(code):
    return sum((int(v>0)<<i) for i,v in enumerate(code))


def reference(previous,current):
    mean=[]
    end=[]
    for j in range(4):
        low=high=(-.25,QV.deposit(-.25),[0.]*8,0.)
        trace=[]
        for phase in (previous,current):
            for k in range(12):
                x=phase[j]/1000 if phase is not None else 0.
                high=QV.evolve(high,30*(low[0]+.25))
                low=QV.evolve(low,2*x+.02*QV.sign(k,0))
                trace.append(5*(high[0]+.25))
        high=QV.evolve(high,30*(low[0]+.25))
        trace.append(5*(high[0]+.25))
        mean.append(math.fsum(trace)/25)
        end.append(trace[-1])
    projected=[math.trunc((4*QV.quant(b)-9*QV.quant(a))/2) for a,b in zip(mean,end)]
    return mean+end,projected*8+[0]


def drive(values):
    require(len(values)==33 and values[32]==0 and values[:32]==values[:4]*8)
    q12=[(v+2048)//4096 for v in values]
    hidden=[max(-4096,min(4096,v*48)) for v in q12[:4]]
    y=[4096*(sum(v*QV.sign(k,j) for j,v in enumerate(hidden))-3*4096) for k in range(10)]
    return q12,hidden,y


def positive(y):
    values=[i for i,z in enumerate(y) if z>0]
    return values[0] if len(values)==1 else -1


def eligible(pair):
    symbol,loss=pair
    return symbol if loss<=268 and 0<=symbol<9 else -1


def check_window(record):
    require(record['ticks']==record['commits']==record['generic_denials']==2050)
    require(record['authority']=='DENY_ALL' and record['external_actions']==record['resource_failures']==0)
    require([v['n'] for v in record['window']]==[2046,2047,2048,2049,2050])
    decisions=[]
    open_ticks=[]
    last=None
    for event in record['window']:
        n=event['n']
        features,q24=reference(event['previous'],event['current'])
        floats=[struct.unpack('>d',v.to_bytes(8,'big'))[0] for v in event['features_f64_bits']]
        require(len(floats)==8 and max(abs(a-b) for a,b in zip(features,floats))<1e-11)
        combined=event['input_q24']
        require(len(combined)==66 and combined[33:]==q24)
        if last is not None:
            require(event['before']==last['after'])
            if n==2050:
                require(event['previous'] is None and combined[:33]==[0]*33)
            else:
                require(event['previous']==last['current'] and combined[:33]==last['input_q24'][33:])
        q12,hidden,y=drive(q24)
        require(y==event['drive_q24'] and q12==event['current_q12'] and hidden==event['hidden_q12'])
        prediction=drive(combined[:33])[2]
        require(prediction==event['prediction_q24'])
        error=max(abs(v-w) for v,w in zip(y,prediction))
        require(event['error']==error and max(map(abs,y))>=2*Q)
        ood=error*1_000_000//(16*Q) if n in (2048,2049) else 1_000_000
        require(event['ood']==ood and event['confidence']==1_000_000-ood and event['abstain']==bool(ood))
        out=positive(y)
        spikes=[v if v>0 else 0 for v in y]
        require(spikes==event['spikes_q24'] and event['active']==[j for j,v in enumerate(spikes) if v>0])
        selected=out if not ood and 0<=out<9 else 9
        require(event['selected']==selected)
        if not ood:
            open_ticks.append([n,out])
        if selected<9:
            decisions.append([n,selected])
        last=event
    require(record['readouts']==open_ticks and record['role']==decisions)
    require(record['abstentions']==2050-len(open_ticks))


def verify_source(home,inputs,source,j):
    stream=json.loads((inputs/f'{source}_{j}.json').read_bytes())
    bulk=json.loads((inputs/(source+'_bulk.json')).read_bytes())
    check_window(stream)
    rows=S.features(source,home)
    listing,unique=S.streams(source,rows)
    require(unique==bulk['unique'] and S.h(canonical(listing))==bulk['order'])
    items=listing[j]
    host=S.observe(source,rows[items[256]],True)
    require(host[-1][1]==tuple(stream['window'][3]['current']))
    require(all(tuple(e['current'])==host[e['n']-2042][1] for e in stream['window'][:4]))
    require(tuple(stream['window'][4]['current'])==S.observe(source,rows[items[257]])[0])
    # Rebuild the prefix manifest. The first frame is a cold, complete reading.
    z=S.observe(source,rows[items[0]])[-1]
    start=drive(reference(None,z)[1])[2]
    ledger=[[positive(start),max(abs(v+3*Q) for v in start),9]]
    for i in items[1:-1]:
        for word,error in bulk['outputs'][i]:
            n=len(ledger)+1
            candidate=eligible([word,error]) if n in (2048,2049) else -1
            ledger.append([word,error,9 if candidate<0 else candidate])
    ledger.append([*bulk['outputs'][items[-1]][0],9])
    require(len(ledger)==2050 and S.h(canonical(ledger))==stream['evidence'])
    return dict(stream=stream,row=items[256],row_sha256=S.h(rows[items[256]]),
                stream_ids_sha256=S.h(canonical(items)),last_frame_next_row=items[257],
                host_scores=[dist for dist,_ in host],codes=[vec for _,vec in host])
