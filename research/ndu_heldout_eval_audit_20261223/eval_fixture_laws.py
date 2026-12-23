"""Synthetic complete eval laws; no natural data, producer or model imports."""
from fractions import Fraction as F
import json
import struct
import audit_codec as codec
import audit_interval as interval
import audit_tree as tree
from audit_bundle import canonical, need, parse, sha
from eval_common import CALLS, METRICS, LABELS, CONTEXTS

HAND_FEE=F(1069,4096)
HAND_DEPTH=F(377,256)
HAND_DEPTH_MASS=(F(3,16),F(39,256),F(169,256))


def p(x):return [str(x.numerator),str(x.denominator)]


def ep(x):return dict(numerator=str(x.numerator),denominator=str(x.denominator))


class MemoryBundle:
    def __init__(self):
        self.raw={};self.files={};self.read_names=set()
    def add(self,name,raw):
        need(type(raw) is bytes,'Synthetic immutable bytes')
        if name in self.raw:
            need(self.raw[name]==raw,'Only identical payload deduplication')
            return self.files[name]
        self.raw[name]=raw;self.files[name]=dict(name=name,bytes=len(raw),sha256=sha(raw))
        return self.files[name]
    def put_json(self,name,value):return self.add(name,canonical(value))
    def read(self,name,cap=4194304):
        raw=self.raw[name];need(len(raw)<=cap,'Bounded synthetic input')
        need(self.files[name]==dict(name=name,bytes=len(raw),sha256=sha(raw)),'Fixture byte identity')
        self.read_names.add(name);return raw
    def json(self,name,cap=4194304):return parse(self.read(name,cap))
    @property
    def original_bytes(self):return sum(len(v) for v in self.raw.values())


def enclosed(atoms):
    """A wiring fixture from the already frozen kernel, not a new CE proof."""
    expanded=atoms if len(atoms)==584 else atoms*8
    independent=interval.enclosure(expanded)
    grid=1<<192
    x=independent['lower']*grid;y=independent['upper']*grid
    lo=F(x.numerator//x.denominator,grid)
    hi=F(-((-y.numerator)//y.denominator),grid)
    rewards=[F(a['reward_q32_raw'],1<<32) for a in atoms]
    lo=max(lo,min(rewards));hi=min(hi,max(rewards))
    raw=json.dumps(dict(eta_f64_bits='3ff0000000000000',atoms=atoms),
                   sort_keys=True,separators=(',',':')).encode()
    record=dict(schema='empirical-count-entropic-exact-input-interval-v1',input_sha256=sha(raw),
        atom_count=len(atoms),total_count=sum(a['count'] for a in atoms),eta_exact=ep(F(1)),grid_bits=192,
        work=dict(exp_terms=0,exp_squares=0,log_terms=0),center=ep(min(rewards)),maximum=ep(max(rewards)),
        partition_interval=dict(lower=ep(F(1,sum(a['count'] for a in atoms))),upper=ep(F(1))),
        ce_interval=dict(lower=ep(lo),upper=ep(hi)),ce_width=ep(hi-lo),f64_point=None,
        interval_for_declared_exact_inputs=True,input_provenance_verified=False,population_error_bound=None,
        production_adopted=False,candidate_accepted=False)
    return raw,record


def hand_metric(text_match):
    G=F(1) if text_match else F(3,8)
    return dict(exact_expectations={k:p(v) for k,v in dict(
        G=G,fee=HAND_FEE,reward=G-HAND_FEE,depth=HAND_DEPTH,completion=F(1),failure=F(0),
        text_invalid=F(0),text_empty=F(0),text_bytes=F(1)).items()},
        exact_modal_quality=[p(F(int(text_match))),p(F(1)),p(F(1)),p(F(1))],
        exact_modal_completion=[p(F(1))]*4,exact_depth_mass=[p(v) for v in HAND_DEPTH_MASS])


def pair_value(value):return F(int(value[0]),int(value[1]))


def differences(a,b):
    def endpoint(value):return F(int(value['numerator']),int(value['denominator']))
    lower=endpoint(b['ce_interval']['lower'])-endpoint(a['ce_interval']['upper'])
    upper=endpoint(b['ce_interval']['upper'])-endpoint(a['ce_interval']['lower'])
    def diff(key):return [p(pair_value(y)-pair_value(x)) for x,y in zip(a[key],b[key])]
    return dict(exact_expectation_changes={k:p(pair_value(b['exact_expectations'][k])-
        pair_value(a['exact_expectations'][k])) for k in METRICS},
        exact_modal_quality_changes=diff('exact_modal_quality'),
        exact_modal_completion_changes=diff('exact_modal_completion'),exact_depth_mass_changes=diff('exact_depth_mass'),
        CE_difference=dict(quantized_interval=[p(lower),p(upper)],
            unquantized_interval=[p(lower-F(1,1<<32)),p(upper+F(1,1<<32))],
            quantization_expansion_each_side='1/4294967296',statistical_confidence_interval=False))

def build(frozen_fixture):
    """Return original-like bytes, bank-interface packets, and mock report."""
    bundle=MemoryBundle()
    common_raw,_=frozen_fixture.synthetic_media()
    packets=[]
    for i in CONTEXTS:
        raw=[bytes([65+i]),*common_raw[1:]]
        decoded=[codec.decode(m,v) for m,v in enumerate(raw)]
        packets.append(dict(index=i,split='eval',mask_f32=struct.pack('<4f',1,1,1,1),
            targets=decoded,target_sha256=[sha(v) for v in raw]))
    summaries={};interval_cache={}
    for label in LABELS:
        context_rows=[];all_atoms=[]
        for i in CONTEXTS:
            outputs=[bytes([65+i if label=='initial' else 65]),*common_raw[1:]]
            values=[codec.decode(m,v)[1] for m,v in enumerate(outputs)]
            files,record,mask=frozen_fixture.fixture(outputs,values)
            for n,raw in files.items():bundle.add(n,raw)
            state=struct.pack('<16f',*([i/16]*16))
            rootkey=(state,mask);record['context_index']=i
            record['target_sha256']=packets[i]['target_sha256']
            record['initial_public_sha256']=frozen_fixture.digest(rootkey)
            record['policy_nodes'][0]['state_f32_hex']=state.hex()
            record['policy_nodes'][0]['public_history_sha256']=record['initial_public_sha256']
            for j,branch in enumerate(record['first_branches']):
                action=branch['first_action']
                key=rootkey+(bytes([action]),outputs[action])
                record['policy_nodes'][j+1]['public_history_sha256']=frozen_fixture.digest(key)
                branch['public_key']=frozen_fixture.digest(key)
            for row in record['payloads']:
                mode=codec.MODES.index(row['mode'])
                row['quality']=p(codec.quality(mode,codec.decode(mode,outputs[mode]),packets[i]['targets'][mode]))
            G=F(1) if label=='initial' or i==0 else F(3,8)
            atoms=[]
            for row in record['leaves']:
                fee=F((10,15,19)[row['depth']],64);reward=G-fee
                row.update(quality=p(G),reward=p(reward),reward_q32_raw=tree.q32(reward))
                atoms.append(dict(count=row['count'],reward_q32_raw=row['reward_q32_raw'],
                                  continuation_f64_bits='0000000000000000'))
            prefix='actual/'+label
            bundle.put_json(prefix+'/tree_%02d.json'%i,record)
            cache_key=tuple((a['count'],a['reward_q32_raw']) for a in atoms)
            if cache_key not in interval_cache:interval_cache[cache_key]=enclosed(atoms)
            input_raw,ce=interval_cache[cache_key]
            path='evaluations/'+label+'/context_%02d'%i
            ri=bundle.add(path+'.interval_input.json',input_raw)
            rc=bundle.put_json(path+'.interval.json',ce)
            metric=dict(hand_metric(label=='initial' or i==0),context_index=i,
                target_sha256=packets[i]['target_sha256'],interval_input=ri,interval_original=rc,
                ce_interval=ce['ce_interval'])
            bundle.put_json(path+'.metrics.json',metric)
            context_rows.append(metric);all_atoms.extend(atoms)
        raw,ce=enclosed(all_atoms)
        bundle.add('actual/'+label+'/interval_input.json',raw)
        bundle.put_json('actual/'+label+'/interval.json',ce)
        means={k:p(sum((pair_value(row['exact_expectations'][k]) for row in context_rows),F(0))/8)
               for k in METRICS}
        modal=[p(sum((pair_value(row['exact_modal_quality'][m]) for row in context_rows),F(0))/8)
               for m in range(4)]
        bundle.put_json('actual/'+label+'/summary.json',dict(
            exact_expectations={k:means[k] for k in ('G','fee','reward','depth','text_invalid','text_empty','text_bytes')},
            exact_modal_quality=modal,wall_seconds=0.125,calls=CALLS))
        summary=dict(schema='fixed-pair-eval-complete-summary-v1',label=label,context_indices=list(CONTEXTS),
            per_context=context_rows,pooled=dict(exact_expectations=means,exact_modal_quality=modal,
                exact_modal_completion=[p(F(1))]*4,exact_depth_mass=[p(v) for v in HAND_DEPTH_MASS],
                ce_interval=ce['ce_interval']),pooled_CE_is_not_mean_context_CE=True,
            completion_requires_valid_all_modalities_and_nonempty_text=True)
        bundle.put_json('evaluations/'+label+'.json',summary)
        summaries[label]=summary
    paired_rows=[];controls=[]
    for i in CONTEXTS:
        paired_rows.append(dict(context_index=i,**differences(
            summaries['initial']['per_context'][i],summaries['head8']['per_context'][i])))
        controls.append(dict(context_index=i,node_fields_equal={k:True for k in (
            'state_f32_hex','policy_f32_hex','integer_counts','normalized_represented_probabilities','remaining_refines')},
            nontext_occurrences_compared=57,all_nontext_raw_bytes_equal=True,
            nontext_recorded_head_digests_equal=True,raw_head_array_replay_claimed=False,
            initial_public_sha_equal=True,child_public_history_equal_count=8 if i==0 else 6,
            child_public_history_equality_required=False))
    comparison=dict(schema='fixed-pair-initial-head8-eval-comparison-v1',direction='head8-minus-initial',
        per_context=paired_rows,pooled=differences(summaries['initial']['pooled'],summaries['head8']['pooled']),
        controls=dict(schema='fixed-pair-head-only-eval-controls-v1',passed=True,per_context=controls,
                      all_raw_media_compared=True,ML_forward_independently_replayed=False),
        negative_zero_and_positive_results_all_retained=True,candidate_selected=False,
        optimizer_updates=0,population_improvement_claimed=False,reused_eval_cohort=True,
        pristine_unseen_test_claimed=False,content_pairing_requires_separate_frozen_eval_reader=True)
    bundle.put_json('evaluations/paired.json',comparison)
    report=dict(exact_pooled_comparison=comparison['pooled'],paired_head_only_controls_passed=True)
    scope=dict(schema='fixed-eval-synthetic-law-fixture-v1',
        natural_input_or_output_used=False,neural_provenance_fields_mock=True,
        native_environment_source_checkpoint_bindings_not_exercised=True,
        model_or_producer_imported=False,interval_records_from_frozen_independent_enclosure=True,
        original_partition_endpoints_only_broad_admissible_fixture=True,
        hand_initial=dict(D=p(F(1)),B=p(F(3,8)),Delta=p(F(5,8))),
        hand_head8=dict(D=p(F(29,64)),B=p(F(29,64)),Delta=p(F(0))),
        hand_permutation_initial_gap=p(F(35,64)),hand_fee=p(HAND_FEE),hand_depth=p(HAND_DEPTH))
    return bundle,packets,report,scope
