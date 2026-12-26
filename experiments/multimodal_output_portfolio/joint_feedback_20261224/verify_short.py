"""Independent recomputation of the reported duration, balance and contrast identities."""
import hashlib
import json
from debit import workload
import verify_extension as ev
from verify_extension import sha,read,check,close
from verify_resource import money,difference


def duration():
    media=read('short-read')
    enc=read('short-encode')
    scores=read('short-retrieval')
    data=read('short-results')
    check(media['selection']==scores['selection']==data['selection']==
          '4bf6e97be62a3725b70dec727bbfad5b7702a91921a2449d3c9221507dd632c2','selection')
    n=media['selected']
    check(n==enc['events']==18 and enc['states']==4*n and media['audio_samples']==8000*n
       and media['video_timestamps']==5*n and media['max_delay_s']<.0625,'duration')
    check(enc['calls']==dict(vision=2*n,audio=n,language=4*n) and enc['source_checked']
        and enc['model']==read('action-features')['model'],'encoder')
    check(scores['original']==sha('action-fit.json'),'transfer')
    evalset=scores['evaluation']
    check((evalset['records'],evalset['people'],evalset['keys'])==(12,6,[11,12,12,12])
        and evalset['exact_error']<1e-12 and evalset['masked_difference']==0,'gallery')
    check(set(evalset['results'])==set(read('action-results')['evaluation']['results']),'arms')
    for result in evalset['results'].values():
        for kind,summary in result.items():
            check(summary['joint_records']==(12 if kind=='all' else 9),'eligibility')
            check(0<=summary['ce']<=1 and 0<=summary['hard_ce']<=1,'utility')
            check(summary['all_four']<=min(summary['top1'])+1e-12,'intersection')
            if kind=='all':
                for p,k in zip(summary['random_top1'],evalset['keys'],strict=True):
                    close(p,1/k,'uniform')
    check(data['base']==sha('resource-freeze.json'),'baseline')
    for side,n,people in [('evaluation',12,6),('auxiliary',6,2)]:
        info=data[side]
        check((info['n'],info['people'])==(n,people),'duration sets')
        for label in ('lock','downside'):
            check(data[label]==sha(label+'-freeze.json'),'source')
            old=read(label+'-results')['models']
            results=info[label]['models']
            check(set(old)==set(results),'transfer tables')
            for key,t in results.items():
                cap,k=([16,int(key.split('_')[0])] if label=='downside' else
                       map(int,key.split('_')[:2]))
                money(t,cap,k/16)
                close(t['ce'],t['risk'],'common score')
            for key,group in info[label]['contrasts'].items():
                for name,pair in group.items():
                    check(pair['win']+pair['loss']<=people,'paired subjects')
                    if label=='lock':
                        a,b=key+'_'+name,key+'_base'
                    elif name=='preference':
                        a,b=key+'_forward_locked',key+'_constant_locked'
                    else:
                        a,b=key+'_'+name+'_locked',key+'_'+name+'_single'
                    difference(pair,results[a]['ce'],results[b]['ce'])


def grid():
    g=read('grid-results')
    check(g['base']==sha('resource-freeze.json') and g['lock']==sha('lock-freeze.json')
        and g['downside']==sha('downside-freeze.json'),'fixed coefficients')
    for name,case in [('original',read('lock-results')['comparisons']),
                      ('short',read('short-results')['evaluation']['lock']['contrasts'])]:
        close(g[name]['contrast'],case['16_16_phase']['late']['delta'],'transfer')
        for bits in (4,8,12,16,24):
            t=g['statistics'][str(bits)]
            check(t['models']==198 and t['branches']==666 and 0<t['nearest_over']<666,'inventory')
            bound=mean=100.
            for m in ('floor','late','joint'):
                r=g[name]['grid'][str(bits)][m]
                st=t['methods'][m]
                check(st['bound']<=bound and st['mean_bound']<=mean,'nested')
                bound,mean=st['bound'],st['mean_bound']
                check(0<=r['mean_abs']<=r['max_abs']<=r['max_path']+1e-14<=bound+2e-14,'limits')
                check(abs(r['contrast']-g[name]['contrast'])<=2*r['max_abs']+1e-13,'contrast')
    b=read('debit-build')
    t=read('debit-results')
    payload=(json.dumps(workload(),separators=(',',':'))+'\n').encode()
    check(b['source']==sha('debit.hia') and b['workload']==hashlib.sha256(payload).hexdigest()
        and b['shared']==t['shared'] and b['core_admitted'] and not b['adopted'],'HIA')
    check([i['claim'] for i in b['checks'] if i['status']=='proved']==
            ['core_admission','encoding_check','lowering_refinement'],'validation')
    check(t['cases']==len(workload()['cases']) and t['accepted']+t['edge_rejected']==t['edge'],'edges')
    f=t['frozen']
    check(g['packet_rows']==f['tables']==3*666 and f['fixture']==g['fixture']
          and f['calls']==8*f['tables'] and f['invalid_steps']>=4*f['tables']
          and f['mismatch']==0,'native accounting')


if __name__=='__main__':
    duration()
    grid()
    print(ev.count,'duration and grid checks passed')
