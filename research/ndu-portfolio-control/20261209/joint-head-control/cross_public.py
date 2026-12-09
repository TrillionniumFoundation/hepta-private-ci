"""Prospective transfer of one trained output-head direction over every original public condition."""
from collections import defaultdict
import copy
import itertools
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np
from scipy.special import log_softmax
import torch
from collect_tree import keep_archive
from deploy_full import compile_table
from history_only_controller_v1.forward import complete_history_path,file_sha,write_json
from proper_joint_training_v1.data import TargetTable,fraction
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from run_intervention import configure_model,seeds

RATES=np.array([50.,50/9,.5])
ARMS=('original','trained')


def continuous(a,b):
    return sum(float(np.mean(((a[k].astype(float)-b[k])/scale)**2)) for k,scale in [('audio',32767),('video',255),('image',255)])


def distribution(a,b):
    d=continuous(a,b)
    mism=int(np.count_nonzero(a['text']!=b['text']))
    return np.exp(-(d+np.arange(3)[:,None])*RATES[None,:]).mean(1),mism


def probs(x,y):
    p=np.dot(x[0],y[0]);q=np.dot(x[1],y[1])
    return np.array([p*q,p*(1-q)+q*(1-p),(1-p)*(1-q)])


def recursive(rows,terminal):
    ids=defaultdict(list)
    for i,(r,_,_) in enumerate(rows):
        path=tuple(tuple(z) for z in r['history_word'])
        for k in range(len(path)+1):ids[path[:k]].append(i)
    values={}
    for h in sorted(ids,key=len,reverse=True):
        js=ids[h]
        action={r['history_word'][len(h)][0] if len(h)<len(r['history_word']) else 'stop' for r,_,_ in (rows[i] for i in js)}
        assert len(action)==1
        if action=={'stop'}:values[h]=float(np.mean(terminal[js]))
        else:
            z=sum(len(ids[ch])*v for ch,v in values.items() if ch[:-1]==h and ch[-1][0] in action)/len(js)
            values[h]=z/(1+z/16)
    return 1/values[()]


def score(rows,labels,weight,tt):
    cross=rb_cross=0.
    for (r,a,p),(s,b,q) in itertools.combinations(rows,2):
        k,m=distribution(a,b);cross+=k[m];rb_cross+=k@probs(p,q)
    n=len(rows);den=n*(n-1)/2
    target=[];rb_target=[];stop=[];stop_rb=[];ll=[]
    for r,a,p in rows:
        z=[];zz=[];v=[];vv=[];ce=[]
        for b in labels:
            k,m=distribution(a,b)
            i,j=b['text']
            pa,pb=p[0][i],p[1][j]
            ps=np.array([pa*pb,pa*(1-pb)+(1-pa)*pb,(1-pa)*(1-pb)])
            inverse=1/(1+k+(190-r['service_account']['spent_service_credits'])/760)
            z.append(k[m]);zz.append(k@ps);v.append(inverse[m]);vv.append(inverse@ps)
            ce.append(-math.log(pa)-math.log(pb))
        target.append(weight@z);rb_target.append(weight@zz);stop.append(weight@v);stop_rb.append(weight@vv);ll.append(weight@ce)
    return {'R_U':float(tt+cross/den-2*np.mean(target)),'R_RB':float(tt+rb_cross/den-2*np.mean(rb_target)),
            'text_NLL':float(np.mean(ll)),'U_plugin':recursive(rows,np.array(stop)),'U_RB_plugin':recursive(rows,np.array(stop_rb))}


def main(t,retained,work):
    plan=json.loads((work/'CROSS_PUBLIC_PLAN.json').read_bytes())
    study=t/'joint-head-control-v1';trained_file=study/'native-gain-deployment-v1/TRAINED_HEAD.pt'
    assert file_sha(study/'solved-v2/FIT.json')==plan['fit_sha'] and file_sha(trained_file)==plan['head_sha']
    data=TargetTable(retained/'original-data/qualification')
    assert file_sha(data.root/'POSTERIOR.json')==plan['posterior_sha']
    treeplan=json.loads((t/'PLAN.json').read_bytes())
    orig,_=configure_model(retained,treeplan);fit=copy.deepcopy(orig)
    delta=torch.load(trained_file,weights_only=True,map_location='cpu')
    assert tensor_digest(orig.state_dict())==delta['ancestor_model_sha256']
    fit.load_state_dict({**orig.state_dict(),**delta['parameters']},strict=True)
    models=dict(zip(ARMS,[orig,fit]))
    raw=json.loads((study/'solved-v2/FIT-POLICY.json').read_bytes())
    canon={'best_static_word':[],'complete_empirical_policy_on_observed_nodes':raw}
    full=data.post['groups'];fit_id=data.projections[(15,0)]['group_id']
    templates=[read_observation(data.root/f'templates/config-{i:03d}/media')[0] for i in range(64)]
    gram=np.array([[next(k[m] for k,m in [distribution(a,b)]) for b in templates] for a in templates])
    out=work/'actual';out.mkdir(exist_ok=False)
    results=[];reps=plan['reps'];states={k:tensor_digest(v.state_dict()) for k,v in models.items()}
    for i,g in enumerate(full):
        assert shutil.disk_usage(work).free>8*2**30
        gid=g['group_id'];m=g['mask'];proj=data.projections[m,g['config_ids'][0]]
        assert proj['group_id']==gid
        public={k:torch.from_numpy(v.copy())[None] for k,v in data.npz(proj['path']).items()}
        poi=compile_table(canon,'feedback',public,file_sha(study/'solved-v2/FIT-POLICY.json'))
        ids=[s['representative_config_id'] for s in g['observable_law']]
        mass=np.array([float(fraction(s['weight'])) for s in g['observable_law']])
        tt=float(mass@gram[np.ix_(ids,ids)]@mass)
        evaluated={k:[] for k in ARMS}
        with tempfile.TemporaryDirectory(dir=work) as temp:
            d=Path(temp);policy=d/'POLICY.json';write_json(policy,poi.payload())
            for j in range(reps):
                stream=seeds(plan,'prospective-public',i,j)
                for k in ARMS:
                    path=d/f'rep-{j:02d}'/k
                    with torch.no_grad():
                        _,rec=complete_history_path(models[k],public,poi,policy,stream,path,{'study':plan['study'],'arm':k,'public_index':i})
                    obs,pins=read_observation(path/'media');assert pins==rec['media_sha256']
                    raw_logits=torch.load(path/'RAW_DECODER.pt',weights_only=True,map_location='cpu')['text']
                    ps=[np.exp(log_softmax(z.numpy().ravel())) for z in raw_logits]
                    evaluated[k].append((rec,obs,ps))
                a,b=(evaluated[k][-1] for k in ARMS)
                assert a[0]['history_word']==b[0]['history_word'] and all(np.array_equal(a[1][v],b[1][v]) for v in ('audio','image','video'))
            scores={k:score(rows,[templates[x] for x in ids],mass,tt) for k,rows in evaluated.items()}
            fields={v:scores['trained'][v]-scores['original'][v] for v in scores['trained']}
            record={'group':gid,'input_sha256':g['public_sha256'],'mask':m,'prior':g['input_mass'],'calibration':gid==fit_id,
                    'scores':scores,'trained_minus_original':fields,'paired_seeds':reps}
            write_json(d/'SCORE.json',record)
            record['archive']=keep_archive(d,out/f'group-{i:03d}.tar.gz')
        write_json(out/f'group-{i:03d}.json',record);results.append(record)
        if i%40==39:print('finished',i+1,flush=True)
    assert len(results)==560 and sum(r['calibration'] for r in results)==1
    assert all(tensor_digest(v.state_dict())==states[k] for k,v in models.items())
    def describe(rows):
        w=np.asarray([float(fraction(v['prior'])) for v in rows]);p=w/w.sum()
        differences={f:np.array([r['trained_minus_original'][f] for r in rows]) for f in rows[0]['scores']['trained']}
        # Each group is an independent bounded block. For paired unbiased conditional MMD, target self term cancels,
        # and [0,1] cross/target kernels imply the difference of per-group observations lies in [-3,3].
        return {'group_count':len(rows),'prior':w.sum(),'effective_group_count':float(1/(p@p)),
                'weighted_trained_minus_original':{k:float(p@v) for k,v in differences.items()},
                'risk_95_hoeffding_halfwidth':float(6*np.sqrt(np.log(40)*(p@p)/2)),
                'group_direction_raw_risk':{'positive':int((differences['R_U']>1e-13).sum()),'negative':int((differences['R_U']< -1e-13).sum())}}
    masks={str(i):describe([g for g in results if g['mask']==i]) for i in range(1,16)}
    final={'all':describe(results),'outside_calibration':describe([g for g in results if not g['calibration']]),'mask':masks,
        'actual_paths':560*reps*2,'actual_physical_media':560*reps*8,'paired_seeds':560*reps,
        'raw_files':sum(r['archive']['members'] for r in results),'raw_bytes':sum(r['archive']['raw_bytes'] for r in results),
        'archive_bytes':sum(r['archive']['bytes'] for r in results)}
    write_json(out/'RESULT.json',final);print(final['outside_calibration'],flush=True)


if __name__=='__main__':main(*(Path(v) for v in sys.argv[1:]))
