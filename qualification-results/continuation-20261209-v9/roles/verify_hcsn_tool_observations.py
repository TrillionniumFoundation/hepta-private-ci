"""Audit immutable HCSN public predictions against cause-bound, independently re-admitted SQLite observations.

This program does not create tool requests, fit parameters or authorize learned decisions.
It requires the original owner databases and the original sealed numerical outputs.
"""
import argparse
from collections import Counter
import hashlib
import io
import itertools
import json
from pathlib import Path
import sqlite3
import sys
import time
import numpy as np

PINS={
    'weights':'70d0744732075052722db99308e1d00b274fdbe0948d1c724b58a24b6254c426',
    'direct':'51b45df2c511b6964faa944f130f34ad4c1d9554070d717d199628df18a79e87',
    'associative':'fff932dd0992b8ef9f6be3efa78b53123c62419db636ef423dfdbdf84748b2ef',
    'direct_choices':'f66c808ea410422806a3a4bc7c644caeeb59bf4b1305be4bd28ebbf04db81b2d',
    'associative_choices':'d598b3cbce04d3c4b1f0998b49c05a9c8a8fc8545c041de0d6e9819199a7a9b7',
    'direct_scored':'f345c494cd9251ac629b36174c996df40e9195f7d703f072f0386d884f768b3a',
    'associative_scored':'1d9a801396c0073c94d7563bd8f4aa35c9c9d9e04f23d4ccf199971e8c4ccbc0',
}
def sha(b):
    return hashlib.sha256(b).hexdigest()
def raw(path,pin):
    b=path.read_bytes()
    if sha(b)!=pin:raise ValueError('source pin '+str(path))
    return b
def fixed_json(path,pin):
    return json.loads(raw(path,pin))
def arrays(path,pin):
    with np.load(io.BytesIO(raw(path,pin)),allow_pickle=False) as z:return {n:z[n] for n in z.files}
def credit(prefix,scores):
    lookup={f:t for t,f in prefix}
    fs=sorted(set(range(8))-set(lookup));ts=sorted(set(range(8))-set(lookup.values()))
    if not fs:return [lookup[i] for i in range(8)]
    if scores is None:chosen=ts
    else:
        possibilities=[]
        for values in itertools.permutations(ts):
            s=np.float64(0.)
            for f,t in zip(fs,values,strict=True):s+=scores[f,t]
            possibilities.append((float(s),values))
        chosen=max(possibilities,key=lambda item:item[0])[1]
    lookup.update(zip(fs,chosen,strict=True))
    return [lookup[i] for i in range(8)]
def verify_panel(name,w,artifact,choices,inputs,external,dbroot,scored,repo):
    from experiments.stateful_tool_loop_v2 import common,owner_admission
    from experiments.stateful_tool_cas_v2 import store
    for mod,h in ((common,'274cf2229f891d3c6df1d70baf436d6de6c4f033f0702875fe96d397053097c9'),
                  (owner_admission,'40ddf1f5a4b3f2792a4591947e8689ff6bdd3ccf5869fa771e2fb5b336aebaa7'),
                  (store,'61939cf4d566ec2129a619399fe60274c1138cdfe11ffdd2e1bb402c820c3530')):
        if not Path(mod.__file__).resolve().is_relative_to(repo) or sha(Path(mod.__file__).read_bytes())!=h:raise ValueError('owner dependency')
    choice=fixed_json(choices,PINS[name+'_choices'])
    score=fixed_json(scored,PINS[name+'_scored'])
    if score['prediction_sha256']!=PINS[name+'_choices']:raise ValueError('scoring did not consume the exact prior forecast')
    direct=name=='direct';rootkey='oracle_sha256' if direct else 'external_originals_sha256'
    actual=fixed_json(external,score[rootkey])
    data=fixed_json(inputs,choice['inputs_sha256' if direct else 'source_sha256'])
    model=choice['model_evidence' if direct else 'model']
    if model['archive' if direct else 'numeric_archive']['sha256']!=PINS[name]:raise ValueError('unstamped numerical source')
    A=arrays(artifact,PINS[name])
    layout=('hcsn','delayed','sequence','exact') if direct else ('ordinary_partial','masked','full_state','ordinary_full')
    rows=choice['test' if direct else 'rows'];worlds=range(64,96) if direct else range(64)
    if len(rows)!=len(worlds) or len(actual)!=32*len(worlds):raise ValueError('panel roster')
    if direct:
        if A['states'].shape!=(96,2,4,226) or A['scores'].shape!=(32,4,8,8) or not np.all(A['clocks']==np.asarray([47,51])):raise ValueError('direct original arrays and time')
    elif A['features'].shape!=(128,904) or A['scores'].shape!=(128,8,8):raise ValueError('associative original arrays')
    if any(not np.isfinite(x).all() for x in A.values()):raise ValueError('nonfinite numeric original')
    recovered={};payload=[];max_diff=0.;bitdiff=0;numeric=0;replayed=0
    def readout(x,stem,observed):
        nonlocal max_diff,bitdiff,numeric,replayed
        v=(((x-w[stem+'_mean'])/w[stem+'_scale'])@w[stem+'_weight']+w[stem+'_bias']).reshape(8,8)
        if not np.isfinite(v).all():raise ValueError('unusable readout')
        max_diff=max(max_diff,float(np.max(np.abs(v-observed))))
        bitdiff+=int(np.sum(v.view('u8')!=observed.view('u8')));numeric+=v.size;replayed+=1
        return v
    for i in worlds:
        offset=i-64 if direct else i;ev=data['worlds'][i]['events'];row=rows[offset]
        if row['world']!=i or data['worlds'][i]['world']!=i:raise ValueError('world join')
        if direct:
            s=A['scores'][offset];f=A['states'][i]
            z=(2*np.asarray(ev,dtype=np.float64)-7)/8
            recompute=[readout(f[0].reshape(-1),'hcsn',s[0]),readout(f[1].reshape(-1),'hcsn',s[1]),readout(z.reshape(-1),'seq',s[2])]
            for j,arm in enumerate(layout):
                sel=s[j].argmax(axis=1).tolist()
                if sel!=row[arm] or (j<3 and sel!=recompute[j].argmax(axis=1).tolist()) or (j==3 and sel!=credit(ev,None)):raise ValueError('direct numerical selection')
                recovered[i,arm]=sel
        else:
            for j,arm in enumerate(('masked','full_state')):
                s=A['scores'][2*i+j]
                new=readout(A['features'][2*i+j],'hcsn',s)
                sel=credit(ev[:4],s)
                if sel!=row[arm] or sel!=credit(ev[:4],new):raise ValueError('same four-slot constraint and numerical head')
                recovered[i,arm]=sel
            for arm,evs in (('ordinary_partial',ev[:4]),('ordinary_full',ev)):
                sel=credit(evs,None)
                if sel!=row[arm]:raise ValueError('ordinary matching')
                recovered[i,arm]=sel
    goals=list(common.function_values(13).values());seen=set();totals=Counter();uncached=Counter()
    dbs={}
    try:
        for rec in actual:
            world,arm,g,t=(rec[k] for k in ('world','arm','goal','token'));key=(world,arm,g)
            if key in seen or t!=recovered[world,arm][g]:raise ValueError('sealed decision -> selected owner action')
            seen.add(key);receipt=rec['receipt' if direct else 'observation']
            audit=receipt['audit'];body=receipt['body'].encode('ascii');pub=json.loads(body)
            name_db=f'wd{world}.sqlite' if direct else f'world{world}.sqlite'
            path=dbroot/name_db
            if world not in dbs:dbs[world]=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
            rr=dbs[world].execute('select raw_utf8,response from exposures_v2 where sequence=?',(audit['exposure'],)).fetchone()
            if not rr:raise ValueError('unknown database exposure')
            ids={k:pub[k] for k in ('context','world_id','episode_id','source_id')}
            rb,ra=owner_admission.admit(path,audit['environment_commitment'],rr[0].encode(),json.loads(rr[1]),ids)
            if rb!=body or ra!=audit or pub['request']['arguments']!={'input':13,'token':'k'+str(t)}:raise ValueError('original independent owner admission')
            outcome=pub['observation']['outcome'];val=outcome['staged_value'];good=val==goals[g]
            if receipt['staged']!=val or good!=rec['correct'] or outcome['status']!='OBSERVED' or pub['observation']['resolution']!='new':raise ValueError('original truth')
            totals[arm]+=good
            if not direct and g not in {fn for _,fn in data['worlds'][world]['events'][:4]}:uncached[arm]+=good
            payload.append([world,arm,g,t,audit['public_body_sha256'],audit['original_response_sha256'],good])
    finally:
        for con in dbs.values():con.close()
    expected=score['sums' if direct else 'all_scores_out_of_512']
    if dict(totals)!=expected or (not direct and dict(uncached)!=score['uncached_scores_out_of_256']):raise ValueError('scored totals')
    return {'panel':name,'input_sha':sha(inputs.read_bytes()),'archive_sha':PINS[name],'sealed_choices_sha':PINS[name+'_choices'],
            'previous_external_receipt_list_sha':score[rootkey],'weights_sha':PINS['weights'],'new_observed_tasks':0,
            'new_sql_writes':0,'owner_receipts_readmitted':len(seen),'frozen_readout_matmuls':replayed,
            'compared_score_words':numeric,'differing_score_bits':bitdiff,'maximum_head_replay_absolute_difference':max_diff,
            'all_selections_native_and_replayed_identical':True,'available_state_arrays':{k:list(v.shape) for k,v in A.items()},
            'scope':'Existing owner-admitted rollback probe values with readonly evidence linking. No new tool use, adopted cell, qualified risk or independent sample.',
            'observed_all_scores':totals,'observed_uncached':uncached,'owner_effects':0,'links':payload}
def main():
    p=argparse.ArgumentParser()
    for n in ('numeric','workspace','direct_root','associative_root','output'):p.add_argument('--'+n,required=True,type=Path)
    a=p.parse_args();start=time.perf_counter_ns();cpu=time.process_time_ns()
    work=a.workspace/'continued-hepta-reports/work';repo=(a.workspace/'hepta-cell-integrated').resolve();sys.path.insert(0,str(repo));d=a.direct_root;h=a.associative_root
    w=arrays(a.numeric/'weights.npz',PINS['weights'])
    results=[verify_panel('direct',w,a.numeric/'direct.npz',work/'HCSN-TOOL-SEALED-CHOICES.json',d/'PUBLIC-FEATURE-INPUTS.json',
                          d/'CONFIRMATION-ORIGINALS.json',d/'private',d/'SCORED.json',repo),
             verify_panel('associative',w,a.numeric/'associative.npz',work/'HCSN-ASSOCIATIVE-CHOICES.json',h/'INPUT.json',
                          h/'SELECTED-ORIGINALS.json',h/'private',h/'SCORED.json',repo)]
    res={'schema':'hepta.research_hcsn_public_to_owner_evidence_v1','panels':results,'wall_ns_before_output':time.perf_counter_ns()-start,
         'cpu_ns_before_output':time.process_time_ns()-cpu,'authority':'offline read-only; no model, memory, artifact or effect grants'}
    b=(json.dumps(res,separators=(',',':'),sort_keys=True)+'\n').encode()
    with a.output.open('xb') as f:f.write(b)
    print(sha(b),len(b),[(q['panel'],q['owner_receipts_readmitted'],q['maximum_head_replay_absolute_difference']) for q in results])
if __name__=='__main__':main()
