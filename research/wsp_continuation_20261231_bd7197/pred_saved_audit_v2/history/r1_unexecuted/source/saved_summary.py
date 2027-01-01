"""Exact aggregation of already-saved score scalars; no predictor or scorer invocation."""
from fractions import Fraction
import audit_common as A
from saved_formats import METHODS
BASE=('latent_nll','latent_brier','classification_utility','observation_nll','observation_brier',
      'conditional_latent_kl','conditional_latent_brier','conditional_classification_regret',
      'conditional_observation_kl','conditional_observation_brier')
FIELDS=BASE+('terminal_latent_nll','terminal_classification_utility','raw_latent_nll','maximum_normalization_shift')
COMPARISONS=(('gaussian','rho_1_128'),('gaussian','rho_0'),('direct','rho_1_128'),
             ('direct','rho_0'),('gaussian','direct'),('rho_1_128','rho_0'))
TOL=Fraction.from_float(1e-10)
def F(x):
    A.finite(x);return Fraction(x)
def same(x,y,label):
    A.need(abs(F(x)-y)<=TOL,label)
def exact_json(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'nearest_display_float':float(x)}
def stream_values(record):
    result={}
    for method in METHODS:
        rows=record['per_step_scores'][method]
        A.need(type(rows)is list and len(rows)==64,'ALL_64_SAVED_SCORE_ROWS')
        columns=[[] for _ in range(12)]
        for t,row in enumerate(rows):
            A.need(type(row)is list and len(row)==13,'EXACT_13_SCORE_FIELDS')
            for x in row:A.finite(x)
            A.need(type(row[12])is int and row[12] in (-1,1),'SAVED_ACTION_DOMAIN')
            A.need(type(row[2])is int and row[2]==int(row[12]==record['latent_truth'][t]),'SAVED_ACTION_UTILITY_INTEGER_CONSISTENCY')
            for i in (0,1,3,4,6,7,9,10):A.need(row[i]>=0,'NONNEGATIVE_SCALAR_METRIC')
            # Stored KL and raw unnormalized NLL remain unclipped, including roundoff-negative values.
            for i in range(12):columns[i].append(F(row[i]))
            A.COUNTS['saved_score_rows_aggregated']+=1
        d={name:sum(columns[i],Fraction())/64 for i,name in enumerate(BASE)}
        d.update(terminal_latent_nll=columns[0][-1],terminal_classification_utility=columns[2][-1],
                 raw_latent_nll=sum(columns[11],Fraction())/64,maximum_normalization_shift=max(columns[10]))
        A.need(set(record['metrics'][method])==set(FIELDS),'COMPLETE_14_STREAM_METRICS')
        for name,value in d.items():same(record['metrics'][method][name],value,'SAVED_ROW_TO_STREAM_AGGREGATION')
        result[method]=d
    return result
def audit_family(records,reported):
    A.need(len(records)==32 and reported['independent_pairs']==16 and reported['dependent_flows']==32,'16_INDEPENDENT_PAIR_UNITS')
    streams=[stream_values(x) for x in records]
    pairs=[]
    A.need(type(reported['pairs'])is list and len(reported['pairs'])==16,'REPORTED_PAIR_COUNT')
    for i in range(16):
        A.need((records[2*i]['pair'],records[2*i+1]['pair'],records[2*i]['mirror'],records[2*i+1]['mirror'])==(i,i,1,-1),'FIXED_PAIR_MEMBERS')
        p={m:{k:(streams[2*i][m][k]+streams[2*i+1][m][k])/2 for k in FIELDS} for m in METHODS}
        given=reported['pairs'][i]
        A.need(type(given['pair'])is int and given['pair']==i and set(given['values'])==set(METHODS),'REPORTED_PAIR_IDENTITY')
        for m in METHODS:
            A.need(set(given['values'][m])==set(FIELDS),'REPORTED_PAIR_FIELDS')
            for k in FIELDS:
                same(given['values'][m][k],p[m][k],'PAIR_FROM_STORED_SCORE_ROWS')
                A.COUNTS['pair_metric_values']+=1
        pairs.append(p)
    A.need(set(reported['means'])==set(METHODS),'REPORTED_ALL_METHOD_MEANS')
    means={m:{k:sum((p[m][k] for p in pairs),Fraction())/16 for k in FIELDS} for m in METHODS}
    for m in METHODS:
        A.need(set(reported['means'][m])==set(FIELDS),'REPORTED_MEAN_FIELDS')
        for k in FIELDS:same(reported['means'][m][k],means[m][k],'FAMILY_PAIR_UNIT_MEAN')
    A.need(set(reported['comparisons'])=={a+'_minus_'+b for a,b in COMPARISONS},'ALL_SIX_FIXED_COMPARISONS')
    comparisons={}
    for first,second in COMPARISONS:
        key=first+'_minus_'+second;fields=reported['comparisons'][key]
        A.need(set(fields)==set(FIELDS),'ALL_14_COMPARISON_FIELDS')
        comparisons[key]={}
        for name in FIELDS:
            d=[p[first][name]-p[second][name] for p in pairs]
            mean=sum(d,Fraction())/16
            variance=sum(((x-mean)**2 for x in d),Fraction())/15
            r=fields[name]
            A.need(set(r)=={'delta','pair_differences','sample_sd','descriptive_bootstrap_interval'} and len(r['pair_differences'])==16,'COMPARISON_COMPLETE_SCHEMA')
            for original,exact in zip(r['pair_differences'],d):same(original,exact,'16_PAIR_DIFFERENCES')
            same(r['delta'],mean,'PAIRED_DELTA')
            sd=F(r['sample_sd']);A.need(sd>=0,'NONNEGATIVE_REPORTED_SD')
            A.need(max(Fraction(),sd-TOL)**2<=variance<=(sd+TOL)**2,'SD_EXACT_VARIANCE_INTERVAL')
            interval=r['descriptive_bootstrap_interval'];A.need(len(interval)==2,'TWO_REPORTED_BOOTSTRAP_ENDPOINTS')
            lo,hi=map(F,interval)
            A.need(min(d)-TOL<=lo<=hi<=max(d)+TOL,'BOOTSTRAP_RANGE_ONLY_CHECK')
            comparisons[key][name]={'delta_from_exact_saved_rows':float(mean),
               'exact_pair_variance':exact_json(variance),'producer_sample_sd_verified_within_original_tolerance':r['sample_sd'],
               'producer_descriptive_bootstrap_interval_only':interval,
               'bootstrap_indices_not_saved_and_not_replayed':True}
    exact_pairs=[{'pair':i,'values':{m:{k:exact_json(v) for k,v in p[m].items()} for m in METHODS}} for i,p in enumerate(pairs)]
    return {'independent_seed_pairs':16,'dependent_mirrored_flows':32,
            'all_stream_and_pair_metrics_verified':True,
            'means_from_exact_saved_rows':{m:{k:float(v) for k,v in d.items()} for m,d in means.items()},
            'comparisons':comparisons,'exact_pairs':exact_pairs,
            'original_metric_tolerance':1e-10,'all_14_metrics_including_terminal_and_adverse_directions_retained':True,
            'NLL_Brier_KL_not_recomputed_from_predictions':True,
            'original_saved_numeric_verifier_evidence_is_separate':True,
            'no_RNG_or_bootstrap_reexecution':True}
