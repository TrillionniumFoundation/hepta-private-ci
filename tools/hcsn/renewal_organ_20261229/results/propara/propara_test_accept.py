"""Check the signed-off comparison logic using the two frozen revisions.
Read-only inputs are the corresponding renewal_organ_20261229 directories.
This file does not import the prediction code or need the corpus or row data.
"""
import argparse,json,hashlib,os
from pathlib import Path
def insist(ok):
    if not ok:raise ValueError("identity or result disagreement")
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\x00"+b).hexdigest()
def verify(spec,pre,post,results):
    release=json.loads(spec.read_bytes())
    insist(sha(spec.read_bytes())=='698f449302994322abf50781b5ce879fe3a1cb59fb235b7622465115cc07c963')
    ids={}
    for k,p in [('plan','results/process_test_plan.json'),('program','process_test.py'),
                ('prediction','results/process_test_prediction.json'),('seal','results/process_test_seal.json')]:
        raw=(pre if k in ('plan','program')else post)[p]
        insist(release['github'][k]==dict(blob=blob(raw),sha256=sha(raw)))
        if k!='program':ids[k]=json.loads(raw)
    d=ids['prediction'];plan=ids['plan'];seal=ids['seal']
    insist(d['capture']==seal and d['seal']==release['seal'])
    insist(plan['models']==release['arms']==sorted(seal['outputs']))
    insist(plan['comparisons']==d['comparisons']==release['comparisons'])
    insist(plan['triads']==d['triads']==release['triples'])
    insist(all(plan[k]==d[k]for k in ('search','proposal','guard','banks','counts','vote')))
    deps=plan['deps']
    insist(len(deps)==32 and len(d['files'])==29)
    insist(all(deps[k]['sha256']==v for k,v in d['files'].items()))
    unlogged=sorted(set(deps)-set(d['files']))
    insist(unlogged==['eventfield.hepta','eventfield_build.py','process_test.py'])
    for k in unlogged:insist(sha(pre[deps[k]['file']])==deps[k]['sha256'])
    def get(name):return json.loads((results/('propara_test_'+name+'.json')).read_bytes())
    p=get('primary');q=get('second');z=get('attribution');u=get('cross');t=get('partition')
    insist(p['outputs']==seal['outputs'] and p['seal']==release['seal']==u['seal']==z['seal'])
    insist(q['verified']and q['paired_numerators']and q['tag_and_event_tables'])
    insist(d['checked']==d['post']==1483 and q['arms']==42 and q['measures']==17 and q['contrasts']==66)
    insist(list(p['comparisons'])==release['comparisons'] and list(t['triples'])==release['triples'])
    insist(z['main_totals_checked'] and u['reconciled']and t['verified'])
    checks={}
    def cmp(k,a,b,measures,mode):
        qout={}
        for stem in b.split():
            name=a+'/'+stem
            for metric in measures.split():
                item=p['comparisons'][name][metric]
                a1=p['arms'][a]['scores'][metric];b1=p['arms'][stem]['scores'][metric]
                insist(a1['n']==b1['n']==item['n'])
                insist(item['gain']-item['loss']==a1['correct']-b1['correct']==item['delta'])
                val=item['loss'] if mode=='zero_loss' else item['delta']
                passed=(val==0 if mode=='zero_loss'else val>=0 if mode=='nonnegative' else val>0)
                qout[name+'/'+metric]=dict(pass_=passed,source=val)
        checks[k]=dict(pass_=all(x['pass_'] for x in qout.values()),mode=mode,counts=qout)
    def gain(k,a,b):cmp(k,a,b,'post','positive')
    def aux(k,a,b):cmp(k,a,b,'named_location changed_event','positive')
    def loss(k,a,b):cmp(k,a,b,'post','zero_loss')
    gain('legacy_policy','policy','seed short selfedit retrieval blend')
    aux('legacy_policy_aux','policy','seed');loss('legacy_policy_keep','policy','seed')
    gain('legacy_self','selfedit','seed greedy');aux('legacy_self_aux','selfedit','seed')
    loss('legacy_self_keep','selfedit','seed');gain('legacy_online','online','short causal')
    gain('proposal','guarded','online bare causal');aux('proposal_aux','guarded','online')
    loss('proposal_keep','guarded','online')
    gain('context_diagnostic','context','policy selfedit')
    gain('live','live','initial policy short selfedit retrieval blend')
    aux('live_aux','live','policy');loss('live_keep','live','policy seed')
    gain('causal','causal_live','guarded short causal');loss('causal_keep','causal_live','short')
    gain('window','window','owner shuffle delayed local')
    cmp('window_location','window','owner','named_location','positive')
    cmp('window_nonloss','window','owner','terminal trajectory','nonnegative')
    gain('live_external','live','isolated alternate relayed')
    cmp('live_nonloss','live','isolated','terminal trajectory','nonnegative')
    eq={}
    for key in 'host/policy muted/short online/short directguard/guarded directlive/live'.split():
        a,b=key.split('/')
        eq[key]=p['outputs'][a]==p['outputs'][b]
    def allpass(keys):return all(checks[k]['pass_'] for k in keys.split())
    gates={'2':allpass('proposal proposal_aux proposal_keep'),
           '3':allpass('live live_aux live_keep causal causal_keep'),
           '4':allpass('window window_location window_nonloss live_external live_nonloss'),
           '5':all(eq.values())}
    return dict(plan_revision=release['precommit'],forecast_revision=release['prediction_commit'],
      checks=checks,required_equivalences=eq,sections=gates,joint=all(gates.values()),
      rechecked=dict(records=d['checked'],source='receipt for prefix checks, not rerun',
        source_files_attested=29,additional_files=unlogged,
        scores=q['arms']*q['measures'],paired_scores=q['contrasts']*q['measures'],
        triples=len(t['triples']),groups=len(z['groups']),prior_cross=t['prior_cross']))
if __name__=='__main__':
    os.umask(0o077)
    a=argparse.ArgumentParser()
    for k in ('spec','pre','post','results'):a.add_argument(k,type=Path)
    args=a.parse_args()
    pre={k:(args.pre/k).read_bytes()for k in ['results/process_test_plan.json','process_test.py','eventfield.hepta','eventfield_build.py']}
    post={k:(args.post/k).read_bytes()for k in ['results/process_test_prediction.json','results/process_test_seal.json']}
    print(json.dumps(verify(args.spec,pre,post,args.results),indent=1,sort_keys=True))
