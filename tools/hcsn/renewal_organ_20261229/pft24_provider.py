"""Offline consumer verification with the original R2 provider, no device effects."""
from pathlib import Path
from tempfile import TemporaryDirectory
from fractions import Fraction
import json,sys
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from pft24_run import Writer,BASE,W,Q,need,fp,ELF
FILES={
 "finite_control.py": "7aa8df10b5d02e11ca03069d5fab681f5206a9f7025061c691ca92cd9c6ba6c2",
 "phase_primitives.py": "b1bf9e6d91a212cae3b857b26822ecfc5987ec272f8651291285d741172a48af",
 "r2/budget_features.py": "005952fcbb5a1c850860783d629de045b077bccd437e8e92e259508599eaded0",
 "r2/dynamics/core.py": "1f019ee17b014ac750615d3be7a6b43c081b97ae936b2bc3075993bcb79c41b7",
 "r2/journal.py": "4a1ae672cc3b86d99935b052253b5fdda661b7ee067b71e097bfeec780257d56",
 "r2/knowledge/budget/budget_policies.py": "92b07064d2c09fb1dc5a7c3d3327f21eb3ed1a47bdd525ce4115fa5c157efc2c",
 "r2/knowledge/catalog.py": "70ccda12b6f03326d4c68e740cff9be751eb260899e448d0d4bd70805032ef2a",
 "r2/knowledge/pft_constraints.py": "7e503d4751ec57034c852ef6c43d1cfd643d642081af37c3088a879011f76cfd",
 "r2/knowledge/typed_knowledge.py": "3942ab570c950ea36cafcbd6e692cbb20f927f00ab322787802f061a5949b6b5",
 "r2/provider.py": "6a876e5e0f3e9e6897ad339b842b40bc3fe2a906fc36029852b1e878272ed177",
 "r2/qualify_budget_provider.py": "5ba7207f5f0d2a6f4bd899842136e22507b3b563526da493740b1bbd57108dee",
 "r2/readback.py": "5a7f35e5bbcc6edd761eb915f85d96fe5cb79e9f92381aab5c39b245441fb764"
}
def locked(stem):
    need(stem.name=='direct_programmed_stem_20261227')
    return {n:fp((stem/n).read_bytes())for n in FILES}
def evaluate(elf,stem,quick):
    need(locked(stem)==FILES)
    sys.path.insert(0,str(stem.resolve().parent))
    from direct_programmed_stem_20261227.r2 import provider as p,readback
    from direct_programmed_stem_20261227.r2.qualify_budget_provider import wire,normalized,mutation,independent_values
    engine=Writer(elf)
    rates=[BASE,BASE+1,BASE+2,BASE,3858760,13421773,3317795,0,Q,BASE]
    weights=engine.apply([b-a for a,b in zip([BASE]+rates,rates)])
    need(weights[:,0].min()==1 and weights[:,1].tolist()==rates and np.array_equal(weights[0],weights[-1]))
    need(p.CONTRACT['external_action_authority']==False)
    def one(db,sid,budget,prior):
        inst=p.Provider(db)
        group=dict(principal='local-provider',run='cost-q24-'+str(sid),cell='shared')
        init=inst.initialize(group,prior_ready=prior,budget_q24=budget)
        first=wire(init,'first',0,1,budget)
        old=inst.mutate(normalized(first),group)
        original=inst.store.read(group)['state']
        state=old
        fixed=original['skill']['protected_digest']
        trace=[]
        stats=dict(roots=0,blocked=0,changed=0,largest=0.,actions=[],exact=0)
        for j,row in enumerate(weights):
            price=(row[2:6]/Q).tolist()
            prop=inst.mutate(mutation(state,'request-'+str(j),'propose_cost',{'coefficients':price}),group)
            need(inst.read(group)['model_identity']==state['model_identity'])
            selected=inst.mutate(mutation(prop,'commit-'+str(j),'adopt',{'candidate_id':prop['candidate_id']}),group)
            st=inst.store.read(group)['state']
            val=p.knowledge.KnowledgeBank.restore(st['bank']).coefficients('execution_cost')
            need(val.tolist()==price and st['skill']['protected_digest']==fixed)
            need(selected['posterior']==old['posterior'] and selected['spent_utility_exact']==old['spent_utility_exact'])
            need(selected['effect_authority']=='none' and selected['generation']==j+2)
            need((2*val[1]+10*val[2]+val[3])*Q==row[1])
            inst.close()
            inst=p.Provider(db)
            read=inst.read(group)
            for field in ('model_identity','posterior','spent_utility_exact','feature_vector_q24','selected_action_q24'):
                need(read[field]==selected[field])
            profile=[p.bf.action_profile(x) for x in p.CONTRACT['action_profiles']]
            costs=[sum(float(z)*v for z,v in zip(val[1:],(t,t*w,r))) for t,w,r in profile]
            need(prop['candidate_cost']==costs)
            left=p.bp.exact(read['remaining_budget_exact'])
            pred=independent_values(read['posterior'][1],costs,left,3)
            if left>=0:
                for action,z in zip(('hold','emit','stop'),pred):
                    val0=read['root_values'][action]
                    if z is None:
                        need(val0 is None)
                        stats['blocked']+=1
                    else:
                        err=abs(z-val0)
                        need(err<5e-12)
                        stats['largest']=max(stats['largest'],err)
                        stats['roots']+=1
                order=['stop','hold','emit']
                exact=dict(zip(('hold','emit','stop'),pred))
                choice=max(order,key=lambda a:-2*Q if exact[a]is None else round(exact[a]*Q/4))
                need(choice==read['selected_action_q24'])
                stats['exact']+=1
            stats['changed']+=int(state['selected_action_q24']!=read['selected_action_q24'])
            stats['actions'].append(read['selected_action_q24'])
            state=selected
            trace.append(dict(u=rates[j],price=price,costs=costs,identity=read['model_identity'],
                action=read['selected_action_q24'],features=read['feature_vector_q24'],roots=read['root_values']))
        need(trace[0]==trace[3]==trace[-1])
        # Consume a fixed second event while the Q24 weights are active.
        q=wire(state,'second',1,0,budget)
        active=inst.mutate(normalized(q),group)
        need(active['observed_cost']==trace[-1]['costs'][1])
        paid=p.bp.exact(old['spent_utility_exact'])+Fraction.from_float(active['observed_cost'])
        need(p.bp.exact(active['spent_utility_exact'])==paid)
        rolled=inst.mutate(mutation(active,'restore','rollback',{'target_revision':old['revision']}),group)
        need(rolled['model_identity']==init['model_identity'] and rolled['generation']==len(rates)+2)
        need(rolled['posterior']==active['posterior'] and p.bp.exact(rolled['spent_utility_exact'])==paid)
        before=inst.store.read(group)
        need(before['state']['skill']['protected_digest']==fixed)
        restored=readback.read_original(db,group,first)
        need(restored['found'] and not restored['executed'])
        need(restored['original_response']['feature_vector_q24']==old['feature_vector_q24'])
        need(inst.store.read(group)==before)
        audit=inst.store.audit(group)
        need(audit['committed_events']==4+2*len(rates))
        inst.close()
        return dict(budget=budget,prior=prior,spent=active['spent_utility_exact'],actions=stats,
           initial=init['model_identity'],journal=audit['committed_events'],fixed=fixed,
           recovered=rolled['model_identity'],trace=trace,original_action=old['selected_action_q24'])
    budgets=[Q//2,Q//32,Q//8,Q,2*Q]
    group=[(b,x)for b in budgets for x in (.4,.05,.97)]
    results=[]
    with TemporaryDirectory(prefix='pft24_r2_')as d:
        for j,(b,x) in enumerate(group[:1]if quick else group):
            results.append(one(Path(d)/('data'+str(j)+'.sqlite'),j,b,x))
    return dict(source=fp(Path(__file__).read_bytes()),elf=ELF,weights=weights.tolist(),scopes=len(results),
          changes=sum(x['actions']['changed']for x in results),comparisons=sum(x['actions']['exact']for x in results),
          votes=[x['actions']['actions']for x in results],rows=results)
if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]),Path(sys.argv[2]),'--quick'in sys.argv),sort_keys=True,separators=(',',':')))
