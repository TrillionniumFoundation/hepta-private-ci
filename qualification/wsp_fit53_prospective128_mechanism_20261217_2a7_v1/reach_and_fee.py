"""Saved-policy root reach and fee accounting; no new policy DP."""
from pathlib import Path
from fractions import Fraction as F
import gzip,json,time
from saved_core import INPUT,TERMINAL,canonical,exact,load_world,sha,visit,word
ROOT=Path(__file__).resolve().parent
ARMS=['parent','robust_f32','raw_autograd_f32','robust_duallaw_gate']
def read(path):return json.loads(gzip.decompress(path.read_bytes()))
def save(path,value):
    with path.open('xb') as handle:handle.write(canonical(value)+b'\n')
def main():
    began=time.monotonic();protocol=json.loads((ROOT/'REACH_PROTOCOL.json').read_bytes())
    for path,pin in protocol['pins'].items():assert sha(Path(path).read_bytes())==pin
    out=ROOT/'reach_output';out.mkdir(exist_ok=False)
    empty=read(ROOT/'output/ENVELOPE_EMPTY_CASES.private.json.gz')
    losses=read(ROOT/'output/GATE_LOSS_CASES.private.json.gz')
    roots=read(ROOT/'output/ROOT_LOSS_CASES.private.json.gz')
    root_tags={x['world'] for x in roots};targets={}
    for kind,rows in [('envelope_empty',empty),('gate_loss',losses)]:
        for x in rows:targets.setdefault(x['world'],{}).setdefault(x['state_index'],set()).add(kind)
    needed=root_tags|set(targets)
    result=json.loads((INPUT/'run/RESULT.json').read_bytes())
    ledger=[];records=[];cost={'worlds_read':0,'existing_policy_occupancy_passes':0,'occupancy_edge_updates':0}
    for item in result['world_archives']:
        tag=Path(item['path']).name.removesuffix('.tar.gz')
        if tag not in needed:continue
        inputs,forward,values,report,laws=load_world(item,ledger)
        world={'world':tag,'bad_robust_root':tag in root_tags,'law_policy_accounting':{},'target_states':{}}
        for name,law in laws.items():
            world['law_policy_accounting'][name]={}
            for arm in ARMS:
                actions=forward[arm+'__actions'].astype(int).tolist()
                masses,_,updates=visit(law,actions,inputs['root'])
                cost['existing_policy_occupancy_passes']+=1;cost['occupancy_edge_updates']+=updates
                reward=F(0);fees=F(0);readfees=F(0);repairfees=F(0);latency=F(0);counts={str(a):F(0) for a in range(6)}
                for i,m in enumerate(masses):
                    if not m:continue
                    a=actions[i];counts[str(a)]+=m
                    if a in TERMINAL:reward+=m*law['rewards'][i][a]
                    else:
                        fees+=m*sum((p*fee for p,_ch,fee in law['edges'][i][a]),F(0))
                        t=inputs['states'][i]['tick'];public=inputs['public']
                        latency+=m*word(public['latency_price']*public['duration'][t])
                        if a==2:readfees+=m*word(public['read_price'][t])
                        if a==3:repairfees+=m*word(public['repair_price'])
                value=values[arm+'__'+name][inputs['root']];assert reward-fees==value
                world['law_policy_accounting'][name][arm]={'terminal_reward':reward,'total_fee':fees,'value':value,
                    'nominal_read_fee':readfees,'nominal_repair_fee':repairfees,'nominal_latency_fee':latency,
                    'stored_fee_rounding_residual':fees-readfees-repairfees-latency,'expected_action_counts':counts}
                for i,kinds in targets.get(tag,{}).items():
                    entry=world['target_states'].setdefault(str(i),{'kinds':sorted(kinds),'tick':inputs['states'][i]['tick'],'reach':{}})
                    entry['reach'].setdefault(name,{})[arm]=masses[i]
        world['relative_to_parent']={}
        for name,arms in world['law_policy_accounting'].items():
            base=arms['parent'];world['relative_to_parent'][name]={}
            for arm,record in arms.items():
                delta={key:exact(record[key]-base[key]) for key in ['terminal_reward','total_fee','value','nominal_read_fee','nominal_repair_fee','nominal_latency_fee','stored_fee_rounding_residual']}
                assert delta['terminal_reward']['exact']-delta['total_fee']['exact']==delta['value']['exact']
                world['relative_to_parent'][name][arm]=delta
        records.append(world);cost['worlds_read']+=1
    by_world={row['world']:row for row in records};summary={}
    for kind in ['envelope_empty','gate_loss']:
        summary[kind]={}
        for name in ['independent','learned']:
            selected=empty if kind=='envelope_empty' else [row for row in losses if row['law']==name]
            unique={(row['world'],row['state_index']) for row in selected};summary[kind][name]={}
            for arm in ARMS:
                masses=[by_world[tag]['target_states'][str(i)]['reach'][name][arm] for tag,i in sorted(unique)]
                summary[kind][name][arm]={'selected_states':len(unique),'positive_root_reach_states':sum(p>0 for p in masses),
                    'zero_root_reach_states':sum(p==0 for p in masses),
                    'sum_selected_state_visit_mass_across_worlds':exact(sum(masses,F(0)))}
    record={'schema':'saved-root-reach-and-fees-v1','status':'COMPLETED','cost':cost,'reach_summary':summary,
        'all_root_reward_minus_fee_identities_exact':True,'new_Actor':0,'new_policy_DP':0,
        'new_worlds':0,'new_entropy':0,'new_solver':0,'new_alpha':'0','wall_seconds':time.monotonic()-began,
        'scope':'Only saved fixed policies; summed selected-state visits across worlds are not a single probability.'}
    save(out/'DETAILS.private.json',records);save(out/'READ_LEDGER.json',ledger);save(out/'SUMMARY.json',record)
    print(json.dumps(record,default=str))
if __name__=='__main__':main()
