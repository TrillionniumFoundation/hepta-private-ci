"""Aggregate published results without recording state-level paths."""
from foundation import *


def get(name):return json.loads((HERE/(name+'.json')).read_bytes())


def inspect():
    o={}
    n=get('native')
    base=1.e6
    for k,g in get('path').items():
        groups=g['all']['by_group']
        o['path_'+k]=dict(cases=g['cases'],first=g['first']['n'],second=g['second']['n'],
                   CtoB=g['continuation_to_commit'],BtoC=g['commit_to_continuation'],
                   total=g['all']['signed'],gross=g['all']['gross'],
                   top=sorted(groups.items(),key=lambda t:-t[1][1])[:5])
    for k in ('Q46','B17','sum'):
        rows=get('lesion_'+k)
        for mode in ('revert','keep'):
            vals=np.array([[r[mode][z]for z in ('J','mean','worse','misses','targets')]for r in rows])
            best=np.argmax(vals[:,0])
            safe=(vals[:,2]==0)
            o[k+'_'+mode]=dict(n=len(rows),positive=int(sum(vals[:,0]>0)),
                     no_worse=int(sum(safe)),no_worse_positive=int(sum(safe&(vals[:,0]>0))),
                     keep_targets=int(sum(vals[:,4]==n[k]['targets'])),minimum=vals.min(0).tolist(),
                     highest=rows[best][mode],slot=rows[best]['slot'])
    r=get('ranked')
    for mode in ('keep','revert'):
        for method in ('signed','magnitude','shuffle','reverse'):
            data=[r[mode+'_'+method+str(k)]for k in (1,2,4,8,16)]
            o[mode+method]=[[a['first'],a['second'],a['actual']['misses'],a['actual']['worse'],
                             round(base*a['actual']['J'],1),round(base*a['transfer']['J'],1)]for a in data]
    for k,row in get('front').items():
        a,b=row['results']['base'],row['results']['sum']
        o['front_'+k]=[round(base*x,1)for x in [a['J'],b['J'],row['joint_effect'],
              row['interaction']]]+[a['worse'],b['worse'],a['changes'],b['changes']]
    for k,v in get('witness')['effect'].items():
        item=v['candidate']
        o['witness_'+k]=[v['first_exact'],v['first_peak'],v['Jdifference'],
                     item['changes'],item['worse'],item['novel'],item['mean'],item['risk'],item['calls_saved']]
    q=get('catalog')
    o['panel']=q['panels']
    o['bits']={k:[v['input'],v['unit'],v['release'],v['identified_input'],
                  v['identified_hidden'],v['closed'],v['unknown_rejected']] for k,v in q['results'].items()}
    for k,row in o.items():print(k,row)
    return o


if __name__=='__main__':inspect()
