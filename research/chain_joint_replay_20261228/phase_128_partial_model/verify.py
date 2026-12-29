import runpy,json,itertools
from pathlib import Path
D=Path(__file__).resolve().parent
m=runpy.run_path(str(D/'model.py'))
need,sha,sources,recompute,matrix_parts=[m[k]for k in ['need','sha','sources','recompute','matrix_parts']]
def costs(depths,cuts,n):
    frames=total=0
    for start in range(0,len(depths),n):
        if len(cuts)==1:
            frames+=1;total+=1542+40
            continue
        total+=80+35*len(cuts)
        frames+=1;prior=0
        for k in cuts:
            total+=40+(771*(k-prior)+7)//8
            frames+=1
            if all(v<=k for v in depths[start:start+n]):break
            prior=k
    return total,frames
def check():
    a,xs,W=sources()
    need(a['labels']==a['training']==a['production']==False and a['historical'] is True,'qualification')
    need([sha(w) for w in W]==a['models'] and len(xs)==271,'identity')
    need([t['width']for t in a['windows']]==[1,2,4,8,16,32,64,128,271],'profiles')
    options=[bits+(16,) for j in range(4)for bits in itertools.combinations(range(1,16),j)]
    need(len(options)==a['candidates']==576,'schedule count')
    computed=[recompute(w,int(i>0),xs) for i,w in enumerate(W)]
    need([p[0] for p in computed]==a['depths'],'per-input decisions')
    table=[]
    for row in a['windows']:
        N=row['width'];cut=tuple(row['chosen'])
        results=[]
        for i,(d,_)in enumerate(computed):
            t=row['receipts'][i]
            opt=min((costs(d,b,N),b)for b in options)
            need(t['oracle']==[list(opt[0]),list(opt[1])],'all choices')
            if i==1:need(opt[1]==cut,'freeze on middle version')
            for key,b in [('direct',(16,)),('seven',(7,16)),('selected',cut)]:
                need(list(costs(d,b,N))==t[key],key)
            if len(cut)>1:
                head=matrix_parts(W[i],int(i>0),cut)[0]
                need(sha(head)==t['manifest'],'manifest')
            results.append(t['selected'])
        late=row['receipts'][2]
        table.append(dict(tasks=N,cuts=cut,direct=late['direct'],seven_same_format=late['seven'],actual_formula=results[2],previous=results[1],oldest=results[0],oracle=late['oracle']))
    return dict(profile=table,choice_sha256=[v[1]for v in computed],max_depth=[max(v[0])for v in computed],
            window_profiles=9,choices_per_profile=len(options),historical=True,admission=False)
if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True,indent=2))
