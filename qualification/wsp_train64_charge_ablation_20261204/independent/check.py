"""Verify the three retained charge ablations; no forward, fitting or sampling."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction as Q
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time
import traceback

import independent_graph as algebra

HERE = Path(__file__).resolve().parent
SOURCE = Path('/home/qian-qi/.local/state/wsp-train64-charge-ablation-20261204-v1')
FEATURE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
LABELS = ('zero_charge', 'mean_anchor_zero', 'mean_anchor_half')
SHA_MODEL = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
SHA_REFERENCE = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
COUNTS = Counter()
PINS = {}


def check(ok, name):
    if not ok: raise AssertionError(name)
    COUNTS[name] += 1


def digest(data): return hashlib.sha256(data).hexdigest()


def raw(path):
    key = str(path); check(key in PINS, 'declared_input')
    data = Path(key).read_bytes(); pin = PINS[key]
    check(len(data) == pin['bytes'] and digest(data) == pin['sha256'], 'source_bytes')
    return data


def load(path): return json.loads(raw(path))


def floats(encoded):
    data = bytes.fromhex(encoded)
    check(len(data)%8 == 0, 'word_encoding')
    values = struct.unpack('<'+'d'*(len(data)//8), data)
    check(all(math.isfinite(x) for x in values), 'finite_words')
    return values


def all_words(model):
    n = model['network']
    check(len(n['w1']) == 48 and all(len(row) == 85 for row in n['w1']) and len(n['b1']) == 48,
          'encoder_shapes')
    check(len(n['w2']) == 4 and all(len(row) == 48 for row in n['w2']) and len(n['b2']) == 4,
          'decoder_shapes')
    values = [x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']
    check(len(values) == 4324, 'network_word_count')
    check(all(math.isfinite(x) and abs(x) <= 1e6 for x in values), 'admitted_network_words')
    return values, [struct.pack('<d', x) for x in values]


def counts(intervals):
    return {'negative':sum(b<0 for a,b in intervals), 'nonnegative':sum(a>=0 for a,b in intervals),
            'unresolved':sum(a<0<=b for a,b in intervals)}


def paired_dp(nodes, after):
    n = len(nodes); before_value = [None]*n; after_value = [None]*n; delta = [None]*n
    for i in sorted(range(n), key=lambda j: (nodes[j]['state']['tick'],j), reverse=True):
        node = nodes[i]; before = node['baseline']
        before_value[i] = algebra.action_values(node,before_value)[before]
        after_value[i] = algebra.action_values(node,after_value)[after[i]]
        value = after_value[i][0]-before_value[i][1],after_value[i][1]-before_value[i][0]
        if before == after[i]:
            shared = (Q(0),Q(0)) if before in (0,4,5) else algebra.propagate(node['edges'][before],delta,False)
            value = max(value[0],shared[0]),min(value[1],shared[1])
        check(value[0]<=value[1], 'coupled_difference_intersection')
        delta[i] = value
    return before_value,after_value,delta


def charge_groups(rows):
    by = defaultdict(list)
    for row in rows:
        state = {k:v for k,v in row['state'].items() if k!='charges'}
        by[json.dumps(state,sort_keys=True,separators=(',',':'))].append(row)
    total = dict.fromkeys(('variant_groups','before_action_inconsistent','after_action_inconsistent',
        'before_terminal_inconsistent','after_terminal_inconsistent','after_scores_nonidentical'),0)
    detail = []
    for group in by.values():
        if len(group)<2:continue
        total['variant_groups']+=1
        ba=sorted({r['baseline_action'] for r in group});aa=sorted({r['candidate_action'] for r in group})
        bt=[];at=[]
        for row in group:
            terminal=[a for a in (0,4,5) if row['legal'][a]]
            old=floats(row['baseline_scores_f64_le_hex']);new=floats(row['candidate_scores_f64_le_hex'])
            bt.append(max(terminal,key=lambda a:(old[a],-a)));at.append(max(terminal,key=lambda a:(new[a],-a)))
        bt=sorted(set(bt));at=sorted(set(at));scores=len({r['candidate_scores_f64_le_hex'] for r in group})
        for name,value in [('before_action_inconsistent',len(ba)>1),('after_action_inconsistent',len(aa)>1),
                           ('before_terminal_inconsistent',len(bt)>1),('after_terminal_inconsistent',len(at)>1),('after_scores_nonidentical',scores>1)]:
            total[name]+=value
        if any(len(x)>1 for x in (ba,aa,bt,at)):
            detail.append({'states':[r['native_state_index'] for r in group], 'before_actions':ba,'after_actions':aa,
                'before_terminals':bt,'after_terminals':at,'distinct_after_score_words':scores})
    return total,detail


def main():
    start=time.monotonic();os.umask(0o077);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,)*2);resource.setrlimit(resource.RLIMIT_CPU,(120,122))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def expired(signum,frame):raise TimeoutError('fixed independent ablation-audit budget')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.setitimer(signal.ITIMER_REAL,180)
    plan_data=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_data)
    check(digest(Path(__file__).read_bytes())==plan['checker_sha256'],'checker_identity')
    check(digest((HERE/'independent_graph.py').read_bytes())==plan['independent_graph_sha256'],'own_graph_source_identity')
    PINS.update({p['path']:p for p in plan['inputs']})
    check(len(PINS) == len(plan['inputs']), 'unique_input_pins')
    report={'schema':'hepta.train64.charge-ablation-independent-review.v1','status':'RUNNING',
        'plan_sha256':digest(plan_data),'started_utc':datetime.now(timezone.utc).isoformat(),
        'new_model_calls':0,'new_optimizer_calls':0,'new_draws':0,'producer_imported':False,
        'reuses_own_independently_qualified_probability_extrema':True,'models':{}}
    try:
        for path in PINS:raw(path)
        freeze=load(SOURCE/'EXECUTION_FREEZE.json');result=load(SOURCE/'output/RESULT.json')
        extraction=load(FEATURE/'extraction/RESULT.json');model=load(FEATURE/'artifacts/TRAINED_MODEL.json')
        check(digest(raw(FEATURE/'artifacts/TRAINED_MODEL.json')) == SHA_MODEL, 'true_trained_source_identity')
        check(extraction['status'] == 'PASS' and extraction['worlds'] == 64 and len(extraction['calls']) == 32,
              'complete_prior_feature_extraction')
        check(result['status']=='COMPLETED' and result['model_calls']==96,'complete_original_ablation')
        check(result['freeze_sha256']==digest(raw(SOURCE/'EXECUTION_FREEZE.json')),'original_freeze_identity')
        before_values,before_words=all_words(model)
        charge_sum=Q(0);number=0
        for call in extraction['calls']:
            data=gzip.decompress(raw(call['response']['path']));check(digest(data)==call['response_sha256'],'feature_raw_bytes')
            for world in json.loads(data)['worlds']:
                for row in world['rows']:
                    c=floats(row['feature_public_f64_le_hex'])[3]
                    check(struct.pack('<d',c)==struct.pack('<d',row['state']['charges']),'anchor_input_charge')
                    charge_sum+=Q.from_float(c);number+=1
        check(number==29215,'anchor_state_count');mean=charge_sum/number;anchor=float(mean)
        check(Q(freeze['anchor_exact_mean'])==mean and freeze['anchor_f64_le_hex']==struct.pack('<d',anchor).hex(),'exact_anchor')
        report['anchor']={'exact_mean':str(mean),'f64_le_hex':struct.pack('<d',anchor).hex(),'state_weighting':'uniform enumeration, not visitation'}
        for label in LABELS:
            entry=next(x for x in freeze['candidates'] if x['label']==label)
            candidate_bytes=raw(entry['candidate']['path']);candidate=json.loads(candidate_bytes)
            after_values,after_words=all_words(candidate);allowed={85*j+3 for j in range(48)}|set(range(4080,4128))
            check(json.dumps({k:v for k,v in model.items() if k!='network'},sort_keys=True)==json.dumps({k:v for k,v in candidate.items() if k!='network'},sort_keys=True),'nonnetwork_fields_exact')
            check(all(a==b for j,(a,b) in enumerate(zip(before_words,after_words)) if j not in allowed),'protected_parameter_words')
            for j in range(48):
                w=model['network']['w1'][j][3];bias=model['network']['b1'][j]
                if label=='zero_charge':expected_w=0.;expected_b=bias
                elif label=='mean_anchor_zero':expected_w=0.;product=w*anchor;expected_b=bias+product
                else:expected_w=w/2.;product=expected_w*anchor;expected_b=bias+product
                check(struct.pack('<d',expected_w)==after_words[85*j+3] and struct.pack('<d',expected_b)==after_words[4080+j],'frozen_edit_operation_words')
            changed=[j for j,(a,b) in enumerate(zip(before_words,after_words)) if a!=b]
            norm=[abs(Q.from_float(a)-Q.from_float(b)) for a,b in zip(after_values,before_values)]
            check(changed==entry['changed_indices'] and len(changed)==entry['changed_words'],'exact_changed_indices')
            check(sum(norm)==Q(entry['l1_exact']) and max(norm)==Q(entry['linf_exact']),'exact_edit_norms')
            record=result['models'][label];groups_stored=load(record['groups']['path']);worlds=[];group_total=Counter()
            check(len(record['calls']) == 32 and len(record['worlds']) == len(groups_stored) == 64,
                  'retained_variant_dimensions')
            for k,call in enumerate(record['calls']):
                req_raw=gzip.decompress(raw(call['request']['path']));res_raw=gzip.decompress(raw(call['response']['path']))
                check(digest(req_raw)==call['raw_request_sha256'] and digest(res_raw)==call['raw_response_sha256'],'ablation_raw_message_bytes')
                request=json.loads(req_raw);response=json.loads(res_raw)
                check(request['original_json'].encode() == raw(FEATURE/'artifacts/TRAINED_MODEL.json') and request['candidate_json'].encode()==candidate_bytes,'actual_request_models')
                check(response['request_sha256'] == digest(req_raw), 'request_response_binding')
                check(request['profile'] == 'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1' and
                      request['expected_implementation_sha256'] == '67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b',
                      'actual_request_profile')
                check(request['expected_original_sha256'] == SHA_MODEL and request['expected_candidate_sha256'] == entry['candidate']['sha256'] and
                      request['expected_environment_reference_sha256'] == SHA_REFERENCE, 'actual_expected_pins')
                check(digest(request['environment_reference_json'].encode())==SHA_REFERENCE,'actual_request_environment')
                check(response['candidate_sha256']==entry['candidate']['sha256'] and response['original_sha256']==SHA_MODEL,'actual_response_models')
                check(response['environment_reference_sha256']==SHA_REFERENCE and response['source_identity']['implementation_sha256']=='67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b','actual_response_source_environment')
                old_call=extraction['calls'][k];old_raw=gzip.decompress(raw(old_call['response']['path']))
                check(digest(old_raw)==old_call['response_sha256'],'original_feature_response')
                previous=json.loads(old_raw)
                check(call['ordinals'] == old_call['ordinals'] == [2*k, 2*k+1] and len(response['worlds']) == len(previous['worlds']) == len(request['worlds']) == len(response['quality']['worlds']) == 2,
                      'fixed_pair_order')
                check(response['quality']['complete_requested_cohort_evaluated'] is True, 'complete_native_request')
                for pos,(world,old_world) in enumerate(zip(response['worlds'],previous['worlds'])):
                    ordinal=2*k+pos;rows=world['rows'];old_rows=old_world['rows'];quality=response['quality']['worlds'][pos]
                    check(world['public_sha256']==old_world['public_sha256']==request['worlds'][pos]['expected_public_sha256'],'public_identity')
                    check(digest(request['worlds'][pos]['public_json'].encode()) == world['public_sha256'], 'actual_public_payload')
                    check(world['environment_graph_sha256']==old_world['environment_graph_sha256']==quality['environment_graph_sha256'],'full_graph_identity')
                    check(len(rows)==len(old_rows)==quality['states_enumerated']==quality['states_checked'] and quality['complete_state_graph_enumerated'] is True,
                          'complete_state_coverage')
                    nodes=algebra.graph(old_rows);actions=[]
                    for row,old_row in zip(rows,old_rows):
                        for field in ('native_state_index','state','legal','baseline_action','baseline_scores_f64_le_hex','reference_endpoint_f64_le_hex','branches'):
                            check(row[field]==old_row[field],'protected_native_'+field)
                        score=floats(row['candidate_scores_f64_le_hex']);check(len(score)==6,'candidate_score_width')
                        action=max((a for a in range(6) if row['legal'][a]),key=lambda a:(score[a],-a))
                        check(action==row['candidate_action'],'candidate_native_argmax');actions.append(action)
                    before,after,delta=paired_dp(nodes,actions)
                    diag,detail=charge_groups(rows)
                    check(diag==groups_stored[ordinal]['diagnostics'] and detail==groups_stored[ordinal]['groups'],'all_charge_diagnostic_groups')
                    check(diag==record['worlds'][ordinal]['diagnostics'],'world_diagnostic_summary');group_total.update(diag)
                    native_gain=(Q.from_float(quality['root_gross_gain']['lo']),Q.from_float(quality['root_gross_gain']['hi']))
                    check(native_gain[0]<=delta[0][0]<=delta[0][1]<=native_gain[1],'native_root_encloses_independent_DP')
                    check(quality==record['worlds'][ordinal]['quality'],'actual_quality_summary_binding')
                    changes=sum(row['baseline_action']!=row['candidate_action'] for row in rows)
                    check(changes==quality['changed_actions'],'changed_action_count')
                    worlds.append({'ordinal':ordinal,'states':len(rows),'root_gain':list(map(str,delta[0])),
                        'native_root_gain':list(map(str,native_gain)),'independent_state_signs':counts(delta),
                        'native_negative_states':quality['certified_negative_states'],'native_unresolved_states':quality['unresolved_states'],
                        'changed_actions':changes,'charge_diagnostics':diag})
            check(len(worlds)==64 and sum(w['states'] for w in worlds)==29215,'all_variant_worlds')
            mean_band=[sum(Q(w['root_gain'][j]) for w in worlds)/64 for j in (0,1)]
            native_mean=[sum(Q(w['native_root_gain'][j]) for w in worlds)/64 for j in (0,1)]
            summary=record['summary'];check(native_mean==[Q(summary['mean_root_gain'][k]) for k in ('lo','hi')],'original_mean_exact')
            check(dict(group_total)==summary['diagnostics'],'all_group_aggregates')
            check(sum(w['native_negative_states'] for w in worlds)==summary['negative_states'],'native_negative_count')
            if label!='mean_anchor_half':check(group_total['after_action_inconsistent']==group_total['after_terminal_inconsistent']==0,'zero_path_group_invariance')
            report['models'][label]={'changed_words':len(changed),'protected_words':4324-len(changed),
                'independent_mean_gain':list(map(str,mean_band)),'independent_mean_display':list(map(float,mean_band)),
                'native_mean_gain':list(map(str,native_mean)),
                'negative_states':sum(w['independent_state_signs']['negative'] for w in worlds),
                'unresolved_states':sum(w['independent_state_signs']['unresolved'] for w in worlds),
                'native_negative_states':summary['negative_states'],'native_unresolved_states':summary['unresolved_states'],
                'charge_diagnostics':dict(group_total),'worlds':worlds}
            print(json.dumps({'completed':label,'mean_display':list(map(float,mean_band))}),flush=True)
        for path in PINS:raw(path)
        report.update(status='PASS',inputs_unchanged=True,conditional_on_native_reference_enclosures=True,
                      no_population_inference=True,no_new_candidate_selection=True)
    except BaseException as error:report.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);COUNTS.update(algebra.COUNTS)
        report.update(checks=dict(COUNTS),check_count=sum(COUNTS.values()),finished_utc=datetime.now(timezone.utc).isoformat(),
            wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        data=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
        with (HERE/'RESULT.json').open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        print(json.dumps({'status':report['status'],'bytes':len(data),'sha256':digest(data),'wall_seconds':report['wall_seconds'],'error':report.get('error')}),flush=True)
    if report['status']!='PASS':raise SystemExit(1)


if __name__=='__main__':main()
