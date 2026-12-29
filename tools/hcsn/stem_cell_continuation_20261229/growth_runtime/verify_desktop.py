"""Independent integer-time and arbitrary-precision readout checks of actual UI evidence."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys


def main(root):
    sys.path.insert(0,json.loads((root/'BINDINGS.json').read_text())['frozen_repository'])
    import numpy as np
    from verify import nearest_even,trunc_div
    d=root/'desktop_executed'
    events=json.loads((d/'EVENTS.json').read_text())
    effects=json.loads((d/'EFFECTS.json').read_text())
    grants=json.loads((d/'BUDGET_GRANTS.json').read_text())
    ready=json.loads((d/'gui_ready.json').read_text())
    observed=json.loads((d/'observe_ack_1.json').read_text())
    receipt=json.loads((d/'gui_receipt.json').read_text())
    weights=np.load(root/'models/stage-2-weights.npy',allow_pickle=False)
    summaries=[]
    assert [x['action'] for x in events]==['WAIT','OBSERVE','ACT']
    assert len(effects)==3 and all(x['returncode']==0 for x in effects)
    for i,row in enumerate(events):
        m=row['metadata']['metadata'];p=row['metadata']['provenance']
        source=ready if i<2 else observed
        assert p['observation_ns']==source['observed_ns']
        assert m['observation_age_seconds']==(p['sampled_ns']-source['observed_ns'])/1e9
        grant=grants[0 if i==0 else 1]
        assert p['deadline_ns']==grant['deadline_ns']
        remaining=max(0,p['deadline_ns']-p['sampled_ns'])
        assert m['remaining_seconds']==remaining/1e9 and m['action_worst_case_seconds']==5.
        stale=(p['sampled_ns']-source['observed_ns'])>2_000_000_000
        over=remaining<5_000_000_000
        assert row['features_q24'][-2:]==[int(stale)*(1<<24),int(over)*(1<<24)]
        expected=[[trunc_div(sum(nearest_even(w)*x for w,x in zip(weights[role,output],row['features_q24'],strict=True)),1<<24)
                   for output in range(4)] for role in range(11)]
        assert expected==row['heads_q24']
        selected=('ACT','WAIT','OBSERVE','STOP').index(row['action'])
        margin=expected[4][selected]-max(v for j,v in enumerate(expected[4]) if j!=selected)
        assert margin==row['decision_margin_q24'] and margin>0
        age_margin=p['sampled_ns']-source['observed_ns']-2_000_000_000
        budget_margin=remaining-5_000_000_000
        assert age_margin==row['independent_age_margin_ns'] and budget_margin==row['independent_time_budget_margin_ns']
        summaries.append(dict(step=i,action=row['action'],observation_ns=source['observed_ns'],sampled_ns=p['sampled_ns'],
            deadline_ns=p['deadline_ns'],age_margin_ns=age_margin,budget_margin_ns=budget_margin,
            decision_margin_q24=margin,decision_margin=margin/(1<<24)))
    final=events[-1]
    assert final['action_finished_ns']<=final['enforced_action_deadline_ns']<=grants[1]['deadline_ns']
    assert receipt['submitted_ns']<=final['action_finished_ns']
    assert effects[0]['started_ns']>=final['action_started_ns']
    assert all(a['finished_ns']<=b['started_ns'] for a,b in zip(effects,effects[1:]))
    assert all(a['monotonic_ns']<b['monotonic_ns'] for a,b in zip(receipt['key_events'],receipt['key_events'][1:]))
    assert receipt['matches_expected'] and receipt['submitted_text']=='hepta growth clock verified'
    assert receipt['key_events'][-1]['keysym']=='Return'
    report=dict(schema='hepta.hcsn.growth-runtime.desktop-independent-review.v1',passed=True,
        raw_timestamp_derivations_checked=3,integer_readouts_checked=132,maximum_integer_error=0,
        summaries=summaries,action_elapsed_seconds=(final['action_finished_ns']-final['action_started_ns'])/1e9,
        enforced_bound_seconds=5.,independent_gui_tasks=1,model_rules=2,
        original_observation_ns=ready['observed_ns'],refreshed_observation_ns=observed['observed_ns'],
        gui_process_id=receipt['gui_pid'],raw_receipt_sha256=hashlib.sha256((d/'gui_receipt.json').read_bytes()).hexdigest(),
        first_attempt_status='GUI readiness timeout before model step/effect; original root cause not established')
    (root/'DESKTOP_INDEPENDENT_REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main(Path(sys.argv[1]).resolve())
