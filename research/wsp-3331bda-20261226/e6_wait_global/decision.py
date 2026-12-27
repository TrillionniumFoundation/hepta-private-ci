"""Run the exact decision and protection comparison on each preregistered arm."""
from robust import *


def compact(k,res):
    best=res['best']
    print('result',k,{z:None if not best[z]else [
       best[z]['index'],round(1.e6*best[z]['J'],4),best[z]['flags']['J_worse']]
       for z in ('free','per_J','components','old_support','target_8','anchored_components','first','local')},
       'pareto',len(res['pareto']),flush=True)


def evaluate():
    f,w=open_train()
    for k,m in models(f).items():
        data,meta=all_parts(f,w,m,k)
        save_local('count_'+k+'.json',meta)
        b=bitkey(head(m)[0,48])
        items,info,U=schedule(f,data,b)
        save_local('mix_'+k+'.json',info)
        output=plan(items,data,w,U,b,info['anchors'])
        output.update(baseline=float(locate(items,b).val.J/U))
        compact(k,output)
        save_local('choices_'+k+'.json',output)
        del items,data


if __name__=='__main__':evaluate()
