"""Consume all128 fully retained batches. Never select an arm or a subset."""
from fractions import Fraction
import json
from pathlib import Path
import struct
import sys
import time
import numpy as np
import controller as C
import fixed_statistics as E


def evaluate(root,work,budget):
    root=Path(root);method=C.read(root/'METHOD_PROTOCOL.json');plan=C.read(root/'BATCH_PLAN_SEAL.json')
    if (root/'STUDY_STOP.json').exists() or len(plan['jobs'])!=128:
        raise ValueError('an incomplete study has no confirmatory family result')
    family={(d,c):[] for d in ('IID','OOD') for c in ('EDIT-KEEP','EDIT-GD128_EIGHTH')}
    utilities={d:{a:[] for a in ('KEEP','EDIT','GD128_FULL','GD128_EIGHTH')} for d in ('IID','OOD')}
    lineage=[];cost=[]
    for index,entry in enumerate(plan['jobs']):
        budget();job=root/entry['name'];ack=C.saved(job);record=C.read(job/'READBACK.json')['record']
        p=C.read(job/'source/PROTOCOL.json')
        if (record['mode']!='BATCH' or record['batch_index']!=index or p['batch_index']!=index
                or p['source_files']!=method['source_files'] or len(record['worlds'])!=64
                or record['domain']!=('IID' if index<64 else 'OOD')
                or C.pin((job/'REQUEST.json').read_bytes())!=entry['request']
                or p['draw_seal']!=plan['draw_seal'] or p['draw_owner_admission']!=plan['draw_owner_admission']):
            raise ValueError('same frozen128-family source/cohort/draw and exact order')
        domain=record['domain']
        for i,row in enumerate(record['worlds']):
            if row['index']!=i:raise ValueError('no skipped or reordered original world')
            unpack=lambda word:struct.unpack('<d',bytes.fromhex(word))[0]
            for a in utilities[domain]:utilities[domain][a].append(unpack(row['utility_f64_le_hex'][a]))
            family[domain,'EDIT-KEEP'].append(unpack(row['differences_f64_le_hex']['EDIT']))
            family[domain,'EDIT-GD128_EIGHTH'].append(unpack(row['differences_f64_le_hex']['EDIT_MINUS_DAMPED']))
        lineage.append(dict(index=index,readback=C.pin((job/'READBACK.json').read_bytes()),library=ack))
        cost.append(dict(index=index,whole_science_owner=C.read(job/'OUTER_EXIT.json'),
            whole_readback=C.read(job/'READBACK_EXIT.json'),packaging=C.read(job/'PACKAGE.json')))
    if any(len(x)!=4096 for x in family.values()):raise ValueError('all8192 worlds before any statistic')
    # The original observation words are retained as well as the exact arithmetic certificate.
    observation_raw=b''.join(struct.pack('<d',x) for key in E.FAMILY for x in family[key])
    evidence=E.evaluate_family(family,work,budget)
    descriptions={}
    for d,arms in utilities.items():
        mean={a:float(np.mean(np.asarray(v,dtype=np.float64))) for a,v in arms.items()}
        comparisons={}
        for a in ('EDIT','GD128_FULL','GD128_EIGHTH'):
            delta=[v-u for v,u in zip(arms[a],arms['KEEP'])]
            comparisons[a]=dict(difference_of_f64_means=mean[a]-mean['KEEP'],
                exact_mean_of_represented_differences=E.rational(sum(map(Fraction.from_float,delta),Fraction())/4096),
                worst=min(delta),improved=sum(x>0 for x in delta),regressed=sum(x<0 for x in delta),tied=sum(x==0 for x in delta))
        descriptions[d]=dict(f64_means=mean,comparisons_to_KEEP=comparisons,gd_full_descriptive_only=True)
    status=('CONFIRMED_UNDER_DECLARED_SAMPLING_ASSUMPTIONS' if evidence['all_primary_arithmetic_gates_pass'] else
            'STATISTICAL_EVIDENCE_BUT_REGRESSION_GATE_FAILED' if evidence['statistical_evidence_but_regression_gate_failed'] else 'NOT_CONFIRMED')
    return dict(schema='hepta-fit53-primary64-family-v1',status=status,conditional_statistics=evidence,
        historical_GEN_selection_separate=True,empirical_threshold_description='No observed primary D below represented -0.05; not D>=0.',
        descriptions=descriptions,lineage=lineage,costs=cost,observation_pin=C.pin(observation_raw),
        production_adoption=False,whole_family_completed=True),observation_raw


if __name__=='__main__':
    started=time.monotonic();work={}
    def budget():
        if time.process_time()>110 or time.monotonic()-started>135:raise TimeoutError('family110CPU/135wall')
    result,raw=evaluate(Path(sys.argv[1]),work,budget)
    result.update(work=work,self_cpu_before_final=time.process_time(),wall_before_final=time.monotonic()-started)
    C.put(Path(sys.argv[1])/'FAMILY_OBSERVATIONS.f64',raw)
    C.record(Path(sys.argv[1])/'FAMILY_RESULT.json',result)
