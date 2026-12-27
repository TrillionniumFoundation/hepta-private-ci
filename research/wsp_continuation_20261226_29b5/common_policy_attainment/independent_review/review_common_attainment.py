"""Saved arithmetic/identity audit only; no study imports, model, DP or optimizer."""
import argparse,gzip,hashlib,json,math,pathlib,struct,time,zipfile
from fractions import Fraction as F
EXPECTED={'PROTOCOL.public.json':'261fb6722ec0eb4523a22f0e4f43612b1565809c18ce9bf96f488112f7f3cbb2','readback.py':'5c53cfef836b9ec7eb3c2b83d7036751fe7125cd15097f4f0a8035d7da7146f2','common_policy.py':'8c6ee43e9fb00dce2fc9bc71f36795fcdc1a24d739c3d377f399c5607be728b4'}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def f(x):return F(x['exact']) if isinstance(x,dict) else F(x)
def pmf(x):
    p={F(k):f(v) for k,v in x.items()};need(sum(p.values())==1 and all(q>=0 for q in p.values()),'PMF');return p
def risk(p):
    left,total=F(1,20),F(0)
    for r,q in sorted(p.items()):
        take=min(left,q);total-=r*take;left-=take
        if not left:break
    need(left==0,'tail mass');return 20*total
def typed(x):
    if type(x) is float:
        need(math.isfinite(x),'finite primitive');return ['f64',struct.pack('>d',x).hex()]
    if type(x) in (str,int,bool) or x is None:return [type(x).__name__,x]
    if type(x) in (tuple,list):return ['list',[typed(v) for v in x]]
    need(type(x) is dict,'primitive type');return ['dict',[[k,typed(x[k])] for k in sorted(x)]]
def root_key(w):
    p={k:w['public'][k] for k in ('duration','drive','prior_distance','reliability','read_price','read_delay','latency_price','repair_price','failure_probability')};s0=w['states'][w['root']]
    need(w['root']==0 and s0['tick']==0 and s0['charges']==0 and s0['pending'] is None and s0['history']==[],'zero-fee root')
    s={k:s0[k] for k in ('tick','budget','elapsed','charges','broken','last_symbol','last_reliability')};s.update(pending_present=False,pending_due_tick=None,observations=[])
    return json.dumps(typed([p,s,w['masks'][0]]),separators=(',',':'),ensure_ascii=False).encode()
def run(study,archive,invdir):
    cpu,wall=time.process_time(),time.monotonic();freeze=json.loads((study/'FREEZE.public.json').read_bytes())
    for name,sha in EXPECTED.items():
        q=pin((study/name).read_bytes());need(q['sha256']==sha and q==freeze['files'][name],'source freeze')
    pr=json.loads((study/'PROTOCOL.public.json').read_bytes());actualraw=(study/'run_v1/RESULT.private.json').read_bytes();actual=json.loads(actualraw)
    need(actual['completed'] is True,'producer complete')
    for field,name in [('source','readback.py'),('policy_source','common_policy.py'),('protocol','PROTOCOL.public.json')]:need(actual[field]==freeze['files'][name],'executed source')
    iraw=(invdir/'RESULT.public.json').read_bytes();need(pin(iraw)['sha256']==pr['inventory_result_sha256'],'inventory');inv=json.loads(iraw);raw=(invdir/'INVENTORY.private.json').read_bytes();need(pin(raw)==inv['private_inventory'],'inventory payload');ip=json.loads(raw)
    araw=archive.read_bytes();need(pin(araw)['sha256']==pr['archive_sha256']=='04aae6836213f92114f61bf64477b7db0946f6ace892beabf4fe81ce02b5a18c','archive')
    need(pr['worlds']==['development_000','development_001'] and pr['world_weights']==['1/2','1/2'] and (F(pr['risk_tail']),F(pr['risk_price']),F(pr['inclusive_call_price']))==(F(1,20),F(1,4),F(1,100)),'objective domain')
    reports={};gains=[];relative_uppers=[];values=[];absolute_uppers=[]
    with zipfile.ZipFile(archive) as z:
        manifest=json.loads(z.read('MANIFEST.json'));need(len(manifest)==73 and set(z.namelist())==set(manifest)|{'MANIFEST.json'},'archive membership')
        for name,q in manifest.items():need(pin(z.read(name))==q,'archive member')
        def load(name):
            b=z.read(name);return json.loads(gzip.decompress(b) if name.endswith('.gz') else b)
        oldpr=load('PROTOCOL.json');need(oldpr['world_weights']==pr['world_weights'] and oldpr['tail']==pr['risk_tail'],'old mixture/tail')
        worlds=[load('inputs/'+n+'/world.json.gz') for n in pr['worlds']];policy=load('results/learned_k2_c1/RESULT.json')['result']['best_columns'][0]['policies'];actions=[p[0] for p in policy]
        need(actions==actual['root_actions']==[4,5] and hashlib.sha256(bytes(a for p in policy for a in p)).hexdigest()==actual['common_policy_existing_map_sha256'],'policy identity')
        braw=(study/'run_v1/ROOT_BINDINGS.private.json').read_bytes();need(pin(braw)==actual['root_bindings'],'root binding identity');bindings=json.loads(braw);keys=[root_key(w) for w in worlds]
        need(keys[0]!=keys[1] and bindings['entries']==[{'primitive_bytes_hex':k.hex(),'action':a} for k,a in zip(keys,actions)],'public root bindings')
        for law in ('learned','independent'):
            doc=load('results/'+law+'_k1_c1/RESULT.json');need(doc['completed'] is True and doc['job']=={'call_cost':'1/100','id':law+'_k1_c1','kappa':'1/4','law':law} and doc['job'] in oldpr['jobs'],'old coefficient case')
            need(doc['protocol_sha256']==manifest['PROTOCOL.json']['sha256'],'old protocol pin');good=F(0);support=set()
            for name,w,a in zip(pr['worlds'],worlds,actions):
                need(w['masks'][0][a],'root action legal');p=F(w['raw_laws'][law]['posterior'][0]);need(0<=p<=1,'root posterior');good+=(p if a==5 else 1-p)/2
                for i,fee in ip[name]['fee_nodes']:
                    fee=F(fee);p=F(w['raw_laws'][law]['posterior'][i])
                    for action in (0,4,5):
                        if not w['masks'][i][action]:continue
                        if action==0:support.add(fee);continue
                        right=p if action==5 else 1-p
                        if right:support.add(fee-1)
                        if 1-right:support.add(fee+1)
            terminal={F(-1):1-good,F(1):good};old=doc['result'];parent=pmf(old['parent']['pmf']);m=2*good-1;r=risk(terminal);m0=sum(x*p for x,p in parent.items());r0=risk(parent);n0=f(old['parent']['calls']);q0=f(old['parent']['completion'])
            need(m0==f(old['parent']['mean']) and r0==f(old['risk_cap']) and m>=m0 and r<=r0 and 1<=n0 and 1>=q0,'four constraints/parent')
            j=m-r/4-F(1,100);baseline=m0-r0/4-n0/100;gain=j-baseline;active=[];excluded=0;phase_rows=0
            rows=old['eta_bounds'];need(len(rows)==old['knots']==462 and {f(row['eta']) for row in rows}==support and len(support)==462,'complete unique loss knots')
            for row in rows:
                lam=list(map(f,row['objective_lam']));need(len(lam)==4 and all(x>=0 for x in lam),'objective multiplier domain')
                for phase in row['phase']:
                    if 'lam' in phase:
                        ls=list(map(f,phase['lam']));need(len(ls)==4 and all(x>=0 for x in ls) and sum(ls)<=1,'phase multiplier domain');phase_rows+=1
                if row['excluded']:need(any('upper' in p and f(p['upper'])<0 for p in row['phase']),'strict negative exclusion');excluded+=1
                else:active.append(f(row['upper']))
            upper=max(active);need(upper==f(old['upper']) and upper>=j and excluded==old['excluded_thresholds'] and old['open_phase_thresholds']==0,'upper aggregation')
            need(pmf(load('results/'+law+'_k2_c1/RESULT.json')['result']['best']['pmf'])==terminal,'old terminal PMF')
            groups={'parent':{'mean':m0,'CVaR95':r0,'calls':n0,'completion':q0,'J':baseline},'common_policy':{'mean':m,'CVaR95':r,'calls':F(1),'completion':F(1),'J':j},'improvements':{'mean':m-m0,'risk':r0-r,'calls':n0-1,'completion':1-q0,'J':gain}}
            for group,fields in groups.items():
                for field,value in fields.items():need(value==f(actual['laws'][law][group][field]),'exact reported metric')
            need(upper==f(actual['laws'][law]['inherited_absolute_J_upper']) and upper-baseline==f(actual['laws'][law]['inherited_relative_J_upper']),'upper role')
            reports[law]={'job':doc['job'],'absolute_J':str(j),'parent_J':str(baseline),'J_improvement':str(gain),'inherited_absolute_upper':str(upper),'inherited_relative_upper':str(upper-baseline),'all_four_constraints':True,'terminal_loss_knots_matched':len(support),'active_upper_records':len(active),'strict_negative_exclusions':excluded,'phase_multiplier_domains_checked':phase_rows,'upper_not_repriced':True};gains.append(gain);relative_uppers.append(upper-baseline);values.append(j);absolute_uppers.append(upper)
    low,up=min(gains),min(relative_uppers);need(low==up==F(729583139634020387,7205759403792793600),'relative maximin closure')
    need(low==f(actual['robust_minimum_own_parent_J_improvement']['lower'])==f(actual['robust_minimum_own_parent_J_improvement']['upper']),'reported closure')
    cost=json.loads((study/'process_v1/PROCESS_COST.public.json').read_bytes());need(cost['exit_code']==0 and cost['timed_out'] is False and cost['completed'] is True and 0<=cost['whole_child_CPU_seconds']<=15 and 0<=cost['wall_seconds']<=30,'whole process completion/budget')
    return {'schema':'hepta.common-relative-ndu-independent-review.v1','ok':True,'review_source':pin(pathlib.Path(__file__).read_bytes()),'producer_result':pin(actualraw),'original_archive':pin(araw),'original_payload_files_verified':73,'source_pins':freeze['files'],'observable_root_bindings_reconstructed':2,'laws':reports,'relative_maximin':{'lower':str(low),'upper':str(up),'gap':'0'},'absolute_maximin_interval_only':{'feasible_lower':str(min(values)),'inherited_upper':str(min(absolute_uppers)),'gap':str(min(absolute_uppers)-min(values)),'closed':False},'upper_scope':'Inherited original per-law finite-graph upper; exact aggregation, multiplier domains and terminal-support coverage rechecked, no DP repricing.','policy_scope':'One observable lookup on two already seen equal-weight contexts with parent fallback; no neural weight or population theorem.','cost_scope':'Inclusive task decisions, not all implementation compute.','old_eta1_scope':'Different one-world problem with own SUBMIT_0 baselines and fixed hinges.','producer_whole_child_CPU_seconds':cost['whole_child_CPU_seconds'],'producer_whole_child_wall_seconds':cost['wall_seconds'],'new_model_calls':0,'new_native_calls':0,'new_worlds':0,'new_graph_PMF_propagations':0,'new_LP_DP_optimizations':0,'new_random_draws':0,'quality_alpha':0,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for field in ('study','archive','inventory','output'):p.add_argument('--'+field,type=pathlib.Path,required=True)
    a=p.parse_args();r=run(a.study,a.archive,a.inventory)
    with a.output.open('x') as s:s.write(json.dumps(r,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'ok':r['ok'],'CPU_seconds':r['CPU_seconds'],'wall_seconds':r['wall_seconds']}))
