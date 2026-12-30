"""Pinned local machine-record audit, deterministic batches. No artifact execution.

A JSON result contains no artifact text and no path strings. Candidate IDs are
one-based integers in the pinned machine-record queue. Default is all 18137.
Use --limit 0 for the longest complete prefix, --available for a sparse snapshot,
or --snapshot old.json to replay just the same set after more files arrive.
"""
import argparse
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
import math
from pathlib import Path
import re

QUEUE='4d11e43d637eb9e0018cc79a9e463d1c29b98b46f53bfd7a02ecdf96e4052981'
INDEX='44a3ecfac653b3274fcc44116f5cdb81ae3567c289fe884399bec68d59479eed'
TEXT='cd3f9de0f5a0434fba879d1ba286149ff664b3422a309c8530e2539b25ee9d70'
N=18137
OID=re.compile('[0-9a-f]{40}')
DIGEST=re.compile('[0-9a-f]{64}')
PYTHON_SOLVER='08d6b555dd0722e0a5ea868df08024851ed4d9c1'
# Fixed locators for evidence from the already-reviewed historical documents.
TARGETS={617,619,620,623,624,986,1266,1267,1268,1269,1270,1271,1272,1273,1274,1275,1276,1277,
         1293,1297,1356,1357,1358,12981,12982,12983,14227,14230,14378,14379,14403,15015,15020}
EXTRA={12981,12982,12983,14227,14230,14375,14376,14377,14378,14379,14402,14403,15013,15014,15015,15020}
TARGETS|=EXTRA
POS={'passed','pass','ok','success','verified','complete','qualified'}
NEG={'failed','fail','error','rejected','blocked','incomplete','invalid'}
KEYS={'passed','all_passed','success','verified','ok','qualified','scientific_admission',
      'production_admission','accepted','executed','adopted','approved','all_pass'}
PROD={'production_admission','production_activation','production_authorized'}
LOSS={'loss','losses','sse','mse','nll','error_rate','accuracy','scores','metrics','evaluation',
      'test_loss','validation_loss','train_loss','correct','wins','regressions','ablation'}
BIND={'source_sha256','runner_sha256','qualifier_sha256','script_sha256','implementation_sha256',
      'qualifier_source_sha256','provider_source_sha256','field_source_sha256','qualified_source_sha256'}
NOUPDATE={'optimizer_steps','model_gradient_evaluations','backward_calls'}
SIGNAL=re.compile(r'(?:^|[_./-])(?:score[s]?|result[s]?|qualification|verified|summary|transfer|counter|judge|heldout|ablation|failure[s]?|comparisons?|negative|loss|benchmark|replay|receipt|admission|measurement[s]?|evaluation|audit)(?:$|[_./-])',re.I)


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return sha256(b).hexdigest()


def pack(x):
    return json.dumps(x,ensure_ascii=True,separators=(',',':'),sort_keys=True,allow_nan=False).encode()


def raw(cache,oid):
    need(OID.fullmatch(oid),'invalid Git ID')
    p=cache/oid
    need(p.is_file() and not p.is_symlink(),'missing or non-regular object')
    b=p.read_bytes()
    need(sha1(b'blob %d\0'%len(b)+b).hexdigest()==oid,'object identity mismatch')
    return b


def inputs(args):
    b=args.queue.read_bytes()
    need(digest(b)==QUEUE,'queue digest')
    q=json.loads(b)
    need(len(q)==N==len({r[1]for r in q}),'queue cardinality')
    md=args.text.read_bytes()
    need(digest(md)==TEXT,'document inventory identity')
    doc=json.loads(md)['checked_examples']
    by_id={oid:(j,p,t)for j,(p,oid,_,t)in enumerate(q,1)}
    h=sha256()
    groups={}
    source_ids=set()
    candidates=defaultdict(set)
    for line in args.index.open('rb'):
        h.update(line)
        oid,cat,origin,themes,refs=json.loads(line)
        if cat=='python':
            source_ids.add(oid)
            for p,heads in refs:
                if p.endswith('.py'):
                    candidates[oid].update(heads)
        if cat!='machine_records':
            continue
        j,p,t=by_id[oid]
        need(j not in groups and any(s==p and t in tips for s,tips in refs),'tip reference')
        suffixes={Path(s).suffix.lower() for s,tips in refs}
        ext=Path(p).suffix.lower()
        if ext not in ('.json','.jsonl'):
            need('.json' in suffixes,'alternate extension missing')
            ext='json_alias'
        tags=set(themes)
        tier=next((name for name,match in (
            ('01_reviewed_anchors',j in TARGETS),
            ('02_cell_device_edit',bool(tags&{'cell','device','edit'})),
            ('03_pft_theta_hia',bool(tags&{'pft','theta','hia'})),
            ('04_modality',bool(tags&{'modality'})),
            ('05_evaluation_hint',any(SIGNAL.search(s)for s,_ in refs)))if match),'06_remainder')
        groups[j]=(tier,ext)
    need(h.hexdigest()==INDEX and len(groups)==N and len(source_ids)==8702,'inventory coverage')
    scripts=defaultdict(set)
    for oid in sorted(source_ids):
        scripts[digest(raw(args.cache,oid))].update(candidates[oid])
    return q,doc,groups,scripts


def membership(args,q):
    if args.first_review:
        return sorted(set(range(1,3201))|EXTRA)
    if args.batch:
        a,b=args.batch
        need(1<=a<=b<=N,"bad interval")
        return list(range(a,b+1))
    if args.snapshot:
        old=json.loads(args.snapshot.read_bytes())
        need(old['queue_sha256']==QUEUE and old['record_count']==N,'wrong snapshot')
        bits=int(old['presence_hex_least_significant_rank_one'],16)
        need(bits.bit_length()<=N and bits.bit_count()==old['objects_checked'],'snapshot bitmap')
        return [i for i in range(1,N+1) if bits>>(i-1)&1]
    if args.available or args.limit==0:
        selected=[]
        for j,(_,oid,_,_)in enumerate(q,1):
            if (args.cache/oid).is_file():
                selected.append(j)
            elif not args.available:
                break
        return selected
    need(1<=args.limit<=N,'bad prefix')
    return list(range(1,args.limit+1))


def top_status(obj,flags,tip,scripts):
    if not isinstance(obj,dict):
        return
    good=bad=False
    for k in KEYS & obj.keys():
        if type(obj[k]) is bool:
            flags.add(k+('_true' if obj[k] else '_false'))
            if k in {'passed','all_passed','success','ok','all_pass'}:
                good|=obj[k]
                bad|=not obj[k]
    status=obj.get('status')
    if isinstance(status,str):
        low=status.lower().strip()
        good|=low in POS
        bad|=low in NEG
    if good:
        flags.add('positive_status')
    if bad:
        flags.add('negative_status')
    if good and bad:
        flags.add('mixed_status_same_mapping')
    if any(obj[k] is False for k in PROD & obj.keys()):
        flags.add('production_false')
        if good:
            flags.add('positive_status_and_production_false')
    if any(obj[k] is True for k in PROD & obj.keys()):
        flags.add('production_true')
    for k in ('exit_code','returncode'):
        if type(obj.get(k)) is int:
            flags.add('exit_zero' if obj[k]==0 else 'exit_nonzero')
            if obj[k]==0 and bad:
                flags.add('exit_zero_negative_status')
    if LOSS & obj.keys():
        flags.add('metric_key')
    for k in NOUPDATE & obj.keys():
        if type(obj[k]) is int and obj[k]>=0:
            flags.add('declared_'+('zero_' if obj[k]==0 else 'positive_')+k)
    for key in BIND & obj.keys():
        v=obj[key]
        candidates=v.values() if isinstance(v,dict) else [v]
        for val in candidates:
            if type(val) is str and DIGEST.fullmatch(val):
                flags.add('digest_field')
                if val in scripts:
                    flags.add('digest_matches_historical_python')
                    if tip in scripts[val]:
                        flags.add('digest_matches_same_tip_python')


def parse(blob,is_lines,tip,source):
    # Only top-level maps supply status cues. A malformed JSONL object contributes
    # no status tags, even when earlier lines were well-formed.
    flags=set()
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:
                flags.add('duplicate_key')
            d[k]=v
        return d
    def numeric(s):
        v=float(s)
        if not math.isfinite(v):
            flags.add('binary64_overflow')
        return v
    def nonfinite(_):
        flags.add('nonfinite_token')
        return None
    def integer(s):
        if len(s)>4096:
            flags.add('very_long_integer')
            return None
        return int(s)
    kind='jsonl' if is_lines else 'unknown'
    lines=blank=0
    try:
        data=blob.decode('utf-8-sig')
        if blob.startswith(b'\xef\xbb\xbf'):
            flags.add('utf8_bom')
        if not data.strip():
            return 'empty',set(),0,0,None
        chunks=data.split('\n') if is_lines else [data]
        for lineno,text in enumerate(chunks,1):
            if is_lines and not text.strip():
                if lineno!=len(chunks) or text!='':
                    blank+=1
                continue
            obj=json.loads(text,object_pairs_hook=pairs,parse_float=numeric,
                           parse_int=integer,parse_constant=nonfinite)
            lines+=1
            if not is_lines:
                kind='map' if isinstance(obj,dict) else 'array' if isinstance(obj,list) else 'scalar'
            top_status(obj,flags,tip,source)
        bad=flags&{'duplicate_key','nonfinite_token','binary64_overflow','very_long_integer'}
        if bad:
            return 'noncanonical_input',bad,lines,blank,None
        return kind,flags,lines,blank,None
    except UnicodeDecodeError:
        return 'utf8_failure',set(),0,0,None
    except json.JSONDecodeError as e:
        return 'malformed',set(),lines,blank,lineno if is_lines else e.lineno
    except (RecursionError,ValueError):
        return 'parser_limit',set(),lines,blank,None


def pft(m,cache,doc):
    s=m[617]
    solver=digest(raw(cache,PYTHON_SOLVER))
    need(solver==doc['pft']['solver_sha256']==s['qualified_source_sha256']['graph_edit_v2.py'],'PFT source')
    all_checks=[]
    for a,p,label in ((619,620,'local'),(623,624,'pocket4')):
        g,h=m[a],m[p]
        expected=s[label]
        need(solver==g['implementation_sha256']==h['field_source_sha256'],'solver identity')
        need(g['passed'] is True and h['passed'] is True and s['passed'] is True,'qualification status')
        need(len(g['cases'])==g['rational_kkt_cases']==expected['rational_kkt_cases']==27 and
             g['owner_order_cases']==expected['owner_permutations']==162,'case totals')
        peak=max(r['error']for r in g['cases'])
        need(peak==g['max_rational_oracle_error']==expected['maximum_kkt_error'],'peak error')
        need(h['generations']==expected['generations']==[1,2,3] and h['journal_audit']['committed_events']==
             expected['provider_journal_records']==6 and h['physical_events']==expected['provider_events']==2,
             'event consistency')
        need(h['exact_gated_weights_materialized'] and h['post_gate_coefficient_changes']==0 and
             not h['original_physical_event_reexecuted'],'gate and replay')
        cases=[]
        for row in g['v1_regressions']:
            data=row['input']
            x=data['shard']
            r=F(data['trust_radius'])
            def norm2(vals):
                diff=[F(v[0])-F(u[0])for v,u in zip(vals,x['prior'],strict=True)]
                return sum(a*F(x['metric'][i][j])*b for i,a in enumerate(diff) for j,b in enumerate(diff))
            before=row['v1_report']['accepted']
            after=row['v2_report']['accepted']
            if before:
                ratio=row['v1_exact_norm_squared']
                q1=norm2(row['v1_weights'])
                q2=norm2(row['v2_rejected_materialization'])
                need(not after and q1==F(int(ratio['numerator']),int(ratio['denominator'])) and
                     q1>r*r and q2>r*r,'before/after radius')
                cases.append(dict(old_pass=True,new_pass=False,both_over_radius=True,
                                  old_norm_sq_binary64_zero=float(q1)==0))
            else:
                w=row['v2_weights']
                need(after and norm2(w)<=r*r and F(w[0][0])*F(x['boundary'][0][0])==F(data['target'][0][0]),
                     'rank scaling')
                cases.append(dict(old_pass=False,new_pass=True,endpoint_exact=True))
        need(len(cases)==3 and h['actions']==['hold']*4,'control expectations')
        all_checks.append(dict(kkt_cases=27,peak_reported_error=peak,owner_orders=162,
            generations=3,committed_events=6,physical_events=2,hold_choices=4,regressions=cases))
    return dict(ranks=[617,619,620,623,624],text_ranks=[138,139],solver_sha256=solver,
                panels=all_checks)


def endpoint(m,doc):
    case=m[986]
    edit=case['linear_edit']
    t=doc['endpoint']
    rows=list(edit['logged_receipts'].values())
    need(len(rows)==3 and all(s['rank']==t['constraints_before']==13 and s['delta']==1/16 for s in rows),
         'role edit rank')
    need(F(edit['retained_old_squared_error'])==F(t['old_loss'])==F(1,256) and
         edit['projected_rank_after_old_endpoint']==t['rank_after_old_endpoint']==14 and
         F(edit['cumulative_unprotected_endpoint_shift_after_16_exact_increments'])==1,'endpoint counterexample')
    comparison=edit['protected_edit']['comparisons']['edit vs keep']
    need(comparison['root_gain_lower']*1024<=case['scale']<=comparison['root_gain_upper']*1024 and
         comparison['individual_regressions']==1 and comparison['largest_loss_increase']==1/256,'utility gain')
    return dict(rank=986,text_rank=211,recorded_max_phase_shift=max(v['observed_phase_change']for v in rows),
        counterexample_loss='1/256',illustrative_utility_gain='1/1024',old_anchors_rank=13,
        protected_endpoint_rank=14,prior_solver_failures=case['stationary']['historical_reference_failures'])


def nearest(n,d):
    a,b=divmod(n,d)
    return a+int(2*b>d or (2*b==d and a%2))


def exact_feature(rate,when):
    # Rational enclosure of round(2^61 exp(-rate*t)), given the stored binary64 rates.
    x=F(rate)*when
    need(x>=0,'nonnegative exponential')
    if x>=64:
        return 0
    y=x/128
    partial=term=F(1)
    for i in range(1,23):
        term*=-y/i
        partial+=term
    S=1<<104
    lo,hi=int((partial-term)*S),-((-partial*S)//1)
    for _ in range(7):
        lo,hi=lo*lo//S,-(-hi*hi//S)
    v=nearest(lo,1<<43)
    need(v==nearest(hi,1<<43),'exponential half-integer unresolved')
    return v


def theta(m,ids,doc):
    old,geo,native,obs,port,p,s=(m[j] for j in range(1266,1273))
    checklinks=[(1269,'geometry',1267),(1268,'prediction_sha256',1271),(1268,'observation_sha256',1269),
                (1271,'observation_sha256',1269),(1272,'hia_sha256',1268),(1272,'observations_sha256',1269),
                (1272,'predict_sha256',1271)]
    need(all(m[j][k]==ids[i] for j,k,i in checklinks) and s['seed_sha256']==obs['seed_sha256'],'theta links')
    Q,U=1<<48,1<<61
    rates=geo['rates']
    need(len(rates)==151 and len(geo['train_dates'])==40 and len(geo['retained_dates'])==2 and
         len(p['rows'])==len(s['rows'])==len(obs['responses'])==len(native['rows'])==24 and len(p['dates'])==192,
         'theta dimensions')
    def fe(t):
        return [round(U*math.exp(-v*t))for v in rates]
    def dot(w,x):
        return nearest(sum(a*b for a,b in zip(w,x,strict=True)),Q)
    train=list(map(fe,geo['train_dates']))
    anchors=list(map(fe,geo['retained_dates']))
    tests=list(map(fe,p['dates']))
    prior=p['prior']['weights']
    need(sum(prior)==Q and min(prior)>0,'prior')
    need([dot(prior,x)for x in tests]==p['prior']['predictions'],'baseline dot products')
    for i,row in enumerate(p['rows']):
        reported=s['rows'][i]
        need(reported['index']==i,'row order')
        for arm in ('positive','ridge','uniform'):
            w=row[arm]['weights']
            need(sum(w)==Q and [dot(w,x)for x in tests]==row[arm]['predictions'],'theta predictions')
            fit=sum((y-dot(w,x))**2 for y,x in zip(obs['responses'][i],train,strict=True))
            need(fit==reported['diagnostics'][arm]['train_sse_q122'],'training SSE')
            if arm=='positive':
                nr=native['rows'][i]
                shift=max(abs(dot(w,x)-dot(prior,x))for x in anchors)
                need(nr['rollback'] and nr['passed'] and min(w)==nr['min_q48']>0 and
                     fit==nr['train_sse_q122'] and nr['max_anchor_shift_q61']==shift,'theta positive receipt')
        loss=reported['sse_q122']
        for arm,total in loss['all'].items():
            need(total==sum(loss[part][arm]for part in ('early','inside','late')),'time partition')
    metric={}
    for k,rows in [('all',s['rows']),('smooth',s['rows'][:12]),('rough',s['rows'][12:])]:
        for part in ('all','early','inside','late'):
            losses=[r['sse_q122'][part]for r in rows]
            values=s['by_group'][k][part]
            for name,item in values.items():
                total=sum(r[name]for r in losses)/U**2
                wins=sum(r['positive']<r[name]for r in losses)
                ties=sum(r['positive']==r[name]for r in losses)
                need(math.isclose(total,item['sse'],rel_tol=1e-13,abs_tol=0) and
                     (not total or math.isclose(sum(r['positive']for r in losses)/U**2/total,item['positive_over_arm'],rel_tol=1e-13)) and
                     (wins,ties,len(rows)-wins-ties)==(item['wins'],item['ties'],item['losses']),'group SSE')
            if k=='all' or part=='all':
                metric[k+'_'+part]=dict(positive=values['positive']['sse'],ridge=values['ridge']['sse'],
                    positive_wins=values['ridge']['wins'],ratio=values['ridge']['positive_over_arm'])
    for grp,v in zip(('smooth','rough','all'),doc['theta']['theta_over_signed_ridge_sse_smooth_rough_all'],strict=True):
        need(math.isclose(metric[grp+'_all']['ratio'],float(v),rel_tol=2e-5),'printed SSE')
    need(s['finite_gate'] and not s['two_group_advantages']['ridge'],'theta group gate')
    pair=old['indistinguishable']
    i,j=pair['indices']
    mass=pair['move_q48']
    need([rates[i],rates[j]]==pair['rates'] and min(prior[i],prior[j])>mass>0 and
         all(x[i]==x[j]for x in train+anchors),'indistinguishable coordinates')
    def outputs(x):
        mid=sum(a*b for a,b in zip(prior,x,strict=True))
        diff=(x[i]-x[j])*mass
        return [nearest(mid+sign*diff,Q)for sign in (1,-1)]
    actual=outputs(fe(pair['probe_date']))
    need(actual==pair['output_q61'] and actual[0]-actual[1]==pair['gap_q61']==3597381494131,'probe gap')
    C=F(2*mass*(1<<20),Q)
    need(1<F(rates[j])/F(rates[i])<=F(31,6) and
         (C*F(25,31))**25*F(6,31)**6<(221-F(1,1<<40))**25,'all-time upper bound')
    samples={}
    for micro in (69,70,71,72,1000,2000):
        exact=outputs([exact_feature(r,F(micro,10**6)) for r in rates])
        q20=[nearest(v,1<<41)for v in exact]
        samples[str(micro)]=q20[0]-q20[1]
    need(max(samples.values())==samples['69']==221 and samples['1000']==1,'Q20 optimum')
    return dict(ranks=list(range(1266,1273)),text_rank=308,hash_links=len(checklinks),
        rechecked_predictions=24*3*192,baseline_predictions=192,training_sse_checks=72,
        score_origin='summed published per-row squared errors; held-out truth not reconstructed',
        metrics=metric,old_probe_gap_q61=pair['gap_q61'],visible_equal=42,
        exact_q20_gaps_time_in_millionths=samples,ideal_nearest_rounding_peak=221,
        native_receipt_reads=native['reads'],native_receipt_rollbacks=sum(z['rollback']for z in native['rows']),
        ordered_inputs=port['histories'],reported_port_changes=port['changed'])


def other_cases(m,doc):
    out={}
    if 1277 in m:
        g=m[1277]
        pairs=g['scores']
        ratios=[1-pairs['prefix'][k]/pairs['paired'][k]for k in ('peak_shift_from_selected','sse','max_abs')]
        need(g['n']==8192 and all(abs(x*100-float(y))<.001 for x,y in
             zip(ratios,doc['prefix']['percent_reduction_offset_sse_peak'],strict=True)),'prefix check')
        out['theta_prefix']=dict(rank=1277,text_rank=310,relative_decreases=ratios)
    if 1293 in m:
        g=m[1293]
        selected=[row['report'][a] for row in g['sizes'] for a in ('all','novel')]
        changed=[v['guard']['end']['flips']for v in selected]
        n=[v['guard']['end']['n']for v in selected]
        need(not g['passed'] and changed==doc['guard']['changed_per_scale_all_and_unseen'] and
             n==doc['guard']['sample_sizes'] and
             all(not v['pass'] and not v['criteria']['top_90'] and v['criteria']['half_gain'] and
                 v['guard']['end']['strong_flips']==0 and c>size//10 for c,size,v in zip(changed,n,selected)),
             'guard failures')
        out['guard']=dict(rank=1293,text_rank=3417,changed=changed,denominators=n,all_passed=False)
    if 1297 in m:
        g=m[1297]
        names=('HeptaBao','HeptaKernel')
        slots=[g['groups'][k]['primary_all']['256'] for k in names]
        gaps=[s['mix']['nats']-s['half']['nats']for s in slots]
        wins=[[s[n]['wins']for n in ('ppm_c','ppm_d')] for s in slots]
        need(not g['primary'] and wins==[[12,12],[17,19]] and
             all(abs(x-float(y))<2e-6 for x,y in zip(gaps,doc['byte_transfer']['candidate_minus_equal_mix_nats'])),
             'HIA byte result')
        out['byte_transfer']=dict(rank=1297,text_rank=320,primary=False,wins=wins,candidate_minus_half_nats=gaps)
    if {1356,1357,1358}<=m.keys():
        r=m[1358]
        for a in (1356,1357):
            scales=m[a]['scales']
            need(len(scales)==3 and all(2*sum(t['allowance'][k]for t in scales.values())==v
                 for k,v in r['confirmed'].items()),'budget rollup')
        actual=[r['confirmed']['dense_macs'],r['affine_calls'],r['hcsn_calls']]
        need(actual==doc['transaction_cost']['six_steps_mac_affine_hia'] and
             sum(actual[1:])==r['confirmed']['neural_calls'],'budget evidence')
        out['budget']=dict(ranks=[1356,1357,1358],text_rank=330,mac_affine_hia=actual,denials=r['denials'])
    return out


def field_facts(m,doc):
    c,j,l=(m[t] for t in (12981,12982,12983))
    need(c['feedback_seal']==j['round_seal']==l['seal'] and j['same_table_and_external'] and
        j['arms'][0]=='frozen' and j['arms'][4]=='g4' and j['seals'][0]['checkpoint']==l['start'],'fact linkage')
    inserts=[]
    prev=l['start']
    changes=0
    for i,(r,w,z)in enumerate(zip(l['rounds'],c['per_group'],j['seals'][1:],strict=True)):
        need(r['generation']==i+1 and prev==r['prior'] and r['proposed']==r['checkpoint']==z['checkpoint']
            and r['inverse_verified'] and r['gate']['passed'] and r['gate']['old_bytes_equal']
            and r['gate']['retained']==r['gate']['retention_count'],'lineage')
        need(r['inserted']==r['write']['assignments']==w['new_if_frozen']==z['inserted']
            and w['initial_count']==w['new_if_frozen']+w['repeated'] and not w['sequential_only_this_round'],
            'insertion history')
        inserts.append(r['inserted'])
        changes+=r['write']['changed']+r['write']['key_changes']
        prev=r['checkpoint']
    old=doc['fact_feedback']
    once=c['one_shot']
    need(prev==l['final'] and inserts==old['inserted'] and changes==old['f32_writes']
        and changes==once['writes']['changed']+once['writes']['key_changes'] and c['same_assignments']
        and c['pooled_used']==sum(inserts)==len(c['removals'])==once['writes']['assignments']
        and c['pooled_only']==c['sequential_only']==0 and c['sequential']==once['score']==c['pooled_unlimited'],
        'fact controls')
    new=[]
    gain=[]
    useful=[]
    for arm in ('structured','english'):
        bench=j['panels']['transfer'][arm]
        for t in bench:
            need(t['correct']-t['wrong']==t['net'] and t['correct']+t['wrong']+t['unanswered']==t['n']
                and t['net']-bench[0]['net']==t['net_delta'],'feedback score')
        x=bench[4]
        check=once['score'][arm]
        need(all(check[k]==x[k]for k in ('net','correct','wrong','n')),'feedback judges')
        new.append(x['net_delta'])
        gain.append(x['net']-check['net'])
        removals=[t['loss'][arm]['net']for t in c['removals']]
        u={i for i,v in enumerate(removals)if v>0}
        useful.append(u)
        g=c['concentration'][arm]
        remaining=g['remove_top3_jointly'][arm]['net_change']
        need(len(u)==g['useful'] and min(removals)>=0 and sum(removals)==new[-1]
            and remaining==new[-1]-sum(sorted(removals)[-3:]),'deletion effects')
    need(new==old['structured_and_english_net'] and gain==old['extra_gain_over_initial_union'],'fact text')
    return dict(ranks=[12981,12982,12983],text_rank=old['source_row'],inserted=inserts,changed=changes,
        net_vs_frozen=new,net_vs_union=gain,individual_useful=list(map(len,useful)),
        no_net_effect_either_when_deleted_alone=sum(inserts)-len(set.union(*useful)),
        gain_after_removing_largest_three=[c['concentration'][k]['remove_top3_jointly'][k]['net_change']
        for k in ('structured','english')])


def adaptive(m,doc):
    a,b=m[14227],m[14230]
    old=doc['adaptive_paths']
    rounds=a['rounds']
    writes=[v['edit']['cost']['assignments']for v in rounds[:-1]]
    need([r['weights']for r in rounds]==[r['weights']for r in a['transfer'][:5]]
         and [r['edit']['end']for r in rounds[:-1]]==[r['weights']for r in rounds[1:]]
         and all(u['keys']+k==v['keys']for u,v,k in zip(rounds,rounds[1:],writes))
         and rounds[-1]['keys']==a['transfer'][5]['keys'] and sum(v['misses']['uncached_calls']
         for v in rounds[:-1])==a['actual_distinct'],'path keys')
    ordered=[b['results'][g]for g in ('PQ-2H','PQ-3H','PQL-2H','PQL-3H')]
    need(b['arms']==['initial','first_or_frozen','second','third','fourth','same_write_count','all_single'],
        'path arm order')
    sizes=old['rows']
    for n,r in zip(sizes,ordered,strict=True):
        for s in r['transfer']:
            need(s['n']==n==s['correct']+s['wrong']+s['abstain'] and s['net']==s['correct'] and s['wrong']==0,
                 'path score')
    scores=[[s['net']for s in r['transfer']]for r in ordered]
    totals=list(map(sum,zip(*scores,strict=True)))
    need(totals==old['scores_by_stage'],'path totals')
    pairs={}
    for label,aindex in [('frozen',1),('same_writes',5)]:
        ds=[row[4]-row[aindex]for row in scores]
        rows=[r['relative_to_'+label]for r in ordered]
        won=[t['newly_right']for t in rows]
        lost=[t['previous_correct_lost']for t in rows]
        need(ds==old['fourth_minus_'+('frozen'if aindex==1 else'equal_writes')]
            and ds==[w-l for w,l in zip(won,lost)] and all(t['net']==r[4]for t,r in zip(rows,scores)),
            'paired transfer')
        pairs[label]=dict(net=sum(ds),gained=sum(won),lost=sum(lost),gained_by_graph=won,lost_by_graph=lost)
    need(sum(ds)-ds[1]==old['difference_without_pq3'],'single graph sensitivity')
    ratios=[F(x,n)for x,n in zip(ds,sizes)]
    return dict(ranks=[14227,14230],text_rank=old['source_row'],writes=writes,rows=sum(sizes),stage_totals=totals,
         comparisons=pairs,macro_change=float(sum(ratios)/4),
         macro_change_no_PQ3=float((sum(ratios)-ratios[1])/3),no_PQ3=sum(ds)-ds[1])


def six(m,doc):
    g=m[14378]
    loop=m[14379]
    old=doc['six_graphs']
    for r in g.values():
        need(len(r['by_graph'])==6 and all(v==sum(s[k] for s in r['by_graph'].values())
             for k,v in r['total'].items()) and all(s['n']==s['correct']+s['wrong']+s['missing']
             for s in r['by_graph'].values()),'six-graph totals')
    need(all(g[k]==g['1B']for k in ('loop','snap','all_facts_table','separate_0.5B','separate_1B')),
         'six-graph controls')
    summary=[]
    for rank,name in ((14375,'0.1B'),(14376,'0.5B'),(14377,'1B'),(14379,'loop')):
        e=m[rank]
        panel=e['panel']
        need(panel['input_sha256']==loop['panel']['input_sha256'] and panel['programs']==9313 and all(
            e['coverage'][k]['n']==s['n'] and e['coverage'][k]['completed']==s['correct']+s['wrong']
            for k,s in g[name]['by_graph'].items()),'six-graph rows')
        total=g[name]['total']
        summary.append(dict(slots=e['slots'],used=panel['keys'],correct=total['correct'],wrong=total['wrong'],
             missing=total['missing'],reported_changes=e['physical']['changed'],
             same_as_table=sum(s['equal_all_facts']for s in e['coverage'].values())))
    need(m[14377]['panel']['stored_sha256']==loop['panel']['stored_sha256'] and
        [[summary[i][k]for k in ('slots','used')]for i in (0,2,3)]==old['capacity_and_used_small_large_loop']
        and [g['1B']['total']['n']]+[s['correct']for s in summary[:3]]==old['raw_rows_and_correct_once']
        and loop['through']['attempts']==sum(t['attempts']for t in loop['through']['steps'])
        ==old['one_hop_passes'],'six-graph figures')
    return dict(ranks=list(range(14375,14380)),text_rank=old['source_row'],small_mid_large_loop=summary,
        loop_attempts=loop['through']['attempts'],programs=loop['panel']['programs'],
        additional_correct_separate_small=g['separate_0.1B']['total']['correct']-summary[0]['correct'],
        correct_lost_without_tags=summary[2]['correct']-g['tag_erasure']['total']['correct'],
        extra_wrong_without_tags=g['tag_erasure']['total']['wrong']-summary[2]['wrong'])


def spoken(m,ids,doc):
    a,b=m[14402],m[14403]
    t=doc['speech']
    need(a['seal']==b['seal'] and b['report']==ids[14402] and a['gate']==b['gate'] and not any(a['gate'].values())
         and b['decisions']==b['decision_vectors']*360,'speech audit')
    totals={}
    for k,row in a['speaker_totals'].items():
        totals[k]=sum(row['cross_once'])
        need(totals[k]==sum(f['accuracy'][k]['cross']for f in a['folds'])
             and sum(row['same_twice'])==sum(f['accuracy'][k]['same']for f in a['folds']),'speech folds')
    names=('dtw','smooth.joint','original.joint','0.1B.joint','0.5B.joint','1B.joint')
    scores=[totals[k]for k in names]
    need(scores==t['correct_cross_speaker_of_360_dtw_ema_raw_arms'],'speech text')
    for arm,comparisons in b['paired_cross'].items():
        for k,p in comparisons.items():
            need(p['wins']-p['losses']==sum(p['net_by_digit'])==totals[arm+'.joint']-totals[k]
                and p['wins']+p['losses']<=p['different'],'speech paired')
    ref=b['paired_cross']['0.1B']['dtw']
    return dict(ranks=[14402,14403],text_rank=t['source_row'],cross_scores=scores,dtw_paired_wins=ref['wins'],
        dtw_paired_losses=ref['losses'],arms_checked=len(totals),different_from_smooth=[
        b['paired_cross'][arm]['smooth.joint']['different']for arm in ('0.1B','0.5B','1B')])


def gates(m,doc):
    lower,held,support=(m[j]for j in (15013,15014,15015))
    b=m[1293]
    stats=held['stats']
    need(stats['returned']==stats['unencoded']+stats['kept'] and len(held['rows'])==stats['kept']
         and [stats['kept'],stats['novel']]*3==doc['guard']['sample_sizes'],'B subset')
    p=support['sizes'][0]['old_loss']
    bound=F(int(lower['bound_numerator']),int(lower['bound_denominator']))
    midpoint=(F(p['bounded'])+F(p['parent']))/2
    need(float(bound)==lower['bound_decimal'] and float(midpoint)==lower['threshold_midpoint'] and
         bound>midpoint and lower['nonzero_guard_rows']==14,'conditional lower bound')
    rows=[]
    for x,y in zip(support['sizes'],b['sizes'],strict=True):
        need(x['fields']==y['fields'] and x['size']==y['size'],'A/B field identity')
        for name in ('all','novel'):
            pair=[]
            for r in (x['report'][name],y['report'][name]):
                p,q,z=(r[k]['loss']for k in ('parent','bounded','guard'))
                gain=(p-z)/(p-q)
                e=r['guard']['end']
                need(p>q and math.isclose(gain,r['retained_gain']) and r['criteria']['half_gain']==(gain>=.5)
                    and r['criteria']['top_90']==(e['flips']*10<=e['n']) and r['pass']==all(r['criteria'].values()),
                    'guard recomputation')
                pair.append(dict(rows=e['n'],flips=e['flips'],retention=gain,passes=r['pass']))
            rows.append(pair)
    return dict(ranks=[1293,15013,15014,15015],text_rank=3417,
        reported_conditional_lower=float(bound),midpoint=float(midpoint),conditional_minimum_gap=float(bound-midpoint),
        excluded=stats['unencoded'],pairs_A_B=rows)


def source_prefix(m,ids,scripts):
    s,p,l,d,e=(m[j]for j in range(1273,1278))
    hashes=[row['sha256'] for row in s['paths']]
    w=p['weights']
    need(all(v['lock']==ids[1274]for v in (l,d,e)) and all(d[k]==e[k]for k in ('pin','seed','n'))
         and sum(w)==1<<24 and min(w)>=0 and len(w)==151
         and digest(b''.join(i.to_bytes(8,'little')for i in w))==p['q24_u64_le'],'Q24 links')
    return dict(ranks=list(range(1273,1278)),source_entries=len(hashes),
        sources_in_python=sum(h in scripts for h in hashes),weights_checked=len(w),linked_lock_digests=3)


VALID={'map','array','scalar','jsonl'}


def controls():
    checks=[
        (b'\xef\xbb\xbf{}',False,'map',{'utf8_bom'}),
        (b'{"passed":true,"production_admission":false}',False,'map',
            {'positive_status','production_false','positive_status_and_production_false'}),
        (b'{"ok":false,"returncode":0}',False,'map',{'negative_status','exit_zero_negative_status'}),
        (b'[{"passed":true}]',False,'array',set()),
        (b'false',False,'scalar',set()),
        (b'{"x":{"a":3,"a":4}}',False,'noncanonical_input',{'duplicate_key'}),
        (b'{"a":NaN}',False,'noncanonical_input',{'nonfinite_token'}),
        (b'1e999',False,'noncanonical_input',{'binary64_overflow'}),
        (b'1'*4097,False,'noncanonical_input',{'very_long_integer'}),
        (b'\xff',True,'utf8_failure',set()),
        (b'  ',False,'empty',set()),
        (b'{"passed":true}\n\n{"passed":false}\n',True,'jsonl',{'positive_status','negative_status'}),
        (b'{"passed":true}\n{',True,'malformed',set()),
    ]
    for sample,lines,expected,required in checks:
        k,f,n,blank,line=parse(sample,lines,'',{})
        need(k==expected and ((required and required<=f)or(required==f)),'format controls')
        if k=='jsonl':
            need(n==2 and blank==1 and 'mixed_status_same_mapping' not in f,'line semantics')
        if k=='malformed':
            need(line==2,'error locator')
    return len(checks)


def run(args):
    q,doc,groups,scripts=inputs(args)
    selected=membership(args,q)
    bits=sum(1<<(i-1) for i in selected)
    prefix=(bits^(bits+1)).bit_length()-1
    counter=Counter()
    flags=Counter()
    ext_stats=defaultdict(Counter)
    seen_tiers=Counter()
    seen_status=Counter()
    queue=defaultdict(list)
    for i,(tier,_)in sorted(groups.items()):
        queue[tier].append(i)
    bindings=sha256()
    targets={}
    ids={}
    anomalies=[]
    total_bytes=units=blank=0
    for i in selected:
        path,oid,_,tip=q[i-1]
        b=raw(args.cache,oid)
        bindings.update(bytes.fromhex(oid)+sha256(b).digest())
        total_bytes+=len(b)
        tier,ext=groups[i]
        kind,tags,n,skip,line=parse(b,ext=='.jsonl',tip,scripts)
        seen_tiers[tier]+=1
        flags.update(tags)
        counter[kind]+=1
        ext_stats[ext][kind]+=1
        if kind not in VALID:
            anomalies.append((i,kind,line))
        else:
            if kind=='jsonl':
                units+=n
                blank+=skip
            for cat,condition in [
                ('negative_or_nonzero',tags&{'negative_status','exit_nonzero'}),
                ('digest_matches_and_metric',{'digest_matches_same_tip_python','metric_key'}<=tags),
                ('positive_and_negative_blob',{'positive_status','negative_status'}<=tags),
                ('metric_and_no_known_digest','metric_key' in tags and 'digest_field' not in tags),
            ]:
                if condition:
                    seen_status[cat]+=1
        if i in TARGETS and kind=='map':
            targets[i]=json.loads(b)
            ids[i]=digest(b)
    need(sum(counter.values())==len(selected)==sum(seen_tiers.values()),'partition')
    need(sorted(i for ids_in_tier in queue.values()for i in ids_in_tier)==list(range(1,N+1)),'queue order')
    anchors=other_cases(targets,doc)
    if 15020 in targets:
        r=targets[15020]
        need(r['adopted_models']==0 and len(r['records'])==2,'handoff receipt')
        anchors['handoff']=dict(rank=15020,arms=len(r['records']),reported_adopted_models=r['adopted_models'])
    for subset,name,check in [
        (set(range(1273,1278)),'prefix_identity',lambda:source_prefix(targets,ids,scripts)),
        ({12981,12982,12983},'facts',lambda:field_facts(targets,doc)),
        ({14227,14230},'adaptive',lambda:adaptive(targets,doc)),
        (set(range(14375,14380)),'six_graphs',lambda:six(targets,doc)),
        ({14402,14403},'speech',lambda:spoken(targets,ids,doc)),
        ({1293,15013,15014,15015},'guard_bound',lambda:gates(targets,doc)),
        ({617,619,620,623,624},'pft',lambda:pft(targets,args.cache,doc)),
        ({986},'endpoint',lambda:endpoint(targets,doc)),
        (set(range(1266,1273)),'theta',lambda:theta(targets,ids,doc)),
    ]:
        if subset<=targets.keys():
            anchors[name]=check()
    result=dict(schema=1,queue_sha256=QUEUE,inventory_sha256=INDEX,text_sha256=TEXT,record_count=N,
                scanner_sha256=digest(Path(__file__).read_bytes()),format_controls=controls(),
                python_source_blobs=8702,python_unique_sha256=len(scripts),
                objects_checked=len(selected),complete_prefix=prefix,pending=N-len(selected),
                presence_hex_least_significant_rank_one=format(bits,'x'),bytes=total_bytes,
                ordered_git_id_sha256_pairs_digest=bindings.hexdigest(),
                formats=counter,by_suffix=ext_stats,valid_jsonl_units=units,valid_jsonl_blank_lines=blank,
                invalid_or_noncanonical=len(anomalies),anomaly_first100=anomalies[:100],
                object_flags=flags,object_intersections=seen_status,
                priority_rank_groups=queue,checked_by_priority=seen_tiers,checked_examples=anchors)
    output=pack(result)+b'\n'
    need(len(output)<220000,'output size')
    args.output.write_bytes(output)
    print(json.dumps(dict(records=len(selected),invalid_or_noncanonical=len(anomalies),
                          size=len(output),reviewed=sorted(anchors),sha256=digest(output))))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('queue','cache','index','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--text',type=Path,default=Path(__file__).with_name('history_text.json'))
    options=parser.add_mutually_exclusive_group()
    options.add_argument('--first-review',action='store_true')
    options.add_argument('--limit',type=int,default=N)
    options.add_argument('--snapshot',type=Path)
    options.add_argument('--available',action='store_true')
    options.add_argument('--batch',nargs=2,type=int)
    run(parser.parse_args())


if __name__=='__main__':
    main()
