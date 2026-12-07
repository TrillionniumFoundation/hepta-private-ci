"""Verify one original confirmation artifact; never fit, rerun or fill a seed."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def verify(seed, artifact, result_folder, work, confirmation):
    entry=work/'qualification/hcsn_continuation_20261207/clock_sensitivity'
    sys.path.insert(0,str(entry))
    from study_v2 import ARMS, PROFILES, CONFIRMATION_POPS, check_protocol
    from robust_head import EVAL_CONDITIONS
    from directional_head import predict
    protocol=entry/'fresh_v2/PROTOCOL.json'
    check_protocol(protocol)
    receipt=json.loads((artifact/'SUBSET_RECEIPT.json').read_text())
    assert receipt['status']=='VERIFIED_DECLARED_SUBSET'
    assert receipt['source_identity_verified'] and receipt['exact_version_verified']
    assert receipt['http_length_and_manifest_hash_verified']
    assert sha(artifact/'hepta-execution-manifest.json')==receipt['manifest']['sha256']
    record=next(x for x in receipt['files'] if x['name']=='evidence.tar.gz')
    body=(artifact/'evidence.tar.gz').read_bytes()
    assert len(body)==record['bytes'] and hashlib.sha256(body).hexdigest()==record['sha256']
    result=json.loads((result_folder/'result.json').read_text())
    assert result['experiment_succeeded'] and result['exit_code']==0 and result['model_seed']==seed
    assert result['evidence_sha256']==record['sha256'] and result['evidence_bytes']==len(body)
    assert not result['fit_performed'] and not result['selection_performed']
    allowed={f'seed_{seed}/{name}' for name in ('START.json','EVALUATION.json','MANIFEST.json')}
    allowed.update(f'seed_{seed}/{kind}_{pop}.npz' for kind in ('population','predictions') for pop in CONFIRMATION_POPS)
    confirmation.mkdir(parents=True,exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(body),mode='r:gz') as archive:
        members=archive.getmembers()
        files=[m.name for m in members if m.isfile()]
        assert len(files)==len(allowed) and set(files)==allowed
        assert all(m.isfile() or (m.isdir() and m.name==f'seed_{seed}') for m in members)
        assert all(not (confirmation/name).exists() for name in allowed)
        archive.extractall(confirmation,filter='data')
    folder=confirmation/f'seed_{seed}'
    manifest=json.loads((folder/'MANIFEST.json').read_text())
    assert set(manifest)=={Path(p).name for p in allowed}-{'MANIFEST.json'}
    assert all(sha(folder/name)==digest for name,digest in manifest.items())
    assert sha(folder/'MANIFEST.json')==result['manifest_sha256']
    assert sha(folder/'EVALUATION.json')==result['evaluation_sha256']
    start=json.loads((folder/'START.json').read_text())
    assert start['protocol_sha256']==sha(protocol)==result['protocol_sha256']
    assert start['global_seal_sha256']==result['global_seal_sha256']
    assert start['model_seed']==seed and not start['fit_or_selection_performed']
    head_root=work.parent/'frozen_heads'
    assert sha(head_root/'GLOBAL_SEAL.json')==start['global_seal_sha256']
    global_seal=json.loads((head_root/'GLOBAL_SEAL.json').read_text())
    assert sha(head_root/f'heads_{seed}.npz')==start['frozen_head_sha256']==global_seal['head_sha256'][str(seed)]
    heads=np.load(head_root/f'heads_{seed}.npz',allow_pickle=False)
    evaluation=json.loads((folder/'EVALUATION.json').read_text())
    assert evaluation['encoder_calls']==630 and evaluation['head_rows']==1512
    assert evaluation['paired_encoder_calls']==84 and evaluation['total_encoder_calls']==714
    assert not evaluation['fit_performed'] and not evaluation['selection_performed']
    rows=evaluation['rows']
    index={(r['population'],r['condition'],r['arm'],r['profile'],r['head']):r for r in rows}
    assert len(index)==1512
    expected={(pop,condition,repeat,profile) for pop in CONFIRMATION_POPS for condition in EVAL_CONDITIONS
              for repeat in range(3) for profile in ('half_euler_native','legacy_native_x2')}
    paired=evaluation['paired_cost_rows']
    assert len(paired)==84 and {(r['population'],r['condition'],r['repeat'],r['profile']) for r in paired}==expected
    assert all(r['arm']=='hcsn' and r['features_bitwise_equal'] and r['encoder_seconds']>0 for r in paired)
    error,count,clocks,head_error=0.,0,[],0.
    for pop in CONFIRMATION_POPS:
        archive=np.load(folder/f'predictions_{pop}.npz',allow_pickle=False)
        f,p,target,old=(archive[k] for k in ('features','predictions','targets','archived_predictions'))
        assert f.shape==(5,7,9,512,24) and p.shape==(5,7,9,2,512)
        assert target.shape==(7,512) and old.shape==(7,9,2,512)
        assert all(np.isfinite(a).all() for a in (f,p,target,old))
        for pi,profile in enumerate(PROFILES):
            for ai,arm in enumerate(ARMS):
                for hi,head in enumerate(('ordinary','stable')):
                    for ci,condition in enumerate(EVAL_CONDITIONS):
                        prefix=f'{profile}__{arm}__'
                        replay=predict(f[pi,ci,ai],heads[prefix+head],heads[prefix+'center'],heads[prefix+'scale'])
                        head_error=max(head_error,float(abs(replay-p[pi,ci,ai,hi]).max()))
                        mse=float(np.mean((p[pi,ci,ai,hi]-target[ci])**2))
                        error=max(error,abs(mse-index[(pop,condition,arm,profile,head)]['mse']))
                        count+=1
                    for pair,(ci,fi) in enumerate(((0,4),(4,5),(5,6))):
                        clocks.append({'population':pop,'model_seed':seed,'profile':profile,'arm':arm,'head':head,'pair':pair,
                            'feature_difference':float(np.linalg.norm(f[pi,ci,ai]-f[pi,fi,ai],axis=1).mean()),
                            'output_difference':float(abs(p[pi,ci,ai,hi]-p[pi,fi,ai,hi]).mean())})
        for ci,condition in enumerate(EVAL_CONDITIONS):
            for ai,arm in enumerate(ARMS):
                for hi,head in enumerate(('prior_ridge','cap1000')):
                    mse=float(np.mean((old[ci,ai,hi].astype(float)-target[ci])**2))
                    error=max(error,abs(mse-index[(pop,condition,arm,'archived_legacy32',head)]['mse']))
                    count+=1
    assert count==1512 and error<=1e-14 and head_error<=1e-9
    output={'seed':seed,'scope':'verified original shard; incomplete six-seed qualification is not passed',
        'provider_request_id':receipt['request']['provider_request_id'],
        'source_sha256':receipt['request']['source_sha256'],'kernel_id':receipt['request']['kernel_id'],
        'protocol_sha256':sha(protocol),'global_seal_sha256':start['global_seal_sha256'],
        'evidence_sha256':record['sha256'],'evidence_bytes':record['bytes'],
        'subset_receipt_sha256':sha(artifact/'SUBSET_RECEIPT.json'),
        'manifest_sha256':sha(folder/'MANIFEST.json'),'evaluation_sha256':sha(folder/'EVALUATION.json'),
        'population_sha256':{str(pop):sha(folder/f'population_{pop}.npz') for pop in CONFIRMATION_POPS},
        'reconstructed_mse_count':count,'reconstruction_max_error':error,
        'frozen_head_replay_max_error':head_error,
        'encoder_calls':714,'new_encoder_calls':0,'new_head_fits':0,
        'backend':start['backend'],'evaluation_seconds':evaluation['seconds']}
    write(confirmation/f'VERIFIED_{seed}.json',output)
    write(confirmation/f'CLOCK_{seed}.json',{'rows':clocks})
    print(json.dumps(output),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--seed',required=True,type=int)
    for name in ('artifact','result-folder','work','confirmation'):
        parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args()
    verify(args.seed,args.artifact,args.result_folder,args.work,args.confirmation)
