"""Run the preregistered selector through independent Qt episodes and frozen Rust projection."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json,sys,os,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_chain as chain
import chooser_gate as gate
import selector_frames as env
from chooser_gate import need
a=chain.a
b=chain.b
world=chain.world
FIXED={'truth':'3d5778cc4bf6e77e26673cf76d229b83d8ff1c9a5701147abd04795842a4081b',
       'bandit':'44eb419f5d79daa15cb23c3d679d0c37c55890cf89a5112872d77cee59c28106'}

def run(kit,binary,mode):
    need(env.digest(mode)==FIXED[mode],'schedule')
    e=a.h.CarryNative()
    bank=b.tones.Weights()
    rng=world.Random(env.SEED+2)
    gen=world.av.np.random.default_rng(env.SEED+3)
    conn=a.sqlite3.connect(':memory:')
    a.configure_db(conn)
    chooser=gate.Selector(env.BASE,mode=mode,seed=6179,engine=a.h.CarryNative())
    active=chain.environment.e.v1.rows_for(env.BASE)
    observations=[]
    log=Counter()
    for n,(truth,flips) in enumerate(env.series(mode)):
        parent=chain.read_weights(e,active)
        need(parent==chooser.parent,'transported parent')
        old=b.pin(active)
        before=chooser.hia_rows()
        arm=chooser.begin()
        panel=a.Panel(n%2,197,conn)
        prefix=[]
        while (q:=chooser.next_query()) is not None:
            k,j=q
            need(before==chooser.hia_rows(),'premature decision edit')
            signal=b.tones.analyze(world.av.audio(gen,[k]),bank,e)
            need(signal['accepted'] and signal['events'][0][0]==k,'audio')
            panel.arrange(a.layout(rng,panel.theme))
            panel.select(rng.randint(1,7),'cue')
            _,xy=a.model.scan(e,panel.image(),True)
            actual=world.av.execute(panel,(j+1,xy[j+1],None),-100*(n+1)-len(prefix),'test_binding')
            need(actual==j+1,'callback')
            observed=bool((truth[k]==actual-1)^(len(prefix)+1==flips[arm]))
            chooser.observe(observed)
            prefix.append([k,j,int(observed)])
            if len(prefix)==4:
                trial=chooser._running
                restarted=type(trial).restore(json.loads(json.dumps(trial.snapshot())))
                need(restarted.next_query()==trial.next_query() and restarted.history==trial.history,'recovery')
                chooser._running=restarted
                log['resumed']+=1
        panel.close()
        trace=chooser.finish()
        need(trace['cost']==len(prefix) and old==b.pin(active),'observations')
        candidate=chain.environment.e.v1.rows_for(chooser.parent)
        frames,scenes=chain.render(e,bank,candidate,n,conn,rng,gen)
        decoded=chain.pass_generation(e,frames,kit,binary,n,scenes,conn,truth,log)
        need(decoded==candidate and chain.read_weights(e,decoded)==truth,'failed transport or prediction')
        active=decoded
        log['queries']+=len(prefix)
        log['weight_updates']+=int(chooser.hia_rows()!=before)
        log['internal_replays']+=trace['replayed_queries']
        log['changed_rows']+=sum(u!=v for u,v in zip(parent,chooser.parent))
        log['transfer_selected']+=arm
        observations.append(dict(choice=arm,cost=len(prefix),before=trace['level'],after=trace['new_level'],
                                 child=b.pin(active),queries=sha256(bytes(z for row in prefix for z in row)).hexdigest()))
        if n%8==7:print(mode,n+1,log['queries'],file=sys.stderr,flush=True)
    conn.close()
    need(log['correct_tasks']==env.ROUNDS*7 and log['callbacks']==env.ROUNDS*14
          and log['resumed']==env.ROUNDS and chooser.gate.engine.calls==2*env.ROUNDS,'coverage')
    # Scoring only, the controller and application are no longer active.
    prior=env.BASE
    previous=True
    historical=0
    costs=Counter()
    for n,(truth,flips) in enumerate(env.series(mode)):
        pair=[gate.simulate(prior,j,truth,flips[j]) for j in range(2)]
        need(observations[n]['cost']==pair[observations[n]['choice']],'unexpected feedback')
        costs['restart']+=pair[0]
        costs['transfer']+=pair[1]
        costs['prior_local']+=pair[int(previous)]
        costs['local_majority']+=pair[int(2*historical>=n)]
        previous=sum(k!=j for k,j in zip(prior,truth))<=2
        historical+=previous
        prior=truth
    return dict(mode=mode,metrics=log,integer_control_costs=costs,
                better_than_all=log['queries']<min(costs.values()),
                trajectory=observations,native_calls=e.calls,choice_calls=chooser.gate.engine.calls,
                final_policy=chooser.hia_rows(),external_actions=0)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        os.environ['XDG_RUNTIME_DIR']=td
        app=a.QApplication(['offline'])
        need(app.platformName()=='offscreen','must be isolated')
        report=run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),sys.argv[3])
        print(json.dumps(report,sort_keys=True,indent=1))
