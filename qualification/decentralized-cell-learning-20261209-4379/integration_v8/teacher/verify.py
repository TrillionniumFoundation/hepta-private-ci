"""Digest and invariance checks only. Does not load a model or execute any binary."""
from pathlib import Path
import hashlib,base64,json,math
root=Path(__file__).resolve().parent
def get(f):return json.loads((root/(f+'.json')).read_text())
def sha(data):return hashlib.sha256(data).hexdigest()
def check():
    assert sha((root/'plan.json').read_bytes())=='1c7a2febb37544845c8764f603e2c5edd973ce3f4d0a0a1d8a2b890f95427f37'
    manifest=get('manifest')
    samples=[set(z[s])for z in manifest['ids'].values()for s in ('train','dev','test')]
    assert sum(map(len,samples))==len(set.union(*samples))==87
    main=get('transfer')
    assert main['scores']['gs']==main['scores']['iterative_mse']==main['scores']['q24']
    assert sum(x['metrics']['gs']['decisions']for x in main['domains'].values())==5090
    assert sum(x['metrics']['gs']['tool_n']for x in main['domains'].values())==2787
    stats=get('federated')
    assert sum(v['profiles'] for v in stats.values())==51
    for dom,v in stats.items():
        assert v['flips']==0 and v['permutation_agrees']
        assert v['norm_diff']<v['analytical_rounding_bound']
        assert abs(get('modes')['domains'][dom]['gain/192']-main['domains'][dom]['metrics']['gs']['score'])<1.e-10
        assert get('timefit')[dom]['methods']['direct']['decision_sha']==get('timefit')[dom]['methods']['ridge']['decision_sha']
        assert all(x['pcg_1e-7']['different']==0 for x in get('krylov')[dom]['times'])
        assert get('modes_dev')[dom]['training']['max_reconstruction_difference']<1.e-9
    assert get('growth')['summary']['any_drop']==3
    assert sum(get('replay')['min_revoke_count'].values())==437
    assert get('replay')['total_checked']==67*2**14
    srv=get('hia/service')
    ref=srv['quevaluate']['response']['response']['result']
    assert get('hia/cost_summary')['original_sha256']==ref['full_cost_ledger']['sha256']
    assert not ref['adopted'] and ref['outcome']=='unchanged'
    assert sha((root/'hia/meas.json').read_bytes())==ref['measurements']['sha256']
    assert sha(base64.b64decode((root/'hia/native.b64').read_bytes(),validate=True))==ref['candidate_artifact']['sha256']
    assert get('hia/native_run')['totals']['hits']==4375
    assert get('hia/native_run')['totals']['calls']==sum(x['time']['calls']for x in get('support_result').values())==4419
    assert get('hia/native_run')['totals']['default_calls']==9138
    print('Verified frozen reader, Q30, three optimizers, circuit and HIA records')
if __name__=='__main__':check()
