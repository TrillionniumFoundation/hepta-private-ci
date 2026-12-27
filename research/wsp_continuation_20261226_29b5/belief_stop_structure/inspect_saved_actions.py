"""Read original, exposed action receipts without executing a model or environment."""
from pathlib import Path
from collections import Counter
import argparse, gzip, hashlib, json, math, struct, time


def require(ok, name):
    if not ok:
        raise ValueError(name)


def doubles(hex_string, n):
    require(type(hex_string) is str and len(hex_string) == 16*n, 'F64_EXTENT')
    values = struct.unpack('<'+'d'*n, bytes.fromhex(hex_string))
    require(all(math.isfinite(x) for x in values), 'FINITE_F64')
    return values


def new_counts():
    return {'rows':0, 'action_counts':Counter(), 'deadline_rows':0,
            'stop_rows':0, 'belief_exact_half':0, 'belief_logit_exact_zero':0,
            'half_with_nonzero_logit':0, 'saturated_belief':0,
            'terminal_rows':0, 'terminal_with_self_belief_between_3_8_and_5_8':0,
            'deadline_terminal_rows':0,
            'deadline_terminal_with_self_belief_between_3_8_and_5_8':0,
            'negative_terminal_max':0}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--saved-actions',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists(),'NEW_OUTPUT_REQUIRED')
    t0=time.perf_counter();c0=time.process_time()
    files=sorted(a.saved_actions.rglob('*.jsonl.gz'))
    require(len(files)==256,'FIXED_COMPLETE_EXPOSED_BATCH_256')
    source_rows=[];by={};total=0;invariants=Counter()
    for path in files:
        raw=path.read_bytes()
        source_rows.append({'path':str(path.relative_to(a.saved_actions)),
                            'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
        cohort=path.relative_to(a.saved_actions).parts[0]
        require(cohort in ('iid','ood'),'COHORT_DIRECTORY')
        for line in gzip.decompress(raw).splitlines():
            row=json.loads(line)
            require(row['original_full_predict'] is True,'ORIGINAL_FULL_PREDICT')
            require(row['no_law_or_exact_fee_model_input'] is True,'SAVED_INPUT_SCOPE')
            label=row['label'];require(label in ('e6','direct','adam'),'FROZEN_THREE_ARMS')
            pred=row['prediction_f64le_hex']
            q=doubles(pred['q6'],6);belief,=doubles(pred['belief'],1)
            out=doubles(pred['out4'],4)
            doubles(pred['mass'],33);doubles(pred['bank'],9)
            legal=row['legal']
            require(type(legal) is list and legal==sorted(set(legal)),'ORDERED_LEGAL')
            require(all(type(x) is int and 0<=x<=5 for x in legal),'LEGAL_RANGE')
            require(all(x in legal for x in (0,4,5)),'STOP_AND_BOTH_TERMINALS_LEGAL')
            require(pred['q6'][:16]=='0000000000000000','POSITIVE_ZERO_STOP')
            require(0<=belief<=1,'BELIEF_PROBABILITY')
            require(q[1:4]==out[:3],'CONTINUATION_OUTPUT_IDENTITY')
            require(q[4]==1-2*belief and q[5]==2*belief-1,'ACTUAL_TERMINAL_CONSTRUCTION')
            require(q[4]==-q[5],'EXACT_OPPOSITE_TERMINAL_VALUES')
            expected=min(legal,key=lambda act:(-q[act],act))
            require(expected==row['action'],'SAVED_ARGMAX_WITH_FIRST_TIE')
            is_stop=(expected==0)
            stop_condition=(belief==0.5 and all(q[k]<=0 for k in legal if k in (1,2,3)))
            require(is_stop==stop_condition,'EXACT_STOP_CHARACTERIZATION')
            require((max(q[4:])==0)==(belief==0.5),'TERMINAL_ZERO_EQ_HALF')
            require(row['tick'] in range(7),'TASK_TICK')
            k=cohort+'/'+label
            z=by.setdefault(k,new_counts());z['rows']+=1
            z['action_counts'][str(expected)]+=1
            z['deadline_rows']+=row['tick']==6
            z['stop_rows']+=is_stop
            z['belief_exact_half']+=belief==0.5
            z['belief_logit_exact_zero']+=out[3]==0
            z['half_with_nonzero_logit']+=(belief==0.5 and out[3]!=0)
            z['saturated_belief']+=belief in (0,1)
            z['negative_terminal_max']+=max(q[4:])<0
            term=expected in (4,5)
            mild=3/8<belief<5/8
            z['terminal_rows']+=term
            z['terminal_with_self_belief_between_3_8_and_5_8']+=term and mild
            z['deadline_terminal_rows']+=term and row['tick']==6
            z['deadline_terminal_with_self_belief_between_3_8_and_5_8']+=term and mild and row['tick']==6
            total+=1
            invariants['complete_F64_output_rows']+=1
    require(len(by)==6,'ALL_THREE_LABELS_AND_TWO_COHORTS')
    result={'schema':'hepta.wsp.saved-belief-stop-structure.v1',
            'status':'complete_saved_receipt_inspection',
            'input_files':len(files),'input_action_rows':total,'groups':by,
            'invariants':dict(invariants),'new_model_forward_calls':0,
            'new_environment_calls':0,'new_worlds':0,'new_training_steps':0,
            'new_weight_edits':0,'population_quality_claim':False,
            'scope':'All saved action rows in the complete exposed three-arm batch; not unique states, occupancies, rewards or fresh validation.',
            'self_belief_range_is_not_true_posterior_or_realized_regret':True,
            'source_files':{'bytes':sum(x['bytes'] for x in source_rows),
                            'sha256_of_canonical_manifest':hashlib.sha256(json.dumps(source_rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()},
            'internal_process_CPU_seconds':time.process_time()-c0,
            'internal_wall_seconds':time.perf_counter()-t0}
    a.output.mkdir(parents=True)
    (a.output/'INPUT_MEMBERS.private.json').write_text(json.dumps(source_rows,indent=2,sort_keys=True)+'\n')
    (a.output/'RESULT.public.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
