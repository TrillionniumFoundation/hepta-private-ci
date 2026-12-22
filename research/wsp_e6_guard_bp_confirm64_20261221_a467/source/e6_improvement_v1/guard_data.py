"""E6 fixed-policy advantage guards; no Q* targets or new fit here."""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,json,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent
DEP=HERE.parent/'margin_repair'
sys.path.insert(0,str(DEP))
import margin_common as mc
import exact_graph
import value_core as core
from trace_alias_and_attribution import pub43

def inputs(expected):
    raw=(HERE/'PROTOCOL.json').read_bytes();assert mc.pin(raw)['sha256']==expected
    p=json.loads(raw)
    for name,identity in p['source_files'].items():assert mc.pin((HERE/name).read_bytes())==identity
    assert mc.pin((DEP/'INPUT_MANIFEST.json').read_bytes())==p['input_manifest']
    m=mc.load(DEP/'INPUT_MANIFEST.json')
    r=mc.Reader(HERE.parent/'materialized/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip',m)
    return p,m,r

def inclusive_counts(law,actions):
    out=[F(1)]*law['n']
    for i in range(law['n']-1,-1,-1):
        a=actions[i]
        if a not in (0,4,5):out[i]+=sum((p*out[j] for p,j,fee in law['edges'][i][a]),F(0))
    return out

def q_value(law,values,i,a):
    if a in (0,4,5):return law['rewards'][i][a]
    return sum((p*(values[j]-fee) for p,j,fee in law['edges'][i][a]),F(0))

def q_calls(law,counts,i,a):
    if a in (0,4,5):return F(1)
    return 1+sum((p*counts[j] for p,j,fee in law['edges'][i][a]),F(0))

def floor64(value):
    result=float(value)
    if F(result)>value:result=float(np.nextafter(result,-np.inf))
    return result

def build(expected):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(300,360)
    protocol,manifest,reader=inputs(expected);writer=mc.Writer(HERE/'data')
    model=reader.json('v3/inputs/e6.json.gz')
    network={k:np.asarray(v,dtype=np.float64) for k,v in model['network'].items()}
    interfaces=mc.head_programs.load(DEP/'pinned_source/pinned',np)
    records=[];features=[];cases={};bp_cases=[]
    counts=dict(worlds=0,states=0,READ_legal_states=0,baseline_count_DP=0,
        baseline_value_equalities=0,baseline_count_root_equalities=0,
        head_forwards=0,hidden_forwards=0,hidden_word_differences=0,output_word_differences=0)
    for case in manifest['cases']:
        if not case['fit']:continue
        assert case['group']=='development177';name=case['output_name'];cases[name]=case
        reader.clear_world_cache();world=reader.json(case['full_world']);n=case['states']
        saved_h=mc.array(reader,case['hidden'],(n,48));fwd=mc.array(reader,case['forward50'],(n,50))
        actions=reader.raw(case['baselines']['e6']['actions']);laws={};values={};calls={};occupancy={};targets={}
        for lname in mc.LAWS:
            raw=world['raw_laws'][lname];parsed=core.parse_law(raw,world['states'],world['masks'])
            laws[lname]=exact_graph.posterior_canonical(parsed,[F(float(v)) for v in raw['posterior']])
            values[lname]=list(map(F,reader.json(case['baselines']['e6']['canonical'][lname])['values_exact']))
            calls[lname]=inclusive_counts(laws[lname],actions);counts['baseline_count_DP']+=1
            occupancy[lname]=reader.json(case['baselines']['e6']['pmf'][lname])['occupancy_exact']
            assert calls[lname][0]==sum(map(F,occupancy[lname]),F(0));counts['baseline_count_root_equalities']+=1
            targets[lname]=np.zeros((n,6))
        x85=np.empty((n,85));hidden=np.empty((n,48));outputs=np.empty((n,4))
        for i,mask in enumerate(world['masks']):
            pub=np.frombuffer(pub43(world['public'],world['states'][i]),dtype='<f8')
            x85[i]=np.r_[pub,fwd[i,8:]]
            hidden[i]=np.tanh(network['w1']@x85[i]+network['b1'])
            outputs[i]=interfaces.cached_head(network,hidden[i]);scores=mc.out8(outputs[i],interfaces)
            counts['head_forwards']+=1;counts['hidden_forwards']+=1
            counts['hidden_word_differences']+=int(np.count_nonzero(hidden[i].view('<u8')!=saved_h[i].view('<u8')))
            counts['output_word_differences']+=int(np.count_nonzero(scores.view('<u8')!=fwd[i,:8].view('<u8')))
            assert mc.first(scores,mask)==actions[i],('fullMLP baseline action mismatch',name,i)
            qexact={}
            for lname in mc.LAWS:
                qexact[lname]={a:q_value(laws[lname],values[lname],i,a) for a,good in enumerate(mask) if good}
                assert qexact[lname][actions[i]]==values[lname][i];counts['baseline_value_equalities']+=1
                for a,v in qexact[lname].items():targets[lname][i,a]=float(v)
            if not mask[2]:continue
            other_mask=list(mask);other_mask[2]=False;c=mc.first(scores,other_mask);parent=actions[i]
            assert parent in (2,c)
            alt=c if parent==2 else 2;au={};an={}
            for lname in mc.LAWS:
                au[lname]=qexact[lname][alt]-values[lname][i]
                an[lname]=q_calls(laws[lname],calls[lname],i,alt)-calls[lname][i]
            gap=abs(F(float(scores[2]))-F(float(scores[c])))
            records.append(dict(world=name,state=i,parent=parent,alternative=alt,nonREAD=c,
                parent_gap=str(gap),retention_margin=str(min(F(protocol['retention_margin_max']),gap/4)),
                Q_READ=float(scores[2]),Q_nonREAD=float(scores[c]),mask=mask,
                utility_advantages={k:str(v) for k,v in au.items()},call_advantages={k:str(v) for k,v in an.items()},
                occupancies={k:occupancy[k][i] for k in mc.LAWS},
                utility_forbidden=any(v<0 for v in au.values()),
                cost_forbidden=any(v<0 for v in au.values()) or any(v>0 for v in an.values())))
            features.append(np.r_[hidden[i],1.]);counts['READ_legal_states']+=1
        bp={}
        for filename,array in [('X85.f64le',x85),('Q6_LEARNED.f64le',targets['learned']),
                ('Q6_INDEPENDENT.f64le',targets['independent']),('E6_OUT4.f64le',outputs)]:
            bp[filename]=writer.save('bp_inputs/'+name+'/'+filename,mc.words(array))
        bp['LEGAL.u8']=writer.save('bp_inputs/'+name+'/LEGAL.u8',np.asarray(world['masks'],dtype='u1').tobytes())
        for lname in mc.LAWS:
            filename='E6_OCCUPANCY_'+lname.upper()+'.f64le'
            bp[filename]=writer.save('bp_inputs/'+name+'/'+filename,mc.words([float(F(v)) for v in occupancy[lname]]))
        bp_case=dict(world=name,group=case['group'],count=n,files=bp)
        writer.json('bp_inputs/'+name+'/METADATA.json',bp_case);bp_cases.append(bp_case)
        counts['worlds']+=1;counts['states']+=n
        if counts['worlds']%25==0:print(json.dumps(dict(phase='guard-data',worlds=counts['worlds'])),flush=True)
    assert (counts['worlds'],counts['states'])==(177,76984)
    phi=np.asarray(features,dtype=np.float64)
    writer.json('STATE_RECORDS.json.gz',records)
    writer.save('PHI49.f64le.gz',gzip.compress(mc.words(phi),mtime=0))
    model_pin=writer.save('E6_MODEL.json.gz',reader.raw('v3/inputs/e6.json.gz'))
    writer.json('BP_INPUT_MANIFEST.json',dict(schema='hepta.e6-fixed-policy-bp-inputs.v1',
        cases=bp_cases,model=model_pin,protocol_sha256=expected,worlds=177,states=76984,
        illegal_Q_slots=0,loss_must_mask_illegal_actions=True,
        Q_target='exact normalized canonical Q^E6 rounded once toF64; no Q*',
        full_MLP_baseline_action_identity=True,counts=counts))
    families={}
    record_index={(r['world'],r['state']):i for i,r in enumerate(records)}
    for family in ('utility','cost'):
        eligible=[]
        for i,r in enumerate(records):
            ua=[F(v) for v in r['utility_advantages'].values()]
            occ=[F(v) for v in r['occupancies'].values()]
            good=min(ua)>F(protocol['target_min_advantage']) and min(occ)>0
            if family=='cost':good=good and max(map(F,r['call_advantages'].values()))<=0
            if good:eligible.append((i,min(ua)*min(occ)))
        eligible.sort(key=lambda z:(-z[1],records[z[0]]['world'],records[z[0]]['state'],records[z[0]]['alternative']))
        target=eligible[0][0] if eligible else None
        ancestors=set()
        if target is not None:
            tr=records[target];c=cases[tr['world']];w=reader.json(c['full_world'])
            acts=reader.raw(c['baselines']['e6']['actions']);reverse=[set() for _ in w['states']]
            for lname in mc.LAWS:
                for i,a in enumerate(acts):
                    if a in (0,4,5):continue
                    for probability,j,fee in w['raw_laws'][lname]['edges'][i][a-1]:
                        if probability>0:reverse[j].add(i)
            stack=list(reverse[tr['state']])
            while stack:
                i=stack.pop()
                if i in ancestors:continue
                ancestors.add(i);stack.extend(reverse[i])
        arows=[];brows=[];rowmeta=[]
        for i,r in enumerate(records):
            prefix=target is not None and r['world']==records[target]['world'] and r['state'] in ancestors
            if r[family+'_forbidden'] or prefix:
                sign=-1 if r['parent']==2 else 1
                bound=F(r['parent_gap'])-F(r['retention_margin'])
                arows.append(sign*phi[i]);brows.append(floor64(bound))
                rowmeta.append(dict(record=i,role='target-prefix' if prefix else 'forbid-crossing',sign=sign,bound_exact=str(bound)))
        if target is not None:
            r=records[target];sign=-1 if r['alternative']==2 else 1
            bound=-F(r['parent_gap'])-F(protocol['target_score_margin'])
            arows.append(sign*phi[target]);brows.append(floor64(bound))
            rowmeta.append(dict(record=target,role='target',sign=sign,bound_exact=str(bound)))
        a=np.asarray(arows,dtype=np.float64).reshape(-1,49);b=np.asarray(brows,dtype=np.float64)
        writer.save(family+'/A.f64le.gz',gzip.compress(mc.words(a),mtime=0))
        writer.save(family+'/b.f64le',mc.words(b));writer.json(family+'/ROWS.json.gz',rowmeta)
        info=dict(rows=len(rowmeta),eligible_targets=len(eligible),target=target,
                  target_record=records[target] if target is not None else None,
                  target_score_exact=str(eligible[0][1]) if eligible else None,
                  prefix_state_ids=sorted(ancestors),status='READY' if eligible else 'ABSTAIN_NO_TARGET')
        families[family]=info;writer.json(family+'/PROPOSAL.json',info)
    writer.json('FAMILIES.json',families)
    reader.assert_stable();writer.json('READ_INPUTS.json',sorted(reader.read_files));reader.close()
    result=dict(completed=True,phase='build',protocol_sha256=expected,counts=counts,
                families=families,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
                no_Qstar_inputs=True,new_fit_steps=0)
    writer.json('RESULT.json',result);writer.finish()
    print(json.dumps(result,sort_keys=True),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--protocol-sha256',required=True)
    build(p.parse_args().protocol_sha256)
