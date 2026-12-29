"""Recalculate public summaries from a fixed numerical projection, with no network.

python3 recompute_transfer.py
python3 recompute_transfer.py --source-directory <public-originals>

Optional source directory must contain the five original JSON files by basename.
The full public paths, revisions and digests are in measurement_input.json.
No model execution or access to benchmark examples is needed.
"""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
INPUT_SHA256 = '452af00195e8707924fa7aff29bcb17bb25ebcefe13700a5e69f45a575332d52'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def close(x,y):
    require(abs(x-y)<1e-12,'arithmetic mismatch')


def project(reports):
    pair = reports['summary.json']
    review = reports['mhealth_review.json']['scores']['transfer']
    mix = reports['dsads_results.json']['results']
    archive = reports['terminal.json']
    check = reports['verification.json']
    def take(record, names):
        return {k:record[k] for k in names.split()}
    observed = {}
    for key, row in archive['cold_by_candidate'].items():
        observed[key] = {view:[row[view]['dev']['nll'],row[view]['cold']['nll'],row[view]['cold']['top1']]
                         for view in ('raw','secondary')}
    claims = {view:{model:take(m,'dev_nll cold_nll cold_top1 seeds_both_at_4_1')
                   for model,m in v.items()} for view,v in archive['averages'].items()}
    return dict(paired_replay=take(pair,'initial_kept settled comparisons prediction_rows support'),
                transfer={k:take(v,'person_delta seed_macro class_delta macro loo') for k,v in review.items()},
                exploratory={k:take(mix[k],'accuracy people classes') for k in ('hcsn_full_initial','hcsn_full_selected')},
                billion=dict(parameters=archive['full_parameters'],eligible=archive['eligible_parameters'],
                    n_actors=len(archive['test_actors']),selection=archive['selection'],
                    cold_rows=observed,expected=claims,verification=take(check,'verified candidates terminal_sha256')))


def from_raw(sources, directory):
    originals = {}
    for info in sources:
        name = info['path'].split('/')[-1]
        raw = (directory/name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == info['sha256'], 'source SHA-256 mismatch')
        require(hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest() == info['blob'], 'Git blob mismatch')
        originals[name] = json.loads(raw)
    return project(originals)


def study(data):
    pair=data['paired_replay']
    tables={}
    for values in pair['support']:
        delta=mean(values['seeds'])
        close(delta,values['delta'])
        tables[values['dataset']]={'mean_seed_change_pp':delta*100,
            'reported_person_loo_range_pp':[100*values[k] for k in ('min_loo','max_loo')],
            'people':values['people'],'windows':values['windows']}
    changes={}
    for architecture, row in data['transfer'].items():
        d=row['person_delta']
        observed=mean(d)
        close(row['macro'],observed)
        close(mean(row['seed_macro']),observed)
        loo=[mean(d[:i]+d[i+1:]) for i in range(len(d))]
        for u,v in zip(row['loo'],loo,strict=True):
            close(u,v)
        changes[architecture]={'mean_person_pp':observed*100,'positive_people':sum(v>0 for v in d),
            'seed_mean_pp':mean(row['seed_macro'])*100,'regressed_classes':sum(v<0 for v in row['class_delta']),
            'max_loo_pp':max(loo)*100,'min_loo_pp':min(loo)*100}
    close(changes['hcsn_full']['mean_person_pp'],tables['mhealth']['mean_seed_change_pp'])
    for k,j in [('max_loo_pp',1),('min_loo_pp',0)]:
        close(changes['hcsn_full'][k],tables['mhealth']['reported_person_loo_range_pp'][j])
    ensemble={}
    for variant,c in data['exploratory'].items():
        close(sum(c['people'])/9120,c['accuracy'])
        close(sum(c['classes'])/9120,c['accuracy'])
        ensemble[variant]=c['accuracy']
    archive=data['billion']
    require(archive['verification']['verified'] and len(archive['cold_rows'])==archive['verification']['candidates']==27,'candidate count')
    computed={}
    for view,by_model in archive['expected'].items():
        computed[view]={}
        for method,declared in by_model.items():
            subset=[]
            for seed in (137,311,557):
                group = f'{method}-{seed}'
                candidates={k:v[view] for k,v in archive['cold_rows'].items() if k.startswith(group+'-')}
                selected=archive['selection'][group][view]
                require(selected in candidates,'bad selection')
                dev,cold,accuracy=candidates[selected]
                close(dev,min(v[0] for v in candidates.values()))
                subset.append((dev,cold,accuracy))
            result=dict(dev_nll=mean(x[0] for x in subset),cold_nll=mean(x[1] for x in subset),
                        cold_top1=mean(x[2] for x in subset),seeds_both_at_4_1=sum(max(x[:2])<=4.1 for x in subset))
            for k,v in result.items():
                close(v,declared[k])
            computed[view][method]=result
    return {'scope':'Arithmetic only, based on projected public JSON. No rerun of training, inference or transport.',
            'paired_replay':tables,'mhealth_transfer':changes,
            'dsads_exploratory_ensemble_not_seed_mean':ensemble,
            'paired_outcomes':{k:pair[k] for k in ('initial_kept','settled','comparisons','prediction_rows')},
            'billion_edit':dict(parameters=archive['parameters'],editable=archive['eligible'],
               editable_fraction=archive['eligible']/archive['parameters'],held_actors=archive['n_actors'],
               candidates=len(archive['cold_rows']),means=computed)}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-directory',type=Path)
    args=parser.parse_args()
    raw=(HERE/'measurement_input.json').read_bytes()
    require(hashlib.sha256(raw).hexdigest()==INPUT_SHA256,'projection mismatch')
    bundle=json.loads(raw)
    data=bundle['projection']
    terminal=next(x for x in bundle['sources'] if x['path'].endswith('/terminal.json'))
    require(data['billion']['verification']['terminal_sha256']==terminal['sha256'],'terminal mismatch')
    if args.source_directory:
        require(from_raw(bundle['sources'],args.source_directory)==data,'published projection is not reproducible')
    print(json.dumps(dict(study(data),projection_sha256=INPUT_SHA256),indent=2,sort_keys=True,allow_nan=False))


if __name__=='__main__':
    main()
