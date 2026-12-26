"""Cross-check posted evidence without weights, media, accounts or accelerator access."""
import hashlib
import json
import math
from pathlib import Path
import statistics

ROOT=Path(__file__).resolve().parent
count=0


def read(name):
    def reject(s):
        raise ValueError(s)
    return json.loads((ROOT/(name+'.json')).read_bytes(),parse_constant=reject)


def sha(name):
    return hashlib.sha256((ROOT/name).read_bytes()).hexdigest()


def check(condition,label):
    global count
    if not condition:
        raise ValueError(label)
    count+=1


def close(a,b,label,tol=1e-11):
    check(abs(a-b)<=tol,label)


def earlier():
    g=read('switch-compute')
    check(g['source_sha256']==sha('switch.py') and g['state']=='COLLECTED' and
          g['release']=='released' and g['compute_succeeded'] and g['provider']=='colab','gpu')
    for k in ['switch-results','interrupt-results']:
        r=read(k)
        check((r['n'],r['m'])==(2048,8192) and len(r['runs'])==9,'cohort')
        check(len({(v['seed'],v['arm']) for v in r['runs']})==9,'fit pairs')
        for row in r['runs']:
            check(row['steps']==160 and row['changed']>0,'fit')
        if k.startswith('switch'):
            check(r['device']=='Tesla T4' and all(m['device']=='cuda:0' for m in r['runs']),'device')
        else:
            check(r['max_check_error']<1e-12 and r['backend']=='cpu','interruption')
    p=read('phase-results')
    check(p['trials']==12 and p['gradients']==948 and
          max(p[x] for x in ('forward','gradient','input'))<1e-13,'carry')
    r=read('raw-results')
    check(len(r['fits'])==9 and r['steps']==40 and r['simplex_gap']<1e-9,'raw')
    for seed in r['seeds']:
        k='phase_'+str(seed)
        item=r['fits'][k]
        check(item['active']==55392 and item['after']!=item['before'],'weights')
        check(all(item['changes'][m]>0 for m in ['text','image','audio','video','b0','b1','u1']),'towers')
        check(r['evaluation'][k]['delta_vs_static']<0,'retain strong control')
    check(read('dominance-results')['policies']==101,'dominance')
    a=read('advance-results')
    b=read('advance-build')
    check(a['shared']==b['shared'] and sha('advance.hia')==b['source'],'HIA')
    check(a['requests']==16384 and a['boundary']==108000 and a['random']==32768
          and a['mismatches']==0 and sum(a['rejections'].values())==19456,'HIA interventions')
    m=read('window-batch')
    check(m['contexts']==1024 and m['rows']==73761 and m['all_policies_match'] and
          m['elf']==read('window-hia')['elf']==read('decision-build')['shared'],'choices')
    e=read('encoder-results')
    t=read('retrieval-results')
    u=read('reload-results')
    check(e['model_revision']==u['revision'] and not e['targets_read'] and
          e['counts']==u['counts']==dict(language=64,vision=32,audio=16),'model calls')
    check(e['matched']==e['inputs']==e['suffix_exact']==u['equal_suffix']==64 and
          e['original_max_error']==u['vjp_max_error']==0,'exact')
    check(u['trainable']==sum(t['model_dims'].values())==sum(e['trainable_encoder_blocks'].values())
          ==918528 and u['vjp_components']==4*u['trainable'],'internal gradient')
    check(u['restored_in_memory'] and not u['parameters_written_to_model_folder'],'source')
    rec=t['fit']['phase_update']
    check(rec['encoder_initial']==u['baseline'] and rec['encoder_updated']==u['loaded']
          and sum(rec['suffix_delta'].values())==918521,'reload')
    check(t['evaluation']['phase_update']==u['evaluation'] and t['query_mask_max']==0
          and u['evaluation']['top1']==[0,8,0,8],'retrieval')
    for k,v in t['fit'].items():
        check(v['steps']==20 and v['gradient_parity']<1e-12,'gradient')
        check((v['encoder_initial']!=v['encoder_updated'])==k.endswith('_update'),'eligibility')


def calibration():
    r=read('soft-checks')
    check(r['events']==4096 and r['charged_paths']==16*17 and r['answers']==16*17*16,'paths')
    check(max(v for k,v in r.items() if k.endswith('_error'))<1e-9,'backprop')
    w=read('windows-results')['groups']
    f=read('forecast-results')
    for k,n in [('train',125),('eval',93)]:
        check(w[k]['complete']==n==f[k+'_n'] and w[k]['people']==8,'windows')
    s=read('semantic-results')
    check(s['policy_sha256']==sha('semantic-freeze.json'),'policy digest')
    groups=read('semantic-inputs')['groups']
    check(groups['eval']['samples']==s['n']==18420 and groups['eval']['people']==s['participants']
          ==17 and groups['train']['samples']==29846,'actions')
    for k,v in s['results'].items():
        if k.endswith('utility'):
            close(v['feedback']['ce'],s['constants']['all_change']['ce'],'constant')
        for mode in ('feedback','immediate','neutral','preset','separate'):
            a=v[mode]
            close(sum(a['accuracy'])/8+a['all_four']/2,a['gross'],'quality')
            close(sum(a['purchase_count']),1,'mass')
            check(a['ce']<=a['gross']-a['fee']+1e-10,'Jensen')
    p=read('proper-checks')
    check(p['laws']==32 and p['singular']==16 and p['minimum_regret']>=0 and
          p['identity']<1e-12 and p['gradient_at_truth']['11']<1e-15,'proper')
    p=read('proper-results')
    check(p['frozen_sha']==sha('proper-freeze.json'),'freeze')
    for group,n in [('additional',3180),('original',3525)]:
        data=read('proper-inputs')['groups'][group]
        record=p[group]
        check(data['people']==record['people']==16 and data['samples']==n,'holdout')
        for k,m in record['means'].items():
            for tag,measures in m.items():
                for metric,v in measures.items():
                    close(v,statistics.mean(record['records'][f'{k}_{j}_{tag}'][metric]
                          for j in (7001,7002,7003)),'average')
        pair=record['means']['phase']
        check((pair['both']['hard']>pair['likelihood']['hard'])==(group=='additional'),'sign')
    for group,records in read('value-results')['results'].items():
        for k,r in records.items():
            for a in [r['model'],r['actual']]:
                close(a['total'],a['feedback']-a['constant'],'CE')
                close(a['total'],a['answer']+a['preset']+a['contingent'],'decomposition')
                close(a['preset'],a['observation_preset']+a['cost_preset'],'fixed')
                close(a['feedback']-a['immediate'],a['cost']+a['observation'],'fee')
            if group in p and k in p[group]['records']:
                close(r['actual']['feedback'],p[group]['records'][k]['hard'],'replay')
            if group=='separate_people' and k in s['results']:
                close(r['actual']['feedback'],s['results'][k]['feedback']['ce'],'transfer')
    c=read('confidence-results')
    check(c['max_error']<1e-12 and c['symmetric']==512 and c['max_symmetric_gap']==0,'confidence')


if __name__=='__main__':
    earlier()
    calibration()
    print(count,'consistency checks passed')
