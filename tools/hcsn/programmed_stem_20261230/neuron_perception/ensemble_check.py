"""Unweighted counting reference. Exact integer stencil algebra, no Rust core or labels."""
from pathlib import Path
from functools import lru_cache
import json,struct,argparse
import pipeline as P
import encoder as E
from calendar_form.contract import canonical,require,envelope
import reference as R
import score as OLD_SCORE
S=E.S
ROOT=E.ROOT
Q=1<<24


@lru_cache(None)
def templates():
    # Reconstruct each spatial operator directly, independent of the packed matrices.
    banks=[]
    for group in S.bank(S.OPT):
        out=[]
        for t in group:
            fields=[]
            for i,p in enumerate(t):
                adj=0
                for j,b in enumerate(t):
                    if abs(j//8-i//8)+abs(j%8-i%8)==1:
                        adj+=b
                block=i//16*16+i%8//2*2
                square=t[block]+t[block+1]+t[block+8]+t[block+9]
                fields.append((i,p,5*p+adj,5*p-adj,square))
            out.append([[fields[i] for i in ids] for ids in S.order(S.OPT)])
        banks.append(out)
    return banks


def reference(row,detail=False):
    result=[[[-10**9]*10 for _ in range(4)] for _ in range(8)]
    for k,bank in enumerate(templates()):
        for sequence in bank:
            a=b=c=d=0
            for h,group in enumerate(sequence):
                for i,p,v,w,u in group:
                    g=2*row[i]-p
                    a+=g*p
                    b+=g*v
                    c+=g*w
                    d+=g*u
                dst=result[h]
                if a>dst[0][k]:dst[0][k]=a
                if b>dst[1][k]:dst[1][k]=b
                if c>dst[2][k]:dst[2][k]=c
                if d>dst[3][k]:dst[3][k]=d
    votes=[]
    for block in result:
        a=[1<<vec.index(max(vec)) for vec in block]
        unanimous=a[0] if len(set(a))==1 else 0
        majority=next((j for j in a if a.count(j)>=3),0)
        code=unanimous.bit_length()-1 if unanimous else 15
        channels=[950 if (code>>i)&1 else -950 for i in range(4)]
        votes.append([a,unanimous,majority,channels])
    return (votes,result) if detail else votes


def pixel_digest(frame):
    values=[v*Q//16 for v in frame[:64]]+[frame[64]*Q//8,frame[65]*Q]
    return S.h(b'hepta.neuron.input-features.q24.v1'+struct.pack('>Q66q',len(values),*values))


def validate_stream(stream,ids,rows,panel):
    raw=P.payload(rows,ids)
    require(stream['bound_pixels']==S.h(raw))
    R.check_window(stream)
    rows_of_votes=[[panel[ids[0]][7]]]+[panel[i] for i in ids[1:-1]]+[[panel[ids[-1]][0]]]
    evidence=[]
    history=[]
    for step in rows_of_votes:
        previous=[-3*Q]*10
        for votes in step:
            n=len(evidence)+1
            winner=votes[1].bit_length()-1
            word=15 if winner<0 else winner
            drive=[(1-2*(word^j).bit_count())*Q for j in range(10)]
            error=max(abs(v-z) for v,z in zip(drive,previous,strict=True))
            selected=winner if n in (2048,2049) and error<=268 and 0<=winner<9 else 9
            evidence.append([winner,error,selected])
            history.append(votes[:3])
            previous=drive
    require(len(history)==2050 and S.h(canonical(history))==stream['arm_log'])
    require(S.h(canonical(evidence))==stream['evidence'])
    for event,op in zip(stream['window'],stream['operators'],strict=True):
        n=event['n']
        frame=raw[(n-1)*66:n*66]
        require(op['pixels_q24_sha256']==pixel_digest(frame))
        phase=frame[64]-1
        require(op['stage']==phase+1 and op['reset']==bool(frame[65]))
        # Zeroing all hidden fields must leave every current and earlier observation unchanged.
        inspected=ids[-2 if n<2050 else -1]
        seq,features=reference(frame[:64],True)
        require(seq[:phase+1]==panel[inspected][:phase+1])
        vote=seq[phase]
        require(vote[3]==event['current'])
        require(op['network']==dict(arms=vote[0],unanimous=vote[1],majority=vote[2],
            channel=vote[3],pooled=features[phase]))
    return ids[-2]

def classify(stack,i):
    arms,full,many,_=stack[i]
    words=[m.bit_length()-1 for m in arms]
    now=full.bit_length()-1
    majority=many.bit_length()-1
    old=stack[i-1][0][0].bit_length()-1
    stable=stack[i-1][1].bit_length()-1
    direct=words[0] if words[0]==old and old<9 else -1
    if now<0:
        reason='current_conflict'
    elif stable<0:
        reason='prior_conflict'
    elif now!=stable:
        reason='change'
    elif now==9:
        reason='reserved'
    else:
        reason='answered'
    strict=now if reason=='answered' else -1
    # Distinguish biological signal gating from representability in the formal role.
    require(strict<0 or strict==direct)
    first=stack[i-1][2].bit_length()-1
    majority_gate=majority if 0<=majority<9 and majority==first else -1
    return dict(zip(E.MODES,words,strict=True),unanimous=now,majority=majority,
        old_gate=direct,new_gate=strict,majority_gate=majority_gate,zero=-1),reason


def metrics(items):
    groups={}
    for key in items[0]['votes']:
        pairs=[(x['truth'],x['votes'][key]) for x in items]
        correct=sum(t==v for t,v in pairs)
        refusals=sum(v<0 for _,v in pairs)
        groups[key]=dict(correct=correct,error=len(items)-correct-refusals,refused=refusals)
    causes={}
    for reason in ('current_conflict','prior_conflict','change','reserved','answered'):
        block=[x for x in items if x['reason']==reason]
        totals=[]
        for x in block:
            direct=x['votes']['old_gate']
            totals.append('old_correct' if x['truth']==direct else 'old_refused' if direct<0 else 'old_error')
        causes[reason]={k:totals.count(k) for k in ('old_correct','old_refused','old_error')}
        causes[reason]['n']=len(block)
    shift={}
    for a,b in (('identity','unanimous'),('identity','majority'),('old_gate','new_gate'),('old_gate','majority_gate')):
        event={}
        for x in items:
            values=[]
            for name in (a,b):
                proposal=x['votes'][name]
                values.append('correct' if proposal==x['truth'] else 'refused' if proposal<0 else 'error')
            k='_to_'.join(values)
            event[k]=event.get(k,0)+1
        shift[a+'_to_'+b]=event
    return dict(n=len(items),methods=groups,first_blocker=causes,transitions=shift)


def verify(home,write=False):
    lock=E.lock()
    raw=(ROOT/'PREDICTIONS.json').read_bytes()
    pred=json.loads(raw)
    require(pred['lock']==lock and pred['external_actions']==0 and pred['authority']=='DENY_ALL')
    require(pred['bundle']==S.h(E.weights()[0]))
    rows=S.features(S.OPT,home)
    expected=S.h(b''.join(P.prefixes(row) for row in rows))
    require(expected==pred['all_inputs'])
    panel=[reference(row) for row in rows]
    bulk={k:pred[k] for k in ('weights','bundle','storage')}
    bulk['data']=sum(panel,[])
    require(S.h(canonical(bulk))==pred['all_prefixes'])
    print('all 14376 raw prefixes and 57504 operator decisions reconciled',flush=True)
    streams=pred['streams']
    require(len({s['binding'] for s in streams})==6)
    require(all(s['weights']==pred['weights'] for s in streams))
    indices=[]
    for stream,ids in zip(streams,P.order(rows),strict=True):
        indices.append(validate_stream(stream,ids,rows,panel))
    require(len(indices)==6 and indices[3]==934)
    # Check the old selection only after predicting and verifying all six independent logs.
    original=json.loads((E.OLD/'WINDOW.json').read_bytes())['cases'][3:]
    extension=json.loads((E.OLD/'CONTINUATION_RESULT.json').read_bytes())['cases'][3:]
    require([c['row'] for c in original+extension]==indices)
    decisions=[[(classify(v,i)) for i in (6,7)] for v in panel]
    for row,stream in zip(indices,streams,strict=True):
        for (votes,_),event in zip(decisions[row],stream['window'][2:4],strict=True):
            selected=event['selected']
            require(votes['new_gate']==(selected if selected<9 else -1))
    labels=OLD_SCORE.labels(S.OPT,home)
    details=[]
    summary={}
    for k,name in enumerate(('seventh','complete')):
        tests=[dict(truth=label,votes=pair[k][0],reason=pair[k][1]) for label,pair in zip(labels,decisions,strict=True)]
        formal=[tests[row] for row in indices]
        summary[name]=dict(numerical=metrics(tests),formal=metrics(formal))
        details.append(formal)
    held=summary['complete']['numerical']['methods']
    require(held['identity']==dict(correct=1124,error=673,refused=0))
    require(held['old_gate']==dict(correct=1049,error=376,refused=372))
    descriptions=[dict(line=i+1,source='optdigits',row_sha256=S.h(rows[i]),seventh=details[0][j],
                       complete=details[1][j],readouts=streams[j]['readouts'],role=streams[j]['role'])
                  for j,i in enumerate(indices)]
    totals=dict(ticks=sum(s['ticks'] for s in streams),commits=sum(s['commits'] for s in streams),
        accepted_with_activation=sum(w>=0 for s in streams for _,w in s['readouts']),
        accepted_no_activation=sum(w<0 for s in streams for _,w in s['readouts']),
        role_answers=sum(len(s['role']) for s in streams))
    doc=envelope(lock=lock,external_actions=0,proof=S.h(raw),program=S.h(Path(__file__).read_bytes()),
                 formal=descriptions,results=summary,physical=totals)
    E.prior.save('RESULTS',doc,write,ROOT)
    print(totals)
    print(held)
    for d in descriptions:
        print(d['line'],d['complete']['truth'],d['complete']['votes'],d['readouts'],d['role'])
    return doc


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--data',type=Path,required=True)
    verify(args.parse_args().data)
