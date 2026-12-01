"""Only authenticated consecutive five-arm observations enter this new family."""
from fractions import Fraction
from pathlib import Path
import math
import struct
import sys
import time
import traceback
import controller as C
import sequential_statistics as E
from cohort_contract import ARMS

GUARDS=("PDI_GUARD","REACHED_A_GUARD")

def unpack(word):
    if type(word) is not str or len(word)!=16:raise ValueError('one exact F64 word')
    value=struct.unpack('<d',bytes.fromhex(word))[0]
    if not math.isfinite(value):raise ValueError('finite retained utility/difference')
    return value

def collect(root,count,work,budget,progress=None):
    root=Path(root);method=C.read(root/'METHOD_PROTOCOL.json');plan=C.read(root/'BATCH_PLAN_SEAL.json')
    if type(count) is not int or not 1<=count<=64 or len(plan['jobs'])!=64:
        raise ValueError('bounded original predeclared prefix')
    utilities={d:{a:[] for a in ARMS} for d in E.DOMAINS}
    differences={d:{a:[] for a in ARMS[1:]} for d in E.DOMAINS}
    descriptive={d:{a:[] for a in ("EDIT","GD128_FULL","GD128_EIGHTH")} for d in E.DOMAINS}
    guarded={d:{g:[] for g in GUARDS} for d in E.DOMAINS};lineage=[];cost=[]
    if progress is not None:progress.update(stage='AUTHENTICATE_PREFIX',lineage=lineage)
    for index,entry in enumerate(plan['jobs'][:count]):
        budget();job=root/entry['name'];ack=C.saved(job);record=C.read(job/'READBACK.json')['record']
        p=C.read(job/'source/PROTOCOL.json');domain='IID' if index%2==0 else 'OOD'
        if (entry['name']!=f'batches/{index:03}' or record['mode']!='BATCH'
                or record['batch_index']!=index or p['batch_index']!=index
                or p['source_files']!=method['source_files'] or len(record['worlds'])!=32
                or record['domain']!=domain or C.pin((job/'REQUEST.json').read_bytes())!=entry['request']
                or p['draw_seal']!=plan['draw_seal'] or p['draw_owner_admission']!=plan['draw_owner_admission']):
            raise ValueError('fixed order/source/cohort/draw and complete common five-arm readback')
        for i,row in enumerate(record['worlds']):
            if row['index']!=i:raise ValueError('no skipped or reordered world')
            for arm in ARMS:utilities[domain][arm].append(unpack(row['utility_f64_le_hex'][arm]))
            for arm in ARMS[1:]:differences[domain][arm].append(unpack(row['differences_f64_le_hex'][arm]))
            for arm in descriptive[domain]:
                descriptive[domain][arm].append(unpack(row['fixed48_descriptive_differences_f64_le_hex'][arm]))
            for guard in GUARDS:guarded[domain][guard].append(row['oracle_whole_policy_guards'][guard])
        lineage.append(dict(index=index,readback=C.pin((job/'READBACK.json').read_bytes()),library=ack))
        cost.append(dict(index=index,whole_science_owner=C.read(job/'OUTER_EXIT.json'),
            whole_readback=C.read(job/'READBACK_EXIT.json'),packaging=C.read(job/'PACKAGE.json')))
        work['complete_batches_consumed']=work.get('complete_batches_consumed',0)+1
        budget()
    return dict(utilities=utilities,differences=differences,descriptive=descriptive,
        guarded=guarded,lineage=lineage,costs=cost,method=C.pin((root/'METHOD_PROTOCOL.json').read_bytes()))

def primary(data):
    return {d:data['differences'][d]['FIXED48'] for d in E.DOMAINS}

def checkpoint(root,last_index,work,budget):
    if type(last_index) is not int or not 7<=last_index<64 or last_index%2!=1:
        raise ValueError('first full128+128 then complete32+32 boundaries only')
    data=collect(root,last_index+1,work,budget)
    decision=E.continuation(primary(data),work,budget)
    return dict(schema='hepta-fixed48-fresh5-authenticated-cycle-v1',
        method_protocol=data['method'],last_completed_batch=last_index,
        complete_batches=last_index+1,lineage=data['lineage'],decision=decision,
        observations_sha256={d:C.pin(b''.join(struct.pack('<d',v) for v in primary(data)[d])) for d in E.DOMAINS},
        no_model_or_DP_calls=True,positive_confirmation=False,production_adoption=False)

def describe(values):
    if not values:return dict(n=0)
    exact=[Fraction.from_float(v) for v in values]
    return dict(n=len(values),exact_mean_of_represented_words=E.pair(sum(exact,Fraction())/len(exact)),
        mean_display=float(sum(exact,Fraction())/len(exact)),
        minimum_word=struct.pack('<d',min(values)).hex(),maximum_word=struct.pack('<d',max(values)).hex(),
        positive=sum(v>0 for v in exact),negative=sum(v<0 for v in exact),zero=sum(v==0 for v in exact),
        below_represented_minus_005=sum(v<E.BAD for v in exact))

def available(root):
    root=Path(root);count=0;gap=False
    for index in range(64):
        present=(root/f'batches/{index:03}/LIBRARY_SAVED.json').exists()
        if present and gap:raise ValueError('nonconsecutive authenticated prefix forbidden')
        if present:count+=1
        else:gap=True
    return count

def evaluate(root,work,budget,progress=None):
    progress={} if progress is None else progress
    root=Path(root);count=available(root)
    if count==0:raise ValueError('no completely authenticated batch')
    if (count<8 or count%2) and not (root/'STUDY_STOP.json').exists():
        raise ValueError('no quality aggregation before fixed128+128 or between an incomplete pair')
    progress['complete_batches_requested']=count
    data=collect(root,count,work,budget,progress);values=primary(data)
    balanced=count>=8 and count%2==0
    progress.update(stage='STATISTICS',statistical_prefix={})
    evidence=E.evaluate(values,work,budget,progress=progress['statistical_prefix']) if balanced else None
    progress['statistical_evidence']=evidence
    # A resource/source/unknown stop never becomes a positive quality result.
    operational_stop=(root/'STUDY_STOP.json').exists()
    complete=count==64 and not operational_stop
    status=('INCOMPLETE_OPERATIONAL_PREFIX' if operational_stop or not balanced else evidence['status'])
    positive=complete and evidence is not None and evidence['positive_confirmation']
    descriptions={};progress.update(stage='DESCRIPTIONS',descriptions=descriptions)
    for domain in E.DOMAINS:
        descriptions[domain]=dict(
            utility={a:describe(v) for a,v in data['utilities'][domain].items()},
            paired_to_KEEP={a:describe(v) for a,v in data['differences'][domain].items()},
            fixed48_vs_other_descriptive={a:describe(v) for a,v in data['descriptive'][domain].items()})
        guards={}
        for guard,rows in data['guarded'][domain].items():
            delta=[unpack(r['difference_f64_le_hex']) for r in rows]
            utility=[unpack(r['utility_f64_le_hex']) for r in rows]
            guards[guard]=dict(paired_to_KEEP=describe(delta),utility=describe(utility),
                selected_fixed48=sum(r['accepted_fixed48'] for r in rows),
                selected_KEEP=sum(not r['accepted_fixed48'] for r in rows),
                known_complete_graph_oracle=True,zero_harm_by_construction=True,
                independent_neural_generalization_discovery=False,extra_head_or_DP_calls=0)
        descriptions[domain]['oracle_guards']=guards
    words=b''.join(struct.pack('<d',v) for d in E.DOMAINS for v in values[d])
    progress['stage']='FINAL_BUDGET'
    budget()
    return dict(schema='hepta-fit53-fixed48-five-arm-family-v1',status=status,
        complete_batches=count,per_domain_n={d:len(values[d]) for d in E.DOMAINS},
        maximum_family_complete=complete,positive_confirmation=positive,
        statistical_evidence=evidence,descriptions=descriptions,lineage=data['lineage'],costs=data['costs'],
        primary_observation_pin=C.pin(words),observation_order='IID then OOD, original per-domain order',
        fixed48_B0_research_not_original_R0=True,production_adoption=False,
        old_edit_and_GD_descriptive_not_matched_radius_or_training_budget=True,
        empirical_tail_gate_is_study_criterion_not_a_population_tail_lower_bound=True,
        original8192_unknown_suffix_unchanged=True,
        source_sampling_assumptions_not_proved_by_arithmetic=True),words

def main(root):
    started=time.monotonic();work={};progress={};root=Path(root);error=None
    def budget():
        if time.process_time()>20 or time.monotonic()-started>30:
            raise TimeoutError('statistics20CPU/30wall; no scientific replay')
    try:
        result,raw=evaluate(root,work,budget,progress)
        count=result['complete_batches']
        result.update(work=work,cpu_before_final=time.process_time(),wall_before_final=time.monotonic()-started)
        progress['stage']='WRITE_OBSERVATIONS'
        C.put(root/f'FAMILY_OBSERVATIONS_{count:03}.f64',raw)
        progress['stage']='WRITE_FINAL'
        C.record(root/f'FAMILY_RESULT_{count:03}.json',result)
    except BaseException as exc:
        error=exc
        C.record(root/'FAMILY_FAILURE.json',dict(status='FAILED',error=dict(type=type(exc).__name__,message=str(exc)[:1024]),
            traceback=traceback.format_exc(),progress=progress,work=work,
            self_cpu_before_final=time.process_time(),wall_before_final=time.monotonic()-started,
            positive_confirmation=False,automatic_retry=False,head_or_DP_calls=0))
    if error is not None:raise error

if __name__=='__main__':main(sys.argv[1])
