"""Extract the original sealed first divergence; no new inference or sampling."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np

ROOT=Path('/home/qian-qi/hepta-belief-joint-7b12-v1.verified/full_scientific_evidence')
OUT=Path('/home/qian-qi/hepta-belief-joint-7b12-analysis/results/CASE37_LP_NEGATIVE.json')

def gz(path):return json.loads(gzip.decompress(path.read_bytes()))

def main():
    folder=ROOT/'confirmation/37';physical=gz(folder/'physical.json.gz')
    worlds=json.loads((ROOT/'confirmation/worlds.json').read_bytes());world=next(r for r in worlds if r['world_index']==37)
    with np.load(folder/'full_forwards.npz',allow_pickle=False) as file: pred={k:file[k] for k in file.files}
    laws={law:gz(folder/law/'law_graph.json.gz') for law in ('learned','independent')}
    cases=[]
    for law in ('learned','independent'):
        parent=gz(folder/law/'parent.json.gz');candidate=gz(folder/law/'lp49.json.gz')
        index,mass=max(candidate['first_hit_nodes'],key=lambda r:F(r[1]))
        cases.append({'law':law,'arm':'lp49','world_index':37,'world_id':world['world_id'],
            'selection':'post-hoc minimum single-world LP mean gain; highest-mass saved first-hit node',
            'first_hit_state_index':index,'selected_first_hit_mass':mass,
            'all_first_hits':candidate['first_hit_nodes'],'state':physical['states'][index],
            'legal':physical['masks'][index],'parent_probability':float(pred['parent_belief'][index]),
            'candidate_probability':float(pred['lp49_belief'][index]),
            'parent_action':int(pred['parent_actions'][index]),'candidate_action':int(pred['lp49_actions'][index]),
            'parent_q':pred['parent_q'][index].tolist(),'candidate_q':pred['lp49_q'][index].tolist(),
            'bank7':float(pred['parent_bank'][index,7]),'guard_q_interval':pred['bounds'][index].tolist(),
            'learned_law_posterior':laws['learned']['posterior'][index],
            'independent_law_posterior':laws['independent']['posterior'][index],
            'metrics':{k:{'parent':parent[k],'candidate':candidate[k],
                'delta':str(F(candidate[k])-F(parent[k])),'delta_float':float(F(candidate[k])-F(parent[k]))}
                for k in ('mean','cvar95','calls','fees','completion','brier')},
            'full_forward_payload_sha256':hashlib.sha256((folder/'full_forwards.npz').read_bytes()).hexdigest()})
    result={'source':'original complete sealed confirmation evidence','new_Actor_forwards':0,'new_entropy':0,'cases':cases}
    with OUT.open('x') as stream:json.dump(result,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
