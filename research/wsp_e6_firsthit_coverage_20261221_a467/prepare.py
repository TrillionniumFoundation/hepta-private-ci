"""Prepare exact first-divergence compression using development inputs only."""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,json,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent;PREV=HERE.parent/'e6_improvement_v1';DEP=HERE.parent/'margin_repair'
sys.path.insert(0,str(DEP))
import margin_common as mc
import value_core as core

def pins():
    paths=[HERE/'prepare.py',HERE/'METHOD.md',PREV/'PROTOCOL.json',PREV/'data/STATE_RECORDS.json.gz',
      PREV/'data/PHI49.f64le.gz',PREV/'data/E6_MODEL.json.gz',DEP/'INPUT_MANIFEST.json',
      DEP/'margin_common.py',DEP/'pinned_source/value_core.py',HERE.parent/'src/pinned_io.py']
    return {str(p.resolve()):mc.pin(p.read_bytes()) for p in paths}

def freeze():
    p=dict(schema='hepta.e6-coverage-data.v1',inputs=pins(),worlds=177,
      utility_pool=145,cost_pool=108,strict_utility_threshold='0.000001',
      previous305_exposed=True,first_prospective64_exposed=True,neither_enters_fit=True,
      model_forward_calls=0,new_entropy=0,CPU_seconds=120,wall_seconds=150)
    raw=mc.jb(p)
    with (HERE/'DATA_PROTOCOL.json').open('xb') as f:f.write(raw)
    print(json.dumps(mc.pin(raw)))

def compress(law,actions,states):
    bystate={state:record for record,state in states.items()};nearest=[None]*law['n']
    def following(i):
        if actions[i] in (0,4,5):return {}
        row={}
        for probability,child,fee in law['edges'][i][actions[i]]:
            for record,mass in nearest[child].items():row[record]=row.get(record,F(0))+probability*mass
        return {k:v for k,v in row.items() if v}
    for i in range(law['n']-1,-1,-1):nearest[i]={bystate[i]:F(1)} if i in bystate else following(i)
    transition={record:following(state) for record,state in states.items()}
    return nearest[0],transition

def run(expected):
    started,cpu=time.monotonic(),time.process_time();mc.bounds(120,150)
    p=mc.load(HERE/'DATA_PROTOCOL.json');assert mc.pin((HERE/'DATA_PROTOCOL.json').read_bytes())['sha256']==expected
    assert p['inputs']==pins();records=mc.load(PREV/'data/STATE_RECORDS.json.gz')
    manifest=mc.load(DEP/'INPUT_MANIFEST.json');writer=mc.Writer(HERE/'data')
    reader=mc.Reader(HERE.parent/'materialized/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip',manifest)
    eligible={};guards={};global_allowed={}
    for family in ('utility','cost'):
        global_allowed[family]=[i for i,r in enumerate(records) if min(map(F,r['utility_advantages'].values()))>F(p['strict_utility_threshold'])
          and (family=='utility' or max(map(F,r['call_advantages'].values()))<=0)]
        eligible[family]=[i for i in global_allowed[family] if min(map(F,records[i]['occupancies'].values()))>0]
        good=set(global_allowed[family]);events=set(eligible[family])
        guards[family]=[i for i,r in enumerate(records) if i not in good or (max(map(F,r['occupancies'].values()))>0 and i not in events)]
        assert len(eligible[family])==p[family+'_pool']
    flows={f:{law:dict(root={},transitions={},occupancy={}) for law in mc.LAWS} for f in eligible}
    counts=dict(worlds=0,law_parses=0,compressed_occupancy_equalities=0,model_forward_calls=0)
    for case in manifest['cases']:
        if not case['fit']:continue
        counts['worlds']+=1;name=case['output_name']
        events={f:{i:records[i]['state'] for i in eligible[f] if records[i]['world']==name} for f in eligible}
        if not any(events.values()):continue
        reader.clear_world_cache();world=reader.json(case['full_world']);actions=reader.raw(case['baselines']['e6']['actions'])
        for lname in mc.LAWS:
            law=core.parse_law(world['raw_laws'][lname],world['states'],world['masks']);counts['law_parses']+=1
            for family,states in events.items():
                if not states:continue
                root,trans=compress(law,actions,states);occupancy={i:F(records[i]['occupancies'][lname]) for i in states}
                for i,mass in occupancy.items():
                    assert root.get(i,F(0))+sum((occupancy[j]*row.get(i,F(0)) for j,row in trans.items()),F(0))==mass
                    counts['compressed_occupancy_equalities']+=1
                out=flows[family][lname];out['root'].update({str(i):str(v) for i,v in root.items()})
                out['transitions'].update({str(i):{str(j):str(v) for j,v in row.items()} for i,row in trans.items()})
                out['occupancy'].update({str(i):str(v) for i,v in occupancy.items()})
    assert counts['worlds']==177
    for family in eligible:
        writer.json(family+'/FLOW.json.gz',flows[family])
        writer.json(family+'/SUPPORT.json',dict(eligible=eligible[family],guards=guards[family],global_allowed=global_allowed[family]))
    writer.json('READ_INPUTS.json',sorted(reader.read_files));reader.assert_stable();reader.close()
    result=dict(completed=True,protocol_sha256=expected,counts=counts,
      supports={f:dict(eligible=len(eligible[f]),guards=len(guards[f]),global_allowed=len(global_allowed[f])) for f in eligible},
      CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started)
    writer.json('RESULT.json',result);writer.finish();print(json.dumps(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=('freeze','run'));p.add_argument('--protocol-sha256');a=p.parse_args()
    if a.phase=='freeze':freeze()
    else:run(a.protocol_sha256)
