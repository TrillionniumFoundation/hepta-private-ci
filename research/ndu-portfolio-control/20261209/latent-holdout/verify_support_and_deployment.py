"""Verify disjoint latent support and simultaneous paired deployment bounds using only Python."""
from fractions import Fraction as Q
import hashlib,json,math,sys
from pathlib import Path
def read(p):return json.loads(p.read_bytes())
def scale(row):return Q(*map(int,row['prior']))
def check(b,message):
    if not b:raise ValueError(message)
def domain(a):
    d,c=[(0,65),(3,140),(3,155)][a//3];b=d/16;q=(190-c)/760
    low,high=1/(2+q),1/(1+q);g=lambda x:x/(1+b*x)
    if b==0:return low,high,0.
    x=(math.sqrt((1+b*low)*(1+b*high))-1)/b
    return g(low),g(high),max(0.,g(x)-g(low)-(x-low)*(g(high)-g(low))/(high-low))+1e-12
def main(study,rows_path,support_path,out):
    rows=read(rows_path);pairs=read(support_path)['groups'];folds=read(study/'fitted/PARAMETERS.json')['folds'];pred=read(study/'fitted/FROZEN.json')
    check(len(pairs)==len(rows)==560 and all(r['public_sha256']==s for r,(s,g) in zip(rows,pairs)),'source population')
    edges={i:[] for i in range(64)}
    for i,(_,v) in enumerate(pairs):
        for q in v[1:]:edges[v[0]].append((q,i));edges[q].append((v[0],i))
    seen={0};queue=[0];tree=[]
    for i in queue:
        for j,k in edges[i]:
            if j not in seen:
                seen.add(j);queue.append(j);tree.append([i,j,k])
    check(seen==set(range(64)) and len(tree)==63,'connectivity')
    order=sorted(seen,key=lambda i:hashlib.sha256(('hepta-hidden-config-456586-v1|'+str(i)).encode()).digest())
    configs=[set(order[k::4]) for k in range(4)];covered=set();pop=[]
    for k,f in enumerate(folds):
        test=configs[k];dev=configs[(k+1)%4];train=seen-test-dev
        for key,targets in [('fit',train),('dev',dev),('test',test)]:
            check(set(f[key+'_config'])==targets and set(f[key])=={i for i,(_,v) in enumerate(pairs) if set(v)<=targets},'fold contamination')
        check(covered.isdisjoint(f['test']),'double count');covered.update(f['test']);pop.append([len(f[s]) for s in ['fit','dev','test']])
    check(covered=={p['index'] for p in pred} and len(covered)==len(pred),'coverage')
    retained=sum(scale(rows[i]) for i in covered)
    check(sum(scale(r) for r in rows)==1,'input prior')
    fresh=study/'fresh';full=read(fresh/'RESULT.json')['all']
    arms=['original','linear','gaussian'];results={};records=[]
    for f in pred:
        i=f['index'];r=read(fresh/f'group-{i:03d}.json')
        check(r['choices']==f['choices'] and r['group']==f['group'] and scale(r)==scale(rows[i]),'frozen routing')
        records.append((float(scale(rows[i])/retained),r))
    for arm in arms:
        post={k:sum(w*r['scores'][arm][k] for w,r in records) for k in ('R_U','R_RB','text_NLL','credits')}
        for k,h in [('U','U_plugin'),('U_RB','U_RB_plugin')]:
            post[k]=1/sum(w/r['scores'][arm][h] for w,r in records)
        check(max(abs(v-full['arms'][arm][k]) for k,v in post.items())<2e-11,'overall')
        results[arm]=post
    conf={}
    for a in arms[1:]:
        sr=sw=jl=jr=changed=0.
        for w,r in records:
            v0=r['choices']['original'];v1=r['choices'][a]
            if v0==v1:
                check(r['scores']['original']==r['scores'][a],'same seed/choice');continue
            changed+=w;l0,h0,j0=domain(v0);l1,h1,j1=domain(v1)
            sr+=(6*w)**2;sw+=(w*(h0-l0+h1-l1))**2;jl+=w*j0;jr+=w*j1
        # Four two-sided comparisons have aggregate error at most .05.
        rw=math.sqrt(.5*sw*math.log(160));rr=math.sqrt(.5*sr*math.log(160))
        dr=results[a]['R_RB']-results['original']['R_RB']
        dw=1/results[a]['U_RB']-1/results['original']['U_RB']
        conf[a]={'changed_prior_conditional':changed,'joint95_R_difference':[dr-rr-1e-12,dr+rr+1e-12],
            'joint95_W_difference':[dw-rw-jl-1e-12,dw+rw+jr+1e-12]}
    val={'configuration_spanning_tree_edges_config_config_public_group':tree,'configuration_count':64,'components':1,
        'retained':len(covered),'retained_prior':str(retained),'excluded_prior':str(1-retained),'fold_fit_dev_test':pop,
        'absent_masks':sorted(set(range(1,16))-{rows[i]['mask'] for i in covered}),
        'fresh':results,'paired_distribution_free':conf,'fresh_source_sha256':hashlib.sha256((fresh/'RESULT.json').read_bytes()).hexdigest()}
    with out.open('x') as f:json.dump(val,f,indent=2);f.write('\n')
    print(len(covered),retained,results,conf,flush=True)
if __name__=='__main__':main(*(Path(x) for x in sys.argv[1:]))
