"""Keep the selection, paired task sensitivity and relative prices reproducible."""
import json
from pathlib import Path
D=Path(__file__).resolve().parent
def read(path):return json.loads((D/path).read_bytes())
def compare(x,y):
    diff=[a-b for a,b in zip(x['per_task'],y['per_task'],strict=True)]
    assert len(diff)==40 and sum(diff)==x['clean']-y['clean']
    return dict(delta=[x[k]-y[k] for k in ('clean','writes','extra')],
                wins=sum(d>0 for d in diff),losses=sum(d<0 for d in diff),
                range_leave_one=[sum(diff)-max(diff),sum(diff)-min(diff)])
def check():
    final=read('balanced.json')
    select=read('chosen.json')
    old=read('../intent/evidence/calibrated.json')['purged']
    for price in [0,1]:
        for name,vals in select['boards'].items():
            def key(k):
                _,clean,writes,extra,_=vals[k]
                return clean-price*extra,-extra,-writes,-int(k[2]),-int(k[0])
            assert max(vals,key=key)==select['choices'][name+str(price)]
    assert select['choices']==dict(all0='1x1',all1='2x1',kept0='1x1',kept1='1x1')
    result={}
    for tag in ['1x1','2x0','2x1']:
        a=final['models'][tag[0]+'/-1']['rules']['4x'+tag[2]]
        def replay(k,shift):
            block=select['replication'][k+'/'+str(shift)]
            return dict(zip(('success','clean','writes','extra','reads'),block['totals']),per_task=block['paired'])
        rec={}
        for shift,condition in enumerate(('original','joint')):
            x=a['test'][condition]
            for name in ('language','wire'):
                ref=old[name]['test'][condition]
                rec[name+'/'+condition]=compare(x,dict(ref,per_task=ref['by_task']))
            rec['replica/'+condition]=compare(replay(tag,shift),replay('wire',shift))
        result[tag]=rec
    assert result['1x1']['wire/original']['delta']==[-2,-21,-9]
    assert result['1x1']['replica/original']['delta']==[-10,-36,-13]
    assert result['2x0']['wire/original']['delta']==[32,96,32]
    for k in ('1x1','2x0','2x1'):
        def model(drop):return final['models'][k[0]+'/'+str(drop)]['rules']['4x'+k[2]]
        assert all(model(d)['test']==model(-1)['test'] for d in range(4))
    return result
if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True,indent=2))
