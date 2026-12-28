"""Consistency of the observation, transition and joint law experiments."""
import math
import verify_extension as audit
from verify_extension import check,close,sha,read


def induction():
    src=read('action-read')
    k=read('action-features')
    check(src['selected']==k['events']==73 and src['clips']==16 and k['states']==292,'records')
    check(src['video_timestamps']==365 and src['audio_samples']==1168000
          and src['max_delay_s']<.125,'media timing')
    check(k['calls']==dict(audio=73,vision=146,language=292) and k['source_checked']
          and k['model']==read('encoder-results')['model_revision'],'features')
    f=read('action-fit')
    r=read('action-results')
    check(sha('action-fit.json')==r['frozen'] and f['batch_gap']<1e-5,'action record')
    check(len(f['fit'])==8 and len({t['initial_actor'] for t in f['fit'].values()})==1,'matched')
    for tag,t in f['fit'].items():
        update='_update-' in tag
        check(t['steps']==20 and (t['initial_suffix']!=t['suffix'])==update and
              all((z>0)==update for z in t['delta'].values()),'update')
        check(t['initial_suffix']==read('reload-results')['baseline'],'source suffix')
    for key,n in [('train',37),('evaluation',36)]:
        group=r[key]
        check(group['people']==8 and group['records']==n and len(group['results'])==13,'action cohort')
        check(group['keys']==[n-5,n,n,n] and group['exact_error']<1e-11 and
              group['masked_difference']==0,'shuffling')
        for arm in group['results'].values():
            m=arm['all']
            check(m['joint_records']==n and m['joint_people']==8,'population')
            for a,b in zip(m['random_top1'],group['keys'],strict=True):
                close(a,1/b,'chance accuracy')
            close(m['random_text_top5'],5/(n-5),'chance top five')
            check(m['top1'][0]<=m['text_top5']+1e-12,'cumulative')
            for q in arm.values():
                check(q['joint_records']<=n and q['joint_people']<=8,'coverage')
                for p,nll in zip(q['correct_prob'],q['nll'],strict=True):
                    check(nll>=-math.log(p)-1e-12,'log loss')


def metrics(m):
    check(all(0<=p<=1+1e-12 for p in m['heads']) and
           -1e-12<=m['joint']<=min(m['heads'])+1e-12,'marginals')
    close(m['gross'],sum(m['heads'])/8+m['joint']/2,'joint term')
    close(m['mean'],m['gross']-m['price']/256,'net')
    check(m['ce']<=m['mean']+1e-12 and 33-1e-11<=m['price']<=64+1e-11,'CE')


def decision(row):
    s=row['scores']
    for v in s.values():
        metrics(v)
    close(sum(row['first']),1,'root mass')
    close(s['policy']['price'],s['marginal']['price'],'schedule fee')
    close(s['policy']['price'],s['shadow']['price'],'shadow fee')
    for h,z in zip(s['policy']['heads'],s['shadow']['heads'],strict=True):
        close(h,z,'single-head matching')
    gap=math.exp(-s['policy']['ce'])-math.exp(-s['shadow']['ce'])
    close(gap,row['feedback_covariance'],'covariance')
    check(abs(gap)<=row['feedback_bound']+1e-12 and row['error']<1e-12,'bound')
    check(all(s[k]['ce']<=s['upper']['ce']+1e-12
          for k in ('policy','preset','immediate','greedy','marginal')),'oracle')
    check(row['numeric_error']<1e-11 and row['permutation_error']<1e-5,'independent evaluation')


def successor():
    f=read('successor-fit')
    e=read('successor-results')
    live=read('successor-live')
    check(sha('successor-fit.json')==e['frozen']==live['frozen'],'receipts')
    check(len(f['fit'])==8 and len(set(v['initial'] for v in f['fit'].values()))==1,'matched')
    for x,n in [(f,29),(e,28)]:
        check(x['n']==n and x['people']==7 and x['counts']==[n+3]+[n+7]*3,'transition cohort')
        check(x['controls']['scale']==f['controls']['scale'],'temperature')
        for s in x['controls']['scores'].values():
            metrics(s)
    for name,t in f['fit'].items():
        g=t['gradient']
        check(len(t['curve'])==t['steps']==12 and g['route']>0 and g['content']>0,'train')
        check(g['nested_error']<2e-5*g['full'] and g['split_error']<2e-5*g['full'],'gradient')
        check(t['encoder']==read('reload-results')['baseline'] and
              (t['suffix']!=t['encoder'])==('_update-' in name),'initial and final')
        decision(t['train'])
        d=e['results'][name]
        decision(d)
        check(t['train']['preset']==d['preset'],'no reselection')
        v=live['results'][name]
        check(sum(v['calls'])==8*e['n'] and v['replays']==e['n']*(25 if name=='phase_update-risk' else 8),
              'paths')
        check(v['mismatch']==0 and v['max_error']<1e-5,'single path')


def joint():
    fit=read('coupling-fit')
    result=read('coupling-results')
    check(result['frozen']==sha('coupling-fit.json'),'coupling fit')
    for r,n in [(fit,29),(result,28)]:
        check(r['n']==n and r['people']==7,'cohort')
        for k,row in r['results'].items():
            check(row['setting']==fit['results'][k]['setting'],'setting')
            s=row['scores']
            for a in s.values():
                metrics(a)
                close(a['price'],33,'immediate')
            for p,q in zip(s['common']['heads'],s['independent']['heads'],strict=True):
                close(p,q,'fixed law')
            p=s['common']['heads']
            g1,g4=-math.expm1(-1/8),-math.expm1(-1)
            lower=math.exp(33/256)*(1-g1*p[0]-(g4-g1)*sum(p[1:])/3)
            close(math.exp(-s['common']['ce'])-lower,row['upper_distance'],'affine bound')
            if k=='known':
                check(row['max_distance']<1e-11 and row['min_advantage']>=-1e-11,'optimal')
                check(min(row['alignment'])>1-1e-11,'alignment')


if __name__=='__main__':
    induction()
    successor()
    joint()
    print(audit.count,'transition checks passed')
