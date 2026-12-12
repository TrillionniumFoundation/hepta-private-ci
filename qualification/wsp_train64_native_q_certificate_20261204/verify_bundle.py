"""Verify this archive and exact stored-witness arithmetic; no model replay."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import tarfile


def sha(b):return hashlib.sha256(b).hexdigest()


def main():
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'MANIFEST.json').read_text())
    for e in manifest['files']:
        b=(root/e['path']).read_bytes();assert len(b)==e['bytes'] and sha(b)==e['sha256'],e['path']
    with tarfile.open(root/'feature_reader/stage-v3.tar.xz','r:xz') as t:
        members={x.name:x for x in t.getmembers()}
        assert all(x.isfile() for x in members.values())
        plan=json.loads(t.extractfile('STAGE_PLAN.json').read())
        for e in plan['files']:
            b=t.extractfile(e['path']).read();assert len(b)==e['bytes'] and sha(b)==e['sha256'],e['path']
        model=json.loads(t.extractfile('artifacts/TRAINED_MODEL.json').read())
    theta=[v for a in range(3) for v in model['network']['w2'][a]+[model['network']['b2'][a]]]
    theta=[F.from_float(x) for x in theta]
    primary=json.loads((root/'primary/RESULT.json').read_text())
    assert primary['certified_bounded_class_infeasible'] and primary['states']==29215
    assert primary['action_constraints']==22056 and primary['model_calls']==0 and not primary['candidate_created']
    native=json.loads((root/'native_domain/RESULT.json').read_text())
    assert native['status']=='COMPLETED' and native['optimizer_calls']==1 and native['model_calls']==0
    assert native['unique_constraints']==20924 and native['discarded_ambiguous_constraints']==1132
    assert native['original_map_native_impossible'] and native['unique_target_native_impossible']
    assert not native['masked_existing_witness_sufficient']
    certificates=[]
    for name,expected in [('ORIGINAL_MAP_NATIVE_CERTIFICATE.json',True),('MASKED_EXISTING_WITNESS.json',False),('UNIQUE_NATIVE_CERTIFICATE.json',True)]:
        c=json.loads((root/'native_domain'/name).read_text())
        s=[F(x) for x in c['stationarity']];residual=sum(abs(x) for x in s)
        shift=sum(x*y for x,y in zip(s,theta))
        k=F(c['objective'])-shift-1000000*residual
        allowance=sum(F(row['y'])*(F(1,2**20)+row['native_score_error_terms']*F(1,2**18)) for row in c['action_support'])
        assert residual==F(c['stationarity_l1']) and shift==F(c['absolute_coordinate_shift'])
        assert k==F(c['K_absolute_domain']) and allowance==F(c['weighted_native_roundoff_and_margin_allowance'])
        assert k-allowance==F(c['strict_contradiction']) and (k>allowance)==expected
        if name.startswith('UNIQUE'):assert c['all_supported_states_unique']
        certificates.append({'name':name,'contradiction':float(k-allowance)})
    independent=json.loads((root/'independent/v2/RESULT.json').read_text())
    assert independent['status']=='PASS'
    failed=json.loads((root/'independent/v1/RESULT.json').read_text())
    assert failed['status']=='FAIL'
    print(json.dumps({'status':'PASS','manifest_files':len(manifest['files']),'embedded_input_members_verified':len(plan['files']),
                      'stored_exact_certificate_arithmetic':certificates,'native_model_reexecuted':False,
                      'full_graph_independent_reexecution_performed_by_this_verifier':False,'new_model_calls':0}))


if __name__=='__main__':main()
