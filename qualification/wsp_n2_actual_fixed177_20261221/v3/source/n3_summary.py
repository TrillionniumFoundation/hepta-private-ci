"""Same fixed four saved endpoints; exact stratified and uniform-root summaries."""
from fractions import Fraction as F
from value_io import need
from support_contract import LAWS,ARMS
from single_value_summary import differences

BASELINES=ARMS+('shared_e6',)
def summarize(rows):
    out={}
    for law in LAWS:
        out[law]={}
        for arm in BASELINES:
            rs=[r['paired'][law][arm] for r in rows];ds=[F(x['root_delta_exact']) for x in rs]
            avg=sum(ds,F(0))/len(ds)
            out[law][arm]={'worlds':len(rs),'states':sum(x['states'] for x in rs),
              'positive_states':sum(x['positive'] for x in rs),'zero_states':sum(x['zero'] for x in rs),
              'negative_states':sum(x['negative'] for x in rs),'positive_roots':sum(x>0 for x in ds),
              'zero_roots':sum(x==0 for x in ds),'negative_roots':sum(x<0 for x in ds),
              'root_mean_delta_exact':str(avg),'root_mean_delta_display':float(avg),
              'root_min_delta_exact':str(min(ds)),'root_max_delta_exact':str(max(ds)),
              'negative_root_cases':[r['case_id'] for r,d in zip(rows,ds) if d<0]}
    return out

def aggregate(records,case_summaries):
    need(len(records)==len(case_summaries)==177,'all177, no missing-as-zero')
    groups={}
    for rec,row in zip(records,case_summaries):
        need(rec['case_id']==row['case_id'],'same original order')
        groups.setdefault(rec['source_group']+'/'+rec['stratum'],[]).append(row)
    retention={a:{'all177_states_nondecreasing':all(x['paired'][l][a]['negative']==0 for x in case_summaries for l in LAWS),
                  'all177_roots_nondecreasing':all(F(x['paired'][l][a]['root_delta_exact'])>=0 for x in case_summaries for l in LAWS)}
               for a in BASELINES}
    return {'stratified_exact_comparisons':{k:summarize(v) for k,v in groups.items()},
       'fixed_uniform177_root_diagnostic':summarize(case_summaries),
       'full177_retention_vs_each_saved_endpoint':retention,'uniform_mean_is_new_general_NDU_objective':False,
       'new_holdout_claimed':False,'candidate_selected_from_report':False,'prior_results_reclassified':False,
       'new_deployment_admission':False}
