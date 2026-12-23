"""New eval-only8x8 content pairing, exact saved-law scores; no actor rerun."""
from fractions import Fraction as F

from audit_codec import quality, MODES, pair, rational
from eval_common import *

TABLES=MODES+('G',)


def evaluate(checked,packets,output):
    need(len(packets)==8 and [p['index'] for p in packets]==list(CONTEXTS)
         and all(p['split']=='eval' for p in packets),'Only the frozen eval cohort')
    cache,cache_rows={},[]
    tables_by_label={};diagonal_checks=[];total_leaves=0
    def score(mode,payload,target_index):
        target=packets[target_index]
        key=(mode,payload['identity']['sha256'],target['target_sha256'][mode])
        if key not in cache:
            value=quality(mode,payload['decoded'],target['targets'][mode])
            need(isinstance(value,F) and 0<=value<=1,'Exact unit-interval independent content score')
            row=dict(index=len(cache_rows),mode=mode,output_sha256=key[1],target_sha256=key[2],
                     value=pair(value))
            cache[key]=(row['index'],value)
            cache_rows.append(row)
        return cache[key]
    for label in LABELS:
        item=checked[label]
        need(len(item['records'])==len(item['payloads'])==8,'Complete8 saved laws per checkpoint')
        tables={name:[[F(0) for _ in CONTEXTS] for _ in CONTEXTS] for name in TABLES}
        for i,(tree,payloads) in enumerate(zip(item['records'],item['payloads'])):
            need(tree['context_index']==i and len(payloads)==76 and len(tree['leaves'])==73,
                 'Complete fixed source law row')
            scored=[[(score(payload['mode'],payload,j)) for j in CONTEXTS] for payload in payloads]
            ledger=[]
            for j in CONTEXTS:
                for k,leaf in enumerate(tree['leaves']):
                    values=[scored[p][j] for p in leaf['payload_ids']]
                    modal=[v for _index,v in values]
                    G=sum(modal,F(0))/8+min(modal)/2
                    count=leaf['count']
                    need(type(count) is int and count>0,'Positive original leaf mass')
                    weight=F(count,1024)
                    for mode in range(4):tables[MODES[mode]][i][j]+=weight*modal[mode]
                    tables['G'][i][j]+=weight*G
                    ledger.append(dict(output_context=i,target_context=j,leaf_index=k,
                        count=count,denominator=1024,payload_ids=leaf['payload_ids'],
                        score_cache_indices=[index for index,_v in values],
                        modal_quality=[pair(v) for v in modal],G=pair(G)))
                    if i==j:
                        need(G==rational(leaf['quality'])
                             and all(modal[m]==payloads[p]['quality']
                                     for m,p in enumerate(leaf['payload_ids'])),
                             'Every diagonal original leaf and all4 qualities agree')
            need(len(ledger)==584,'All8targets times73leaves retained')
            total_leaves+=len(ledger)
            output.json('pairing/'+label+'/context_%02d.leaves.json'%i,
                dict(schema='fixed-eval-pairing-exact-leaf-ledger-v1',
                     label=label,output_context=i,rows=ledger),1024**2)
        summaries={}
        for name,matrix in tables.items():
            need(all(len(row)==8 and all(0<=v<=1 for v in row) for row in matrix),'Complete8x8 unit table')
            D=sum((matrix[i][i] for i in CONTEXTS),F(0))/8
            B=sum((matrix[i][j] for i in CONTEXTS for j in CONTEXTS if i!=j),F(0))/56
            delta=D-B
            row_constant=all(row==matrix[0] for row in matrix)
            need(not row_constant or delta==0,'Input-independent scored rows imply zero contrast')
            uniform=sum((v for row in matrix for v in row),F(0))/64
            need(D-uniform==F(7,8)*delta,'Exact uniform-permutation expected pairing gap')
            summaries[name]=dict(matrix=[[pair(v) for v in row] for row in matrix],
                D=pair(D),B=pair(B),Delta=pair(delta),
                uniform_permutation_mean=pair(uniform),diagonal_minus_uniform=pair(D-uniform),
                all_scored_rows_identical=row_constant)
        original=item['summary']['pooled']
        need(summaries['G']['D']==original['exact_expectations']['G']
             and all(summaries[MODES[m]]['D']==original['exact_modal_quality'][m] for m in range(4)),
             'All5 original pooled diagonal metrics exactly reproduced')
        tables_by_label[label]=summaries
        diagonal_checks.append(dict(label=label,all584_leaf_target_diagonal_scores_checked=True,
                                    all5_pooled_diagonals_equal=True))
        output.json('pairing/'+label+'/MATRICES.json',
            dict(schema='fixed-eval-content-pairing-matrices-v1',label=label,tables=summaries),262144)
    need(total_leaves==9344 and len(cache_rows)<=9728,'Exact16*73*8 leaf combinations and finite score cache')
    output.json('pairing/QUALITY_CACHE.json',dict(schema='fixed-eval-content-quality-cache-v1',
        rows=cache_rows,key=['mode','output_sha256','target_sha256'],
        all_values_from_independent_codec_quality=True),4*1024**2)
    changes={name:{metric:pair(rational(tables_by_label['head8'][name][metric])-
                              rational(tables_by_label['initial'][name][metric]))
                   for metric in ('D','B','Delta','diagonal_minus_uniform')}
             for name in TABLES}
    report=dict(schema='fixed-checkpoint-eval-independent-content-pairing-v1',
        passed=True,checkpoint_order=list(LABELS),context_indices=list(CONTEXTS),
        metric_order=list(TABLES),tables=10,cells=640,leaf_target_combinations=9344,
        unique_quality_cache_rows=len(cache_rows),exact_diagonal_checks=diagonal_checks,
        head8_minus_initial=changes,
        probability_measure='Original positive integer tree mass count/1024; same output law for every target column',
        all_outputs_and_targets_within_eval_split=True,training_targets_read=False,
        candidate_or_checkpoint_reselection=False,
        metric_semantics='Original byte-Levenshtein and integer SSE similarities, not a semantic model metric',
        fees_or_CE_in_content_tables=False,actor_reruns=0,ML_imports=0,
        no_population_generalization_or_IID_CI=True,
        zero_Delta_converse_input_independence_claimed=False,
        all_cells_and_complete_leaf_ledgers_retained=True)
    output.json('pairing/RESULT.json',report,262144)
    return report
