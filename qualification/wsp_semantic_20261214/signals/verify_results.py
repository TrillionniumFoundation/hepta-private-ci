"""Read-only audit of published aggregate claims, selection rules, and file hashes."""
from pathlib import Path
import json,hashlib,math

ROOT=Path(__file__).resolve().parent
SOURCE='0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25'
load=lambda name:json.loads((ROOT/name).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
def near(a,b):assert math.isclose(a,b,rel_tol=1.e-10,abs_tol=1.e-10),(a,b)
def grid(g):
    assert len(g)==12
    assert [(z['lag'],z['fee'])for z in g]==[(l,f)for l in [1,250,1000]for f in [0,.1,.25,.5]]
    for z in g:
        n=z['call']+z['put'];m=z['missing'];assert 0<=m<=n
        assert z['lo']<=z['hi']+1.e-10
        assert abs(z['lo'])<=4*n+1.e-10 and abs(z['hi'])<=4*n+1.e-10
        assert 8*(15/16)**3*m-1.e-10<=z['hi']-z['lo']<=8*m+1.e-10
        assert z['worst_cash']<=z['cash']+1.e-10 and z['worst_lo']<=z['lo']+1.e-10
        assert z['passed']==(m==0 and min(z['worst_cash'],z['worst_lo'])>1.e-10)

def utility(row,cost):
    g=row['C']['policy'];return g[5]['lo']if cost=='nominal'else min(g[j]['lo']for j in [3,7,11])

def main():
    manifest=load('study_manifest.json')
    for name,expected in manifest['files'].items():assert sha((ROOT/name).read_bytes())==expected,name
    ridge=load('corrected_ridge.json');assert len(ridge['records'])==64 and ridge['source']==SOURCE
    assert ridge['input_reflection_error']==0
    assert len(ridge['gradient'])==2
    assert all(z['identical_f32']and z['same_actions']and z['max_score_error']==0 for z in ridge['gradient'])
    for file,count in [('corrected_kernel.json',144),('dense2.json',264)]:
        r=load(file);assert r['source']==SOURCE and len(r['records'])==count
        for row in r['records']:
            assert row['fit']['row_sum_error']<1.e-12
            assert 0<=row['fit']['minimum_value']<=row['fit']['maximum_value']<=4+1.e-12
            for part in ['B','C','F','later']:grid(row[part]['policy'])
        for cost in ['nominal','robust']:
            pool=[z for z in r['records']if z['target']==cost];best=max(pool,key=lambda z:utility(z,cost))
            assert r['selected'][cost+'_utility']==(best['name']if utility(best,cost)>0 else'wait')
            assert r['selected'][cost+'_mse']==min(pool,key=lambda z:z['C']['mse_day'])['name']
    grad=load('gradient1.json');assert grad['source']==SOURCE and grad['fitted_networks']==96 and grad['candidate_count']==432
    assert len(grad['records'])==432
    assert len({z['base']for z in grad['records']})==288
    assert len({z['base'].rsplit('/',1)[0]for z in grad['records']})==96
    assert sum(z['objective']=='mse'for z in grad['records'])==288
    assert sum(z['objective']=='policy'for z in grad['records'])==144
    assert grad['gradient_check']['gradient_max_error']<1.e-8
    assert grad['gradient_check']['enumeration_error']<1.e-12
    for cost in ['nominal','robust']:
        for obj in ['mse','policy']:
            pool=[z for z in grad['records']if z['target']==cost and z['objective']==obj]
            best=max(pool,key=lambda z:utility(z,cost))
            assert grad['selected'][cost+'_'+obj+'_utility']==(best['name']if utility(best,cost)>0 else'wait')
        pool=[z for z in grad['records']if z['target']==cost and z['objective']=='mse']
        assert grad['selected'][cost+'_mse_pointloss']==min(pool,key=lambda z:z['C']['mse_day'])['name']
    for z in grad['records']:
        grid(z['C']['policy']);assert ('F'in z)==(z['name']in grad['selected'].values())
        if 'F'in z:grid(z['F']['policy'])
    repair=load('repair.json');assert repair['source']==SOURCE and len(repair['records'])==64
    for z in repair['records']+repair['gradient']:
        for a in z['audit'].values():
            assert a['mse_after']<=a['mse_before']+1.e-10
            near(a['mse_gain'],a['mse_before']-a['mse_after'])
            if not a['exact_positive_ties']:assert a['action_changes']==0 and a['action_sha_before']==a['action_sha_after']
    example=max(repair['records'],key=lambda z:z['audit']['C']['mse_gain'])
    assert example['name']==repair['c_only_demonstration']
    pair=load('paired.json');assert pair['source']==SOURCE
    for part in ['C','F']:
        for row in pair['results'][part].values():
            g=row['nominal'];d=row['by_day']
            for key,col in [('observed_cash','cash'),('lower','lo'),('upper','hi'),('missing','missing')]:near(sum(x[key]for x in d),g[col])
        for row in pair['paired_primary_minus_control'][part].values():
            near(sum(x['lower']for x in row['days'])/len(row['days']),row['mean_lower'])
            near(sum(x['upper']for x in row['days'])/len(row['days']),row['mean_upper'])
    dense=load('dense2.json');winner=next(z for z in dense['records']if z['name']==dense['selected']['nominal_utility'])
    assert pair['primary']==winner['name']
    for part in ['C','F']:assert pair['results'][part]['primary']['action_sha']==winner[part]['policy_sha']
    rolling=load('rolling.json');assert rolling['source']==SOURCE and rolling['c_endpoint_to_f_anchor_ms']>0
    best=max(rolling['calibration'],key=lambda k:rolling['calibration'][k][5]['lo'])
    assert rolling['selection']==(best if rolling['calibration'][best][5]['lo']>0 else'wait')
    assert rolling['selection']=='static'
    assert all(z['latest_source_date']<z['date']for z in rolling['timing_audit'])
    assert rolling['results']['F']['static']['action_sha']==pair['results']['F']['primary']['action_sha']
    info=load('information.json');assert info['source']==SOURCE and info['all_sparse_rows_reproduced']==935
    assert sum(z['rows']for z in info['parts'].values())==935
    audit=load('dense_audit.json');assert audit['reproduced_sparse_rows']==935 and audit['single_row_locality_probes']==6
    result={'verified':True,'source':SOURCE,'manifest_sha256':sha((ROOT/'study_manifest.json').read_bytes()),
            'checks':['file hashes','C-only selectors','96 networks / 288 snapshots / 432 candidates',
               'quote-missing utility bounds','closed-form/gradient float32 equivalence','projection error and action invariants',
               'independent per-date sums','frozen primary path identity','past-date rolling guard','dense input recovery'],
            'interpretation':'aggregate-consistency audit; not a new independent market evaluation'}
    (ROOT/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
