"""Audit four saved files, not model inference. Standard library only.
Pass the probability_revision directory from the pinned GitHub commit and
a fresh output path. No corpus, archive, optimizer, network or GPU access.
"""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha1,sha256
from math import exp,log,fsum
from pathlib import Path
import argparse
import json

REPO='TrillionniumFoundation/hepta-private-ci'
COMMIT='f93ae73a44f3865c4c55be3d21e2a1bcb64802d5'
FOLDER='tools/hcsn/integrated_operator_20261229_r2/probability_revision'
BLOBS={
    'REPORT_ZH.md':'498ba43c3ed94f73175f4c4c76a8eab4d64de9ec',
    'RESULTS.colab.json':'55c4d63d5f3d2261646d0a6c5023e4e9fb71021e',
    'PROTOCOL.json':'4afca7e2ea2b2a9d32b32ad8fe9febeb99714334',
    'SAVED_RESULT_REVIEW.json':'7d80cd2b43a1d95b2d47471994d37c26436fdb54',
}
NLL='nll_nats_per_byte'
BR='multiclass_brier'
ECE='confidence_ece_15_bins'
KEYS=(NLL,BR,ECE,'accuracy','bits_per_byte')
TESTS={'test':23638,'external':217466}
DIRECT='direct_nll_selected'
BSELECT='direct_brier_selected'
BIGRAM='same_pool_bigram'

def require(ok,key):
    if not ok:
        raise ValueError(key)

def read(root):
    raw={k:(root/k).read_bytes() for k in BLOBS}
    for k,v in raw.items():
        blob=sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest()
        require(blob==BLOBS[k],k+' blob')
    digests={k:sha256(v).hexdigest() for k,v in raw.items()}
    cloud=json.loads(raw['RESULTS.colab.json'])
    report=raw['REPORT_ZH.md'].decode()
    spec=json.loads(raw['PROTOCOL.json'])
    review=json.loads(raw['SAVED_RESULT_REVIEW.json'])
    r=cloud['results']
    require(digests['RESULTS.colab.json']==review['result_sha256'] and
            review['result_sha256'] in report,'review and report link')
    require(r['protocol']==spec and digests['PROTOCOL.json']==r['own_source_sha256']['PROTOCOL.json'],
            'protocol link')
    require(r['completed'] and cloud['completed'] and cloud['source_unchanged_after'],'completion')
    require(review['passed'] and review['check_count']==len(review['checks']) and
            all(a['rejected'] for a in review['negative_controls']),'upstream review metadata')
    require(r['train_pool']['target_slots']==16384==r[BIGRAM]['target_slots'],'shared sample slots')
    require([s['seed'] for s in r['seeds']]==[30301,30302],'seeds')
    return r,report,dict(repo=REPO,commit=COMMIT,folder=FOLDER,git_blobs=BLOBS,
        sha256=digests,upstream_source_commit=cloud['source_commit'],
        upstream_saved_review_count=review['check_count'],
        upstream_negative_controls=len(review['negative_controls']))

def inspect_results(r):
    hist=Counter()
    longest=[]
    metrics=0
    def visit(node,path):
        nonlocal metrics
        if isinstance(node,list):
            hist[len(node)]+=1
            if len(node)>=32:
                longest.append(path)
            for i,child in enumerate(node):
                visit(child,path+'.'+str(i))
        elif isinstance(node,dict):
            if 'confidence_bins' in node:
                metrics+=1
                n=node['target_bytes']
                bins=node['confidence_bins']
                require(len(bins)==15 and sum(a['count'] for a in bins)==n,'bins '+path)
                ece=fsum(a['count']*abs(a['accuracy']-a['mean_confidence']) for a in bins)/n
                acc=fsum(a['count']*a['accuracy'] for a in bins)/n
                require(abs(ece-node[ECE])<1e-12 and abs(acc-node['accuracy'])<1e-12 and
                        abs(node['bits_per_byte']-node[NLL]/log(2))<1e-12,'metric links '+path)
            for k,v in node.items():
                visit(v,path+'.'+k)
    visit(r,'results')
    require(max(hist)==32 and all(p.endswith('.singular_values') for p in longest),'array maxima')
    return dict(max_array=max(hist),arrays_by_length=dict(hist),longest_paths=longest,
                metric_records_checked=metrics,train_pool_keys=sorted(r['train_pool']),
                feature_record_keys=sorted(r['seeds'][0]['shared']['features']['train']),
                prediction_summary_keys=sorted(r['seeds'][0]['runs'][0]['test']),
                same_pool_bigram_keys=sorted(r[BIGRAM]))

def selected(s,spec):
    runs={a['arm']:a for a in s['runs']}
    grid=s['direct_grid']['candidates']
    require([(a['ridge'],a['alpha']) for a in grid]==
            [(v,u) for v in spec['ridge_grid'] for u in spec['smoothing_grid']],'ordered grid')
    ret={}
    for prefix,metric in [('nll',NLL),('brier',BR)]:
        direct=runs['direct_'+prefix+'_selected']
        match=runs['bp_'+prefix+'_selected']
        idx=min(range(len(grid)),key=lambda i:grid[i]['validation'][metric])
        require(direct['selection']['candidate_index']==idx and
                match['selection']['matched_direct_candidate_index']==idx and
                all(direct[k]==match[k]==grid[idx][k] for k in ['ridge','alpha']),'endpoint')
        vh=match['selection']['validation_history']
        best=min(vh,key=lambda v:v['validation'][metric])
        require([v['step'] for v in vh]==spec['validation_steps'] and
                best['step']==match['selection']['selected_step'],'matched step')
        ret[prefix]=dict(index=idx,ridge=direct['ridge'],alpha=direct['alpha'],
                         matched_bp_step=best['step'])
    for label in spec['analytic_edit_arms']:
        a=runs[label]
        opts=a['selection']['candidates']
        ix=min(range(len(opts)),key=lambda i:opts[i]['validation'][NLL])
        require(a['selection']['selected_index']==ix and opts[ix]['alpha']==a['alpha'],'amplitude')
    return ret

def report_rows(report,split):
    section=report.split('## 2. ' if split=='test' else '## 3. ')[1].split('\n## ')[0]
    rows={}
    for line in section.splitlines():
        if not line.startswith(('|3030','|共享基线')):
            continue
        fields=line.strip('|').split('|')
        seed='all' if fields[0]=='共享基线' else fields[0]
        arm=BIGRAM if seed=='all' else fields[1]
        j=4 if len(fields)==8 else 2
        require((seed,arm) not in rows,'unique report row')
        rows[seed,arm]=tuple(float(x) for x in fields[j:j+3])
    require(len(rows)==21,'report row count')
    return rows

def avg(rows):
    return {k:fsum(x[k] for x in rows)/len(rows) for k in KEYS}

def gaps(arms):
    table={}
    for arm in [DIRECT,BSELECT,'legacy_direct_amplitude_edit']:
        row=arms[arm]
        cols={}
        for comparator in (BIGRAM,'bp_ce_head','bp_ce_all','bp_nll_selected',
                           'bp_brier_selected','direct_projected'):
            d={k:row[k]-arms[comparator][k] for k in KEYS}
            d.update(perplexity_ratio=exp(d[NLL]),accuracy_gap_points=100*d['accuracy'])
            cols[comparator]=d
        table[arm]=cols
    return table

def split_report(r,report,split):
    saved=report_rows(report,split)
    seeds={}
    def half_bounds(arms):
        # Loss of the hypothetical 1:1 probability mixture. Negative
        # logsumexp is concave in per-example losses. No paired logits needed
        # for an upper bound, but actual mixture loss is not identified.
        a,b=arms[DIRECT],arms[BIGRAM]
        naive=(a[NLL]+b[NLL])/2
        sharp=-log((exp(-a[NLL])+exp(-b[NLL]))/2)
        ce=arms['bp_ce_all'][NLL]
        require(b[NLL]<sharp<=naive<ce,'conditional mixture upper vs CE')
        return dict(nll_jensen_upper=naive,nll_negative_logsumexp_upper=sharp,
                    gap_below_ce_all_at_least=ce-sharp,
                    brier_upper=((a[BR]**0.5+b[BR]**0.5)/2)**2)
    def grab(seed,arm,row):
        require(row['target_bytes']==TESTS[split],'aligned target counts')
        printed=saved.pop((seed,arm))
        require(all(abs(v-row[k])<=.50001e-6 for k,v in zip((NLL,BR,ECE),printed)),
                'printed row '+split+seed+arm)
        return {k:row[k] for k in KEYS}
    shared=grab('all',BIGRAM,r[BIGRAM][split])
    for s in r['seeds']:
        seed=str(s['seed'])
        arms={a['arm']:grab(seed,a['arm'],a[split]) for a in s['runs']+s['legacy_comparators']}
        arms[BIGRAM]=shared
        seeds[seed]=dict(metrics=arms,direct_minus=gaps(arms),half_mixture_upper_only=half_bounds(arms))
    require(not saved,'all report rows verified')
    means={arm:avg([v['metrics'][arm] for v in seeds.values()]) for arm in arms}
    deltas=gaps(means)
    # Jensen bound on shifting from the weaker direct output to the bigram.
    # No predictions or mixtures are reconstructed from the summary.
    bound=half_bounds(means)
    return dict(target_bytes=TESTS[split],seeds=seeds,mean_across_two_seeds=means,
                mean_direct_minus=deltas,half_mixture_upper_only=bound)

def counterexample():
    # Synthetic binary conditional model, independent of all source text.
    y=(1,1,1,0,1,0,0,0)
    q=(F(31,42),)*4+(F(11,42),)*4    # Laplace-style +0.1 smoothing
    a=(1,1,-1,1,-1,1,-1,-1)
    b=(1,-1,-1,-1,1,1,1,-1)
    def mean(items):
        return sum(items,F(0))/8
    def loss(pred):
        return dict(brier=str(2*mean((v-t)**2 for v,t in zip(pred,y))),
                    nll=-fsum(log(v if t else 1-v) for v,t in zip(pred,y))/8)
    def state(x):
        require(sum(x)==0 and sum(z*z for z in x)==8 and
                sum(z*t for z,t in zip(x,y))==0,'same direct fit')
        cross=mean(z*(t-v) for z,t,v in zip(x,y,q))
        w=cross/2    # lambda=1, centered x has unit mean square
        def shift(sign):
            pred=[v+sign*w*z for v,z in zip(q,x)]
            require(min(pred)>0 and max(pred)<1,'interior')
            return loss(pred)
        good,bad,old=shift(1),shift(-1),loss(q)
        require(F(good['brier'])<F(old['brier'])<F(bad['brier']) and
                good['nll']<old['nll']<bad['nll'],'opposite signed update')
        return dict(x=x,xtx=8,xty=0,mean_x_residual=str(cross),w=str(w),
                    signed=good,reversed=bad)
    A,B=state(a),state(b)
    require(F(A['w'])==-F(B['w'])==F(-5,84),'sign nonidentifiability')
    # Even a scalar probability mixture needs cross-model pairing.
    def mix(p):
        g=(F(1,5),F(4,5))
        nll=1-sum(v/h for v,h in zip(p,g))/2
        brier=2*sum((h-1)*(v-h) for v,h in zip(p,g))
        return dict(p=[str(v) for v in p],nll_derivative=str(nll),brier_derivative=str(brier))
    aligned=mix((F(1,10),F(7,10)))
    reversed_=mix((F(7,10),F(1,10)))
    for k in ('nll_derivative','brier_derivative'):
        require(F(aligned[k])>0>F(reversed_[k]),'paired derivative sign')
    return dict(scope='Authored arithmetic examples, no empirical HX fitting',
        binary_residual=dict(y=y,g=[str(v) for v in q],bigram=loss(q),
                             direct=loss([F(1,2)]*8),lambda_ridge=1,A=A,B=B),
        scalar_mixture=dict(y=[1,1],g=['1/5','4/5'],aligned=aligned,permuted=reversed_))

def main(root,out):
    r,report,provenance=read(root)
    result=dict(scope='Saved aggregates only. No corpus or model loaded. No upstream run repeated.',
                source=provenance,script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                inventory=inspect_results(r),report_rows_verified=42,
                selections={s['seed']:selected(s,r['protocol']['method']) for s in r['seeds']},
                comparisons={split:split_report(r,report,split) for split in TESTS},
                examples=counterexample())
    with out.open('x') as handle:
        json.dump(result,handle,indent=1,sort_keys=True,allow_nan=False)
        handle.write('\n')
    print('metric records checked',result['inventory']['metric_records_checked'])
    for split,c in result['comparisons'].items():
        print(split)
        for name,metrics in c['mean_across_two_seeds'].items():
            print(name,' '.join(f'{metrics[k]:.6f}' for k in KEYS))
        for baseline,d in c['mean_direct_minus'][DIRECT].items():
            print('gap',baseline,' '.join(f'{d[k]:.6f}' for k in (*KEYS,'perplexity_ratio')))
    print(result['examples'])

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('directory',type=Path)
    ap.add_argument('out',type=Path)
    args=ap.parse_args()
    main(args.directory,args.out)
