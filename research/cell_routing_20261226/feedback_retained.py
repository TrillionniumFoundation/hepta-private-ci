"""Verify first-run failure, transitions and revocation evidence without another call."""
from pathlib import Path
import sys

from circuit_archive import archive, Counter, emit, inventory, need, parse, pin, stream

OUTER=(73035944,'697e5e99e3a2f16e1a7253e5403186c66cfb71e83a4b30da2e9af0f3bba127f3',371)
FIRST=(26515820,'7996928e6102f850fad2bdba5157f6912e924b4cfd664ae0126460b5969723da',2953)
PLAN=(46964204,'0926cf796cde0625afbe47d6c14ddf032f53213a2d7cabcaa37681754d4331e6',436)


def checked(raw, spec):
    files=archive(raw,*spec)
    manifest='ARCHIVE_MANIFEST.json'
    m=parse(files[manifest])
    records=[]
    meta=[manifest]
    for shard in m['shards']:
        k=Path(shard['path']).name
        meta.append(k)
        records.extend(parse(pin(files[k],shard))['members'])
    need(len(records)==m['payload_files'],'payload count')
    inventory(files,records,'path',meta)
    return files,m


def owner(files,root):
    rows=stream(files[root+'/owner/EVENTS.jsonl'])
    times=[r['monotonic_ns'] for r in rows]
    need(times==sorted(times),'owner chronology')
    return [r['event'] for r in rows]


def run(path):
    outer,m=checked(Path(path).read_bytes(),OUTER)
    first,old=checked(outer['original-first-seal/EVIDENCE.zip'],FIRST)
    plan=archive(outer['prospective-continuation-plan/SOURCES.zip'],*PLAN)
    f='PACKAGE_MANIFEST.json'
    source=parse(plan[f])
    inventory(plan,source['members'],'path',[f])
    need(m['source_commit']==source['source_commit'] and
         m['source_manifest_sha256']==source['source_manifest_sha256'],'continuation plan')
    base='actual-live-first-failed/'
    stop=parse(first[base+'FINISH.json'])
    need(old['original_status']==stop['status']=='failed' and
         stop['automatic_retry'] is False and stop['semantic_training_or_utility_claimed'] is False,
         'preserve failed suite')
    context=['context_attempt','anchor_readout_returned','context_publication_ready',
             'context_publication_returned']
    read=['feedback_transition_open','feedback_readout_returned']
    pair=['feedback_pair_intent','feedback_pair_return']
    publish=['feedback_transition_publication_ready','feedback_transition_publication_returned']
    end=['feedback_diagnostic_publication_ready','feedback_diagnostic_publication_returned']
    l01=owner(first,base+'cases/L01')
    need(l01==['owner_created']+2*(context+60*(read+2*pair+publish)+end),'two L01 paths')
    base='actual-continuation/'
    final=parse(outer[base+'FINISH.json'])
    actual=final['actual']
    need(final['L01_rerun'] is False and final['G01_rerun'] is False and
         actual['training_updates']==actual['ordinary_execute_calls']==0,'continuation scope')
    out={}
    for i,c in enumerate(('L02','L03','L04')):
        key=base+'cases/'+c
        report=parse(outer[key+'.json'])
        need(report['passed'] is True and report['case']==c,'case')
        summary=report['summary']
        events=owner(outer,key)
        paths=(pair+['feedback_pair_intent'],2*pair+publish[:1],2*pair+publish)
        need(events==['owner_created']+context+read+paths[i]+['feedback_transition_failed'],
             'failed transition position')
        risk=stream(outer[key+'/RISK.jsonl'])
        need(len(risk)==i+4 and all(r['actual_ledger_snapshot_returned'] is True and
             r['created_or_refunded_trials']==0 and r['atomic_reservation'] is False and
             r['production_adoption_authorized'] is False and r['production_reward_authorized'] is False
             for r in risk),'risk scope')
        full=stream(outer[key+'/EVENTS.jsonl'])
        counts=Counter(x['event'] for x in full)
        need(counts['actual_rust_child_request']==counts['actual_rust_child_return']==2,'child count')
        failure=stream(outer[key+'/owner/EVENTS.jsonl'])[-1]['data']['data']
        need(failure['error']==('registered_second_pair_not_entered',
             'registered_after_publication_record_failure','source_or_runtime_authority_denied')[i]
             and failure['state_already_published'] is (i==1),'failure position')
        # L03 fails after publication and before its return can be journaled.
        # L04 records a publication, then a denied *different* attempt.
        commits=events.count(publish[1])+int(failure['state_already_published'])
        need(commits==report['actual']['transition_publications'],'state commits')
        out[c]=dict(owner_records=len(events),events=len(full),risk_records=len(risk),
                    pair_returns=events.count('feedback_pair_return'),
                    publications=commits,publication_returns=events.count(publish[1]),
                    children=counts['actual_rust_child_return'])
        if i==0:
            need(summary['published_transitions']==0 and summary['real_unpublished_pair_returns']==1 and
                 summary['unconfirmed_backend_execution_claimed'] is False,'second-slot refusal')
        elif i==1:
            need(summary['expected_postpublication_failure'] is True and
                 summary['new_state_preserved'] is True,'postpublication failure')
        else:
            need(summary['actual_contended_lock_acquire_observed'] is True and
                 summary['contention_probe_ns']<=summary['publication_observed_ns']<=summary['revoke_return_ns']
                 and summary['held_input_guard_observed'] is True and summary['all_threads_joined'] is True
                 and summary['actual_revocation_epoch']==1 and
                 summary['denied_followup_new_Rust_or_pair_calls']==0,'revocation order')
            inputs=stream(outer[key+'/INPUT.jsonl'])
            need(inputs[-1]['data']['epoch']==1,'terminal epoch')
    for key,field in (('children','rust_children'),('risk_records','actual_risk_snapshot_returns'),
                      ('pair_returns','actual_host_pair_returns'),('publications','transition_publications')):
        need(sum(v[key] for v in out.values())==actual[field],'continuation total')
    return dict(sha256=OUTER[1],members=[len(outer),len(first),len(plan)],
                original_status=old['original_status'],L01_records=len(l01),
                L01_transitions=l01.count(publish[1]),L01_pairs=l01.count(pair[1]),
                continuation=out,source=m['source_commit'],authorized_external_consumption=False,
                external_reward=False,verified_training_updates=0)


if __name__=='__main__':
    emit(run(sys.argv[1]))
