"""Joint grading of optional 64-sample branches against all known synthetic stress cases."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_release import a,c,lift,event,edge,original,source,next_table,need,sha,RATE,ALL,passes,linear
from r10_load import receipt
from r10_general import SHIFT
RANK=(222979,222851,221571,212483,216323,207363,228099,213891)
def fields():
    v9=source()['picks']
    v10=next_table(v9,receipt()['changed'])
    return v9,v10
def grade(choices,extra=True):
    v9,v10=fields()
    tables=[v9,v10]+[next_table(v10,[sorted(ids),[],[]]) for ids in choices]
    _,o,n=c.p.cases()[0]
    blocks=a.parts(o,n,16)
    result=[{}for _ in choices]
    for k,law in enumerate(ALL+(SHIFT if extra else ())):
        if law[1]!=64:continue
        name=law[0]
        D,A,B,(X,Y,*children)=lift(law,blocks,tables)
        calc=lambda z:event(z,law,RATE)
        old=calc(edge(D,X,Y))
        if k<32:need(old==receipt()['results'][name]['predecessor'],'same R10')
        for dst,C in zip(result,children,strict=True):
            current=calc(edge(D,Y,C))
            total=calc(edge(D,X,C))
            entry=dict(step=current,vs_r9=total)
            if k<32:entry['prior_ok']=passes(total,1000)and (k>=16 or total['net'][0]>=1000)
            if k<16:
                root=calc(edge(D,A,C))
                entry['root']=root
                entry['root_ok']=passes(root,1000)
            if k<6:
                base=calc(original(D,C))
                earlier=passes(base,100,50000000 if not k else 0)
                entry['original']=base
                entry['master_ok']=earlier and (k!=0 or original(D,C)['absolute'][0]>=810000000)
                try:entry['linear']=linear(k,base)
                except ValueError:entry['master_ok']=False
            dst[name]=entry
        print(name,[(d[name]['vs_r9']['net_floor'],d[name]['step']['net_floor'],
            all(t for j,t in d[name].items()if j.endswith('_ok')))for d in result],file=sys.stderr,flush=True)
    return result
def main():
    sizes=(2,3,5,8)
    data=grade([RANK[:n]for n in sizes])
    for k,d in zip(sizes,data):
        print(k,[name for name,v in d.items()if any(not t for j,t in v.items()if j.endswith('_ok'))])
if __name__=='__main__':main()
