"""Descriptive coding limits on the archived episodes. No fitting or selection."""
from collections import Counter,defaultdict
from counts import D,le,quantize,signals,load_panel,template,need
import csv
import json


def measure(items,code,bits):
    groups=defaultdict(Counter)
    for ep,step,x,rank,label in items:
        v=step if code=='step' else rank
        groups[ep,x,v%(1<<bits)][label]+=1
    duplicates=sum(sum(c.values())*(sum(c.values())-1)//2 for c in groups.values())
    correct=sum(max(c.values()) for c in groups.values())
    return dict(bits=bits,code=code,positions=len(items),repeated_position_pairs=duplicates,
                unavoidable_errors_if_episode_known=len(items)-correct)


def main():
    panel=load_panel()
    rows,_=le.records(['train','dev','test'])
    tags=json.loads((le.D/'manifest.json').read_bytes())['ids']
    fixed=json.loads((D/'GATED.json').read_bytes())['domains']
    data=defaultdict(list)
    for dm,splits in tags.items():
        d=le.Sets(dm,rows,splits['train'])
        for base,X in [('R',template(d,panel)),('Q',d.X)]:
            meta,log=signals(d,quantize(X))
            need(log['max_visits_one_episode']==fixed[dm][base]['budget']['max_visits'],'support')
            for (state,last,counts),r in zip(meta,d.rows):
                item=(r[2],r[3],state,counts['visits'],r[5])
                data['archive',base].append(item)
                if r[0]=='test':data['test',base].append(item)
    result=[]
    for (scope,base),items in data.items():
        count=Counter((ep,x) for ep,i,x,j,y in items)
        multiplicity=max(count.values())
        bits=(multiplicity-1).bit_length()
        size=max(i for _,i,_,_,_ in items)+1
        for code in ('step','rank'):
            for n in range(6):
                stats=measure(items,code,n)
                if code=='rank':
                    need((stats['repeated_position_pairs']==0)==(n>=bits),'optimal rank')
                if (1<<n)>=size:need(stats['repeated_position_pairs']==0,'step capacity')
                result.append(dict(scope=scope,base=base,max_trajectory_length=size,
                                   max_visits=multiplicity,min_bits_all_positions=bits,**stats))
    with (D/'POSITION.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=result[0],lineterminator='\n')
        w.writeheader()
        w.writerows(result)


if __name__=='__main__':main()
