"""Standard-library aggregate check. Re-rendering is necessary to independently reproduce media digests."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
PIN='8f1b9cb341b880e119086ec0faf4bb800f8f0f13e11bc7722ca3ff9653883077'
CHILD='31e325f2332679fc57b1675d8ae7973bf2b464cddbeefe9840bae906a30d833e'
GUARD='539c1904f8a2046d9e8e0ad835743e962fe8d67df19ced2d6d6fba64028738be'
KEYS=('text','audio','image','video')


def require(ok,why):
    if not ok:
        raise ValueError(why)


def sources():
    raw=(HERE/'organ_out_frozen.sha256').read_bytes()
    require(sha256(raw).hexdigest()==PIN,'changed lock')
    base=HERE if (HERE/'physical_actions.py').is_file() else HERE/'tools/hcsn/grounded_stem_20261230'
    for row in raw.decode().splitlines():
        pin,filename=row.split('  ',1)
        path=(HERE if filename.startswith('organ_out') else base)/filename
        require(sha256(path.read_bytes()).hexdigest()==pin,'changed dependency')


def check(record):
    require(record['schema']=='hepta.research.organ.out.v1' and record['lock']==PIN and
            record['device_actions']==0 and record['production_authority'] is False,'scope')
    model=record['physical']
    require(model['parameters']==100824092 and model['layers']==24 and model['child']==CHILD and
            model['changed_vs_template']==7140,'child identity')
    first=record['cube']
    ledger=record['deliveries']
    for entry,n in ((first,768),(ledger['initial'],24),(ledger['withdrawal'],24)):
        require(entry['events']==entry['hia_gates']==n and entry['decoded']==4*n and
                entry['mismatches']==0 and 0<=entry['error']<entry['limit']==3.269025441193785e-06,
                'incomplete physical scores')
    require(first['authorized']==36 and first['stopped']==732,'truth table')
    require(ledger['chains']==24 and ledger['deliveries']==ledger['unique_receipts']==48 and
            0<ledger['minimum_carry']<=ledger['maximum_carry']<2**20,'receipt chains')
    require(ledger['rejected']=={k:24 for k in ('old_replay','withdrawal_replay','orphan_withdrawal')},
            'missing replay controls')
    require(record['distinct']==36 and set(record['routes'])==set(KEYS),'media routes')
    for v in record['routes'].values():
        require(v['states']==v['distinct_files']==36 and 0<v['min_bytes']*36<=v['total_bytes']<=v['max_bytes']*36
                and re.fullmatch('[0-9a-f]{64}',v['ordered_digest']),'missing content')
    budget=record['budget']
    require(budget['core']==GUARD and budget['calls']==48+2*36+1 and budget['traps']==37 and
            budget['initial']==2**20,'budget gate')
    tests=record['controls']
    rejected={p+k:36 for p in ('missing_','crossed_','address_') for k in KEYS}
    for kind in ('coherent_wrong_intent','accessibility','silent','erased_verdict','short_animation',
                 'reversed_animation','mixed_middle_frame','one_byte_short'):
        rejected[kind]=36
    rejected['overflow']=1
    require(tests['rejected']==rejected,'missing controls')
    require(tests['other_controls']=={k:36 for k in ('coherent_but_wrong_without_binding',
            'noise_and_gain','exact_budget')},'missing positive controls')
    require(record['templates']['phrases']==36 and record['templates']['worst_pair_cosine']<=.998,
            'voice ambiguity')
    return dict(physical_events=768+48,deliveries=48,media_states=36,
                rejections=sum(rejected.values())+sum(ledger['rejected'].values()))


def negative(record):
    for i in range(6):
        bad=deepcopy(record)
        if i==0:
            bad['cube']['stopped']-=1
        elif i==1:
            del bad['routes']['audio']
        elif i==2:
            bad['deliveries']['unique_receipts']-=1
        elif i==3:
            bad['budget']['traps']-=1
        elif i==4:
            bad['controls']['rejected']['silent']-=1
        else:
            bad['production_authority']=True
        try:
            check(bad)
        except ValueError:
            continue
        raise ValueError('mutation accepted')
    return 6


if __name__=='__main__':
    sources()
    report=json.loads((HERE/'organ_out_results.json').read_bytes())
    print(check(report))
    print('rejected mutations',negative(report))
