"""Identity-only proposal. No I/O; external audit is not proved by this code."""
import hashlib
import json
import re

SEED = 'ndu.text-block.withheld-train2-test2.selection.v1'
BASE_OWNER = 'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
KEYS = {'episode_id','participant_id','source_asset_id','start_tick','end_tick',
        'observation_id','observation_commitment_sha256','permission_admitted'}

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=True,
        separators=(',',':'),allow_nan=False).encode('ascii')).hexdigest()

def sha(x):
    if type(x) is not str or re.fullmatch('[0-9a-f]{64}',x) is None:
        raise ValueError('Exact SHA256')

def identity(x):
    if type(x) is not str or re.fullmatch('[A-Za-z0-9_.:-]{1,128}',x) is None:
        raise ValueError('Bounded public identity')

def interval(x):
    identity(x['source_asset_id'])
    if (type(x['start_tick']) is not int or type(x['end_tick']) is not int
        or not 0<=x['start_tick']<x['end_tick']<=2**53):
        raise ValueError('Exact bounded half-open interval')

def overlap(a,b):
    return a['source_asset_id']==b['source_asset_id'] and max(a['start_tick'],b['start_tick'])<min(a['end_tick'],b['end_tick'])

def propose(rows,ledger,*,inventory_sha256,label_independent_inventory_attested):
    sha(inventory_sha256)
    expected={'schema','complete','sha256','covered_owner_ids','participants',
              'episodes','observations','intervals'}
    if (type(ledger) is not dict or set(ledger)!=expected
        or ledger['schema']!='ndu.text-block.exposure-summary.v1'
        or ledger['complete'] is not True or label_independent_inventory_attested is not True):
        raise ValueError('Complete external exposure and selection audit required')
    sha(ledger['sha256'])
    for key in ('covered_owner_ids','participants','episodes','observations'):
        xs=ledger[key]
        if type(xs) is not list or len(xs)>4096:raise ValueError('Bounded ledger')
        for x in xs:identity(x)
        if len(set(xs))!=len(xs):raise ValueError('Duplicate ledger identity')
    if BASE_OWNER not in ledger['covered_owner_ids']:raise ValueError('Owner data scope')
    if type(ledger['intervals']) is not list or len(ledger['intervals'])>4096:raise ValueError('Intervals')
    for old in ledger['intervals']:
        if type(old) is not dict or set(old)!={'source_asset_id','start_tick','end_tick'}:raise ValueError('Interval ABI')
        interval(old)
    if type(rows) is not list or not 4<=len(rows)<=4096:raise ValueError('Whole bounded inventory')
    groups={};excluded=[];seen=set()
    for row in rows:
        if type(row) is not dict or set(row)!=KEYS:raise ValueError('No label/quality/feature fields')
        for k in ('episode_id','participant_id','source_asset_id','observation_id'):identity(row[k])
        interval(row);sha(row['observation_commitment_sha256'])
        if type(row['permission_admitted']) is not bool:raise ValueError('Permission state')
        key=tuple(row[k] for k in ('episode_id','source_asset_id','start_tick','end_tick'))
        if key in seen:raise ValueError('Duplicate source window')
        seen.add(key);reasons=[]
        if not row['permission_admitted']:reasons.append('permission')
        for k,field in (('participant_id','participants'),('episode_id','episodes'),('observation_id','observations')):
            if row[k] in ledger[field]:reasons.append(field)
        if any(overlap(row,x) for x in ledger['intervals']):reasons.append('overlap')
        if reasons:excluded.append({'observation_id':row['observation_id'],'reasons':reasons})
        else:groups.setdefault(row['participant_id'],[]).append(dict(row))
    order=sorted(groups,key=lambda g:(digest([SEED,'group',g]),g))
    if len(order)<4:raise ValueError('Four eligible groups required; no relaxation')
    chosen=[min(groups[g],key=lambda r:(digest([SEED,'window',r]),r['episode_id'],r['start_tick'])) for g in order[:4]]
    for i,a in enumerate(chosen):
        for b in chosen[:i]:
            if a['episode_id']==b['episode_id'] or overlap(a,b):raise ValueError('Alias; stop without replacement')
    # Equal payload commitments/features are not excluded: ambiguity is part
    # of the task, not a reason to select easier inputs.
    return {'schema':'ndu.text-block.withheld-selection.v1','authority':'DENY_ALL',
        'proposal_only':True,'inventory_source_sha256':inventory_sha256,
        'canonical_inventory_sha256':digest(rows),'exposure_sha256':ledger['sha256'],
        'seed':SEED,'train':chosen[:2],'test':chosen[2:],'excluded':excluded,
        'ordered_eligible_groups':order,'replacement':False,'iid_proved':False,
        'new_target_or_model_calls':0}
