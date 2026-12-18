"""Independent standard-library ledger readback; no grading or inference."""
from fractions import Fraction
from pathlib import Path
from collections import Counter
import hashlib, json, sys, time, os

ROOT=Path('/home/qian-qi/work/wsp-qwen-config-reanalysis-20261205-v1')
HERE=Path(__file__).resolve().parent
CONDS=('think35__base','think35__edited','nothink35__base','nothink35__edited','think35t10__base')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb')as f:
        for block in iter(lambda:f.read(65536),b''):h.update(block)
    return h.hexdigest()
def load(p):return json.loads(p.read_text())
def stats(values):
    n=len(values); total=sum(values,Fraction())
    mean=total/n
    variance=(sum((x*x for x in values),Fraction())-total*total/n)/(n-1)
    return str(mean),str(variance)
def main():
    start=time.monotonic(); cpu=time.process_time();checks=0
    def check(v):
        nonlocal checks
        checks+=1
        assert v,checks
    plan=load(HERE/'PLAN.json')
    for f in plan['inputs']:
        p=Path(f['path']);check(p.stat().st_size==f['bytes'] and sha(p)==f['sha256'])
    r=load(ROOT/'analysis_v2/RESULT.json')
    check(r['status']=='PASS_COMPLETE_REGRADING_AND_INDEPENDENT_STATISTICS')
    check(r['graded_answers']==10000 and r['conditions_completed']==list(CONDS))
    bykey={}; counts={c:Counter()for c in CONDS};per={c:{}for c in CONDS}
    with (ROOT/'analysis_v2/PER_ANSWER.jsonl').open()as stream:
        for line in stream:
            x=json.loads(line);c=x['condition'];key=(c,x['id'],x['sample'])
            check(c in CONDS and key not in bykey and type(x['correct'])is bool)
            check(type(x['sample'])is int and 0<=x['sample']<4)
            check(x['finish_reason']in ('stop','length'))
            check(type(x['n_tokens'])is int and 0<=x['n_tokens']<=(8192 if c.startswith('nothink')else 32768))
            check(len(x['raw_line_sha256'])==64 and len(x['gold_sha256'])==64)
            bykey[key]=x;per[c].setdefault(x['id'],{})[x['sample']]=int(x['correct'])
            z=counts[c];z['answers']+=1;z['correct']+=x['correct'];z[x['finish_reason']]+=1
            z['correct_'+x['finish_reason']]+=x['correct'];z['tokens_total']+=x['n_tokens']
            z['no_extracted_answer']+=x['missing_box'];z['empty_gold_parse']+=x['empty_gold_parse']
            z['empty_pred_parse']+=x['empty_pred_parse'];z['parser_events']+=x['parser_events']
            z['timeout_text_events']+=x['timeout_text_events']
            check(not x['correct']or(not x['missing_box']and not x['empty_gold_parse']and not x['empty_pred_parse']))
    check(len(bykey)==10000)
    p=load(ROOT/'analysis_v2/PER_PROBLEM.json');ids=sorted(per[CONDS[0]])
    check(p['ids']==ids and len(ids)==500 and p['scores_denominator']==4)
    arrays=[]
    for c in CONDS:
        check(sorted(per[c])==ids and all(set(v)==set(range(4))for v in per[c].values()))
        q=[sum(per[c][i].values())for i in ids];check(q==p['correct_out_of_four'][c])
        arrays.append([Fraction(x,4)for x in q])
        d=r['diagnostics'][c]
        for k in ('answers','correct','stop','length','correct_stop','correct_length','tokens_total',
                  'no_extracted_answer','empty_gold_parse','empty_pred_parse'):
            check(counts[c][k]==d[k])
        check(d['accuracy_exact']==str(Fraction(counts[c]['correct'],2000)))
        check(d['mean_tokens_exact']==str(Fraction(counts[c]['tokens_total'],2000)))
    vectors={'primary':[e-b for e,b in zip(arrays[1],arrays[2])],
             'secondary':[e-b for e,b in zip(arrays[3],arrays[2])],
             'e1_exploratory_vs_base_thinking':[e-b for e,b in zip(arrays[4],arrays[0])]}
    for name,v in vectors.items():
        mean,var=stats(v);q=r['statistics'][name]
        check(q['n']==500 and q['df']==499)
        check(q['mean_exact']==mean and q['sample_variance_exact']==var)
    interaction=sum((b-a-d+c for a,b,c,d in zip(*arrays[:4])),Fraction())/500
    recovery=(sum(arrays[2])-sum(arrays[0]))/(sum(arrays[1])-sum(arrays[0]))
    check(str(interaction)==r['statistics']['interaction']['estimate_exact'])
    check(str(recovery)==r['statistics']['recovery']['share_exact'])
    ratio=Fraction(counts[CONDS[1]]['tokens_total'],counts[CONDS[2]]['tokens_total'])
    check(str(ratio)==r['statistics']['length_ratio_c2_over_c3_exact'])
    prior=[]
    with (ROOT/'analysis_v1/PER_ANSWER.jsonl').open()as stream:
        for line in stream:prior.append(json.loads(line))
    check(len(prior)==617)
    repeated=[]
    for old in prior:
        key=(old['condition'],old['id'],old['sample']);now=bykey[key]
        fields=set(old)-{'grading_seconds'}
        check(set(now)==set(old));check(all(old[k]==now[k]for k in fields))
        repeated.append(old['raw_line_sha256'])
    check(len(set(repeated))==617)
    oldsrc=(ROOT/'analysis_v1/reanalyze.py').read_text()
    newsrc=(ROOT/'analysis_v2/reanalyze.py').read_text()
    check(oldsrc.count('g.readline(2*1024**2+1)')==oldsrc.count('len(line)<=2*1024**2')==1)
    check(newsrc==oldsrc.replace('g.readline(2*1024**2+1)','g.readline(4*1024**2+1)').replace('len(line)<=2*1024**2','len(line)<=4*1024**2'))
    check(sum(z['parser_events']for z in counts.values())==r['parser_log_events']==0)
    check(sum(z['timeout_text_events']for z in counts.values())==r['timeout_text_events']==0)
    check(r['grade_exceptions']==[] and r['input_hashes_unchanged'])
    check(all(v['matches_tolerance_1e-10']for v in r['author_comparisons']))
    for f in plan['inputs']:
        check(sha(Path(f['path']))==f['sha256'])
    result={'schema':'hepta.qwen-config-compact-ledger-independent-audit.v1','status':'PASS',
      'checks':checks,'records':10000,'problem_clusters':500,'conditions':5,
      'repeated_v1_records':617,'repeated_identity_and_all_nontiming_fields_match':True,
      'v1_and_v2_research_grade_calls':10617,'new_grade_calls_in_this_audit':0,'new_model_calls':0,
      'author_scalar_comparisons':len(r['author_comparisons']),'author_scalar_mismatches':0,
      'exact_recovery':str(recovery),'exact_interaction':str(interaction),'exact_output_token_ratio':str(ratio),
      'counts':{c:dict(x)for c,x in counts.items()},
      'ci_distribution_functions_recomputed_here':False,
      'grading_function_reimplemented_here':False,
      'source_diff_exactly_two_record_cap_expressions':True,
      'plan_sha256':sha(HERE/'PLAN.json'),'source_sha256':sha(Path(__file__)),
      'inputs_unchanged':True,'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()-cpu}
    raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'RESULT.json').open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({'status':'PASS','checks':checks,'sha256':hashlib.sha256(raw).hexdigest(),'result':result}),flush=True)
if __name__=='__main__':main()
