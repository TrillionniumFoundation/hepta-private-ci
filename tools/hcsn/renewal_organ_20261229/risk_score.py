"""Score one transition and separately score continuing autonomous blocks."""
import sys,json
from pathlib import Path
from collections import Counter
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import risk_cases as env
import risk_model as r
import track as t


def verify():
    protocol=(ROOT/'risk_protocol.json').read_bytes()
    if json.loads(protocol)!=json.loads(json.dumps(env.protocol())):raise ValueError('unfrozen inputs')
    return sha256(protocol).hexdigest()


class Stats:
    def __init__(self):
        self.stats=Counter(attempts=0,correct=0,wrong=0,reject=0,shift=0,
                           detected=0,false_alarm=0,complement=0,flips=0,spent=0,
                           writes=0,shared=0,shared_retry=0,shift_retry=0,flips_over_two=0)
        self.parts=Counter()
        self.flags=Counter()
        self.costs=[]

    def add(self,s,child,noise):
        t.need(s.calls<=r.BUDGET and sum(s.spent.values())==s.calls,'accounting')
        st=self.stats
        st['attempts']+=1
        st['flips']+=sum(noise[:s.calls])
        st['flips_over_two']+=sum(noise[:s.calls])>2
        st['spent']+=s.calls
        st['complement']+=sum(r.hidden(s.parent,q[:3]) for q in s.history)
        self.parts.update(s.spent)
        self.flags.update(s.flags)
        self.costs.append(s.calls)
        out=s.mapping()
        base=tuple(t.rows_for(x) for x in s.parent)
        if out is None:
            st['reject']+=1
            t.need(s.memory==base and s.patches==((),()),'rollback')
        else:
            st['correct' if out==child else 'wrong']+=1
            t.need(tuple(map(t.from_rows,s.memory))==out,'roundtrip')
            for i in (0,1):
                expected=sum(a!=b for a,b in zip(out[i],s.parent[i]))
                t.need(expected==len(s.patches[i]),'patch cardinality')
                st['writes']+=expected
        key='shared' if t.compose(*s.parent)==t.compose(*child) else 'shift'
        st[key]+=1
        st['detected']+=key=='shift' and s.status=='shift'
        st['false_alarm']+=key=='shared' and s.status=='shift'
        st[key+'_retry']+=bool(s.flags['retry_b'] or s.flags['retry_both'])

    def output(self):
        c=sorted(self.costs)
        n=len(c)
        return dict(stats=self.stats,parts=self.parts,flags=self.flags,
                   mean=round(sum(c)/n,5),p95=c[(95*n-1)//100],max=c[-1])


def evaluate(percent,reps,engine):
    output={}
    global_scores={a:Stats() for a in r.ARMS}
    live_scores={a:Stats() for a in r.ARMS}
    blocks={a:Counter(perfect=0,interrupted=0,wrong_block=0) for a in r.ARMS}
    traces={}
    for scene in env.SCENES:
        scores={a:Stats() for a in r.ARMS}
        for rep in range(reps):
            live={}
            failed=set()
            for step,old,target,noise in env.stream(scene,rep,percent):
                for arm in r.ARMS:
                    # A one-step comparison on identical, correct parent states.
                    s=env.run(old,target,noise,arm)
                    scores[arm].add(s,target,noise)
                    global_scores[arm].add(s,target,noise)
                    if step==0:live[arm]=tuple(map(t.rows_for,old))
                    if live[arm] is None:continue
                    # Closed loop. Continue even after a silent error, never using
                    # the scoring label to repair the weights or to stop a policy.
                    parent=tuple(map(t.from_rows,live[arm]))
                    state=env.run(parent,target,noise,arm)
                    live_scores[arm].add(state,target,noise)
                    if state.mapping() is None:
                        live[arm]=None
                        continue
                    live[arm]=state.memory
                    if state.mapping()!=target:failed.add(arm)
                    if engine and arm=='cycle' and rep==0:
                        if step==0:
                            traces[scene]=dict(parent=parent,target=target,history=state.history,
                                   output=state.mapping(),status=state.status,patches=state.patches)
                        for e,rows in enumerate(live[arm]):
                            out=tuple(t.route(engine,rows,i) for i in t.ID)
                            t.need(out==state.mapping()[e],'HIA execution')
            for arm in r.ARMS:
                blocks[arm]['interrupted']+=live[arm] is None
                blocks[arm]['wrong_block']+=arm in failed
                blocks[arm]['perfect']+=live[arm] is not None and arm not in failed
        output[scene]={a:s.output() for a,s in scores.items()}
    return dict(by_scene=output,paired={a:s.output() for a,s in global_scores.items()},
                autonomous={a:s.output() for a,s in live_scores.items()},
                blocks=blocks,first_live_transcript=traces)


def main():
    pin=verify()
    engine=t.h.CarryAssembly()
    primary=evaluate(3,env.REPS,engine)
    outside=evaluate(env.OUTSIDE,2,None)
    return dict(protocol=pin,iid3=primary,stress19=outside,
                backend=engine.backend,hia_calls=engine.calls,service_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
