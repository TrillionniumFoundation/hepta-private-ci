"""Deploy both frozen integer policies and measure the distributions of actual deliveries."""
import json
import math
import statistics
import sys
from pathlib import Path
import numpy as np
import torch
from compile_policy import compile_policy
from history_only_controller_v1.forward import complete_history_path,file_sha,write_json
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from proper_joint_data_v1.frozen.joint_kernel_v4 import kernel
from run_intervention import configure_model,seeds


def run(root,retained,out):
    plan=json.loads((root/'PLAN.json').read_bytes())
    cert=root/'ACTIVE_BUDGET_RESULTS.json'
    assert file_sha(cert)=='53e16fdbf2555617039621fbed44296782fd8fc87fa95821f9e0a36a9c0b6b06'
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    cp="ab33330f56cf8334cb8c54b949baa30246220db65a6b2794eefbbb5caf2e0883"
    model,_=configure_model(retained,{"ancestor":"hepta-17-32","checkpoint_sha256":cp})
    data=retained/'original-data/qualification'
    source=data/'public/mask-15/config-000.npz'
    files=json.loads((data/'ALL_FILES.json').read_bytes())['files']
    assert file_sha(source)==files['public/mask-15/config-000.npz']['sha256']
    with np.load(source,allow_pickle=False) as p:public={k:torch.from_numpy(p[k].copy())[None] for k in p.files}
    out.mkdir(exist_ok=False)
    programs={}
    for name,expected in [('feedback','098385322477b580f7688176f6d56b7ee7ffb3ce3ea252798cc1515c9d4b315c'),('static','38ac851e7ec569b1154c865dd8d6cc806aade67584afa95024a518957679ced4')]:
        policy=compile_policy(cert,tensor_digest(public),comparator=name=='static')
        assert policy.sha256==expected
        f=out/f'POLICY-{name}.json';write_json(f,policy.payload());programs[name]=(policy,f)
    initial=tensor_digest(model.state_dict())
    records=[];target=None
    for n in range(128):
        block=out/f'block-{n:03d}'
        outputs={name:[] for name in programs}; bits=[];choices={name:[] for name in programs}
        for rep in range(2):
            first=[]
            stream=seeds(plan,'direct-test',n,rep)
            for name,(policy,file) in programs.items():
                dest=block/f'rep-{rep}'/name
                with torch.no_grad():
                    _,receipt=complete_history_path(model,public,policy,file,stream,dest,{"checkpoint":cp,"certificate":file_sha(cert),"study":plan["study"],"arm":name})
                assert receipt['service_account']['spent_service_credits']==130
                assert [v[0] for v in receipt['history_word']][0]=='shared'
                bit=receipt['history_word'][0][1]; act=receipt['history_word'][1][0]
                assert act in {'text','audio'}
                decision=json.loads((dest/'DECISION-01.json').read_bytes())
                assert decision['action']==act
                if not decision['draw']['deterministic_row']:
                    num=int(decision['draw']['random_integer']);cumulative=0
                    for action in decision['legal_actions']:
                        cumulative+=int(decision['probability_numerators'][action])
                        if num<cumulative:break
                    assert action==act
                first.append((bit,file_sha(dest/'CORE-00.pt')))
                obs,hashes=read_observation(dest/'media');assert hashes==receipt['media_sha256']
                outputs[name].append(obs);choices[name].append(act)
            assert first[0]==first[1]
            bits.append(first[0][0])
        if target is None:target,_=read_observation(data/'templates/config-000/media')
        row={'n':n,'bits':bits,'actions':choices,'scores':{}}
        for name,(left,right) in outputs.items():
            t=[kernel(y,target) for y in [left,right]];k=kernel(left,right)
            row['scores'][name]={'target':t,'cross':k,'unbiased_R':k-t[0]-t[1]+1}
        records.append(row)
        write_json(block/'BLOCK.json',row)
    summary={}
    for name in programs:
        s=[r['scores'][name]['unbiased_R'] for r in records]
        observed=[(bit,1/(1+y)) for row in records for bit,y in zip(row['bits'],row['scores'][name]['target'])]
        counts=[sum(b==j for b,v in observed) for j in (0,1)]
        a=[sum(v for bit,v in observed if bit==j)/counts[j] for j in (0,1)]
        z=sum(count*v/(1+v/4) for count,v in zip(counts,a))/len(observed)
        W=z/(1+z/8)
        c=3*math.sqrt(math.log(2/.05)/(2*len(s)))
        # Joint over the two bit statistics and the bit probability in this policy.
        h=math.sqrt(math.log(6/.05)/(2*len(observed)))
        w_half=(324/361)*(64/81+32/1539)*h
        R=statistics.mean(s)
        summary[name]={'actual_audio_selections_by_bit':[sum(int(act=='audio') for row in records for bit,act in zip(row['bits'],row['actions'][name]) if bit==j) for j in (0,1)],
                       'prefix_count_by_bit':counts,'joint_R':R,'R_95_interval':[max(0.,R-c),min(2.,R+c)],
                       'recursive_inverse_W':W,'recursive_U':1/W,'W_95_interval':[W-w_half,W+w_half],
                       'marginal_intervals_each_95pct':True,'fit_cap':.644,'separate_uniform_true_cap_established':bool(R+c<=.644)}
    diff=[r['scores']['static']['unbiased_R']-r['scores']['feedback']['unbiased_R'] for r in records]
    mean=statistics.mean(diff);half=6*math.sqrt(math.log(2/.05)/(2*len(diff)))
    assert tensor_digest(model.state_dict())==initial
    files={p.relative_to(out).as_posix():{'bytes':p.stat().st_size,'sha256':file_sha(p)} for p in sorted(out.rglob('*')) if p.is_file()}
    assert sum(k.endswith('/PATH.json') for k in files)==512 and sum('/media/' in k for k in files)==2048
    write_json(out/'ORIGINALS.json',files)
    write_json(out/'BLOCK_RECORDS.json',records)
    write_json(out/'RESULT.json',{'study':plan['study'],'status':'complete','new_models_fitted':0,'paths':512,'media':2048,
        'raw_originals':len(files),'raw_bytes':sum(v['bytes'] for v in files.values()),'index_sha':file_sha(out/'ORIGINALS.json'),
        'policy_summary':summary,'actual_static_minus_feedback_risk':mean,'static_minus_feedback_R_95_interval':[mean-half,mean+half],
        'original_paired_block_SE_descriptive':statistics.stdev(diff)/math.sqrt(len(diff))})

if __name__=='__main__':
    run(*(Path(p) for p in sys.argv[1:]))
