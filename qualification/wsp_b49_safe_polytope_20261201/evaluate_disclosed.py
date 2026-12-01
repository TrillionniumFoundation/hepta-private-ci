"""One untuned migration diagnosis of the sealed B49 checkpoint on old 128 worlds."""
from fractions import Fraction as F
import gzip
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import sys
import time
import zipfile

import numpy as np

from verify import values


def run(original, candidate_file, old_archive, sign_archive, output):
    start=time.process_time();output.mkdir(exist_ok=False)
    assert hashlib.sha256(candidate_file.read_bytes()).hexdigest()=='5868f3ed9ea1a3c3a14999f6f03b2c848cdaae2e2b2ececb259005e448db3827'
    assert hashlib.sha256(old_archive.read_bytes()).hexdigest()=='5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca'
    assert hashlib.sha256(sign_archive.read_bytes()).hexdigest()=='0a46f8dea913d6de2f690cc348966aef046d3e3a6cb730f8e084936c8d652bfc'
    sys.path.insert(0,str(original/'authenticated_v1/044/outer/source/reference'))
    import data_contract as dc
    import value_graph as vg
    head=dc.head(json.loads(gzip.decompress(candidate_file.read_bytes())))
    rows=[]
    with zipfile.ZipFile(old_archive) as z:
        observations=[json.loads(line) for line in z.read('repair/confirmation/OBSERVATIONS.jsonl').decode().splitlines()]
        assert len(observations)==128
        old_statistics=json.loads(z.read('repair/confirmation/RESULT.json'))['statistics']
        for observation in observations:
            ordinal=observation['ordinal'];prefix=f'repair/confirmation/world_{ordinal:03}/'
            raw=gzip.decompress(z.read(prefix+'graph.private.json.gz'))
            assert hashlib.sha256(raw).hexdigest()==observation['graph_sha256']
            graph=json.loads(raw)
            with np.load(BytesIO(z.read(prefix+'arrays.private.npz')),allow_pickle=False) as a:
                hidden=a['hidden'].copy();old_actions=a['KEEP_actions'].copy();old_scores=a['KEEP_scores'].copy()
            new_scores=vg.strict_scores(head,hidden)[0]
            assert new_scores[:,:4].tobytes()==old_scores[:,:4].tobytes()
            actions=np.where(graph['masks'],new_scores,-np.inf).argmax(1)
            old=values(graph,old_actions);new=values(graph,actions)
            negative_advantages=0
            for i,a in enumerate(actions):
                q=F(graph['terminal'][i][int(a)]) if a in (0,4,5) else sum((F(w)*(old[j]-F(fee)) for w,j,fee in graph['edges'][i][int(a)-1]),F(0))
                negative_advantages+=int(q<old[i])
            gain=new[graph['initial']]-old[graph['initial']]
            row={'ordinal':ordinal,'domain':observation['domain'],'states':len(hidden),
                'graph_sha256':observation['graph_sha256'],'exact_initial_gain':str(gain),'gain':float(gain),
                'changed_actions':int(np.sum(actions!=old_actions)),
                'nonterminal_selection_changes':sum(int(a!=b and (a in (1,2,3) or b in (1,2,3))) for a,b in zip(old_actions,actions)),
                'negative_KEEP_advantage_states':negative_advantages,
                'strictly_worse_value_states':sum(a<b for a,b in zip(new,old))}
            rows.append(row)
            np.savez_compressed(output/f'world_{ordinal:03}.private.npz',actions=actions,values=np.asarray([float(v) for v in new]))
    with zipfile.ZipFile(sign_archive) as z:sign_statistics=json.loads(z.read('quality/RESULT.json'))['statistics']
    statistics={}
    for domain in ('IID','OOD'):
        selected=[r for r in rows if r['domain']==domain];assert len(selected)==64
        gains=[r['gain'] for r in selected]
        statistics[domain]={'n':64,'mean_gain':math.fsum(gains)/64,'wins':sum(v>0 for v in gains),
            'ties':sum(v==0 for v in gains),'losses':sum(v<0 for v in gains),'minimum_gain':min(gains),
            'maximum_gain':max(gains),'declines_exceeding_005':sum(v<-.05 for v in gains),
            'negative_KEEP_advantage_states':sum(r['negative_KEEP_advantage_states'] for r in selected),
            'strictly_worse_value_states':sum(r['strictly_worse_value_states'] for r in selected),
            'nonterminal_selection_changes':sum(r['nonterminal_selection_changes'] for r in selected)}
    result={'status':'COMPLETE_FROZEN_B49_DISCLOSED_MIGRATION_DIAGNOSTIC','worlds':128,
        'states':sum(r['states'] for r in rows),'candidate_sha256':hashlib.sha256(candidate_file.read_bytes()).hexdigest(),
        'statistics':statistics,'previously_published_Q147_comparators':old_statistics,
        'previously_published_native_SIGN_comparator':{d:sign_statistics[d]['NATIVE_INTERVAL_SIGN'] for d in ('IID','OOD')},
        'comparison_provenance':'Historical comparator aggregates are copied from their SHA-authenticated completed archives, not new executions',
        'new_readout_work':vg.WORK,'new_exact_policy_DPs':256,'new_worlds':0,'new_training_steps':0,
        'candidate_or_gate_tuning':False,'new_independent_quality_claim':False,'production_adoption':False,
        'cpu_seconds':time.process_time()-start}
    (output/'OBSERVATIONS.private.json').write_text(json.dumps(rows,indent=2)+'\n')
    (output/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'statistics':statistics,'cpu_seconds':result['cpu_seconds']}),flush=True)


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
