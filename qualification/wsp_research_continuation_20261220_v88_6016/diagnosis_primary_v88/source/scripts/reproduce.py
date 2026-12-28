"""Recompute the manuscript counts and cross-tabulations from immutable public records."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RESULTS=ROOT/'submission_analysis'

def rows(name):
    with (RESULTS/(name+'.csv')).open() as f:return list(csv.DictReader(f))

def reproduce(out):
    sessions=rows('inventory'); ids={r['session_id'] for r in sessions}
    assert len(sessions)==len(ids)==629
    records=json.loads((ROOT/'configs/sessions.json').read_text())
    prompts=json.loads((ROOT/'prompts/openings.json').read_text())
    assert records.keys()==ids
    for digest,opening in prompts.items():
        assert hashlib.sha256(json.dumps(opening,sort_keys=True).encode()).hexdigest()==digest
    for r in sessions:
        config=records[r['session_id']]
        assert config['prompt'] in prompts and (ROOT/r['source_checkpoint']).is_file()
        if 'network' in config: assert (ROOT/config['network']).is_file()
    for path,digest in {(r['source_checkpoint'],r['source_sha256']) for r in sessions}:
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
    assert {r['session_id'] for r in rows('diagnoses')}==ids=={r['session_id'] for r in rows('failure_modes')}
    c=rows('candidate_parameters')
    ev=[r for r in c if r['stage']=='evaluated' and r['category']!='no change']
    totals=dict(sessions=len(sessions),accepted=sum(r['accepted_on_validation']=='True' for r in sessions),
                heldout=sum(r['accepted_and_positive_test_gain_and_retention']=='True' for r in sessions),
                evaluated_changes=len(ev),output_only_evaluations=sum(r['category'].startswith('output') for r in ev),
                output_only_accepted=sum(r['stage']=='final' and r['terminal_status']=='valid_repair' and r['category'].startswith('output') for r in c))
    assert tuple(totals.values())==(629,147,133,581,571,146)
    grouped=Counter()
    for r in sessions:
        for group in ('editor','model','prompt_disclosure','architecture','dataset','deficiency','study','status','validation_feedback_visible','labeled_repair_available'):
            for metric,include in [('sessions',True),('accepted',r['accepted_on_validation']=='True'),('heldout',r['accepted_and_positive_test_gain_and_retention']=='True')]:
                grouped[group,r[group],metric]+=int(include)
    out.mkdir(parents=True,exist_ok=True)
    with (out/'panel.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['group','level','sessions','accepted','heldout'])
        for g,l in sorted({(g,l) for g,l,_ in grouped}):
            w.writerow([g,l]+[grouped[g,l,m] for m in ['sessions','accepted','heldout']])
    (out/'totals.json').write_text(json.dumps(totals,indent=2)+'\n')
    print(json.dumps(totals))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'outputs/tables')
    reproduce(p.parse_args().out)
