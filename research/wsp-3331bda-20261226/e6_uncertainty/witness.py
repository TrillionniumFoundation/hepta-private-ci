"""After-the-fact calibration-only witness for interior minima. No selection."""
import json
import cohort as co
from main import inputs
from exact import F,box,check
from pairs import pack,sha

def witness(t,w):
    c,b=t.curve(w),t.pure(0)
    value,p=c.worst(b)
    endpoints=[c(i)-b(i) for i in (0,1)]
    affine=(1-p)*endpoints[0]+p*endpoints[1]
    i=c.knots.index(p)
    neighbors=c.knots[max(0,i-1):i+2]
    e=t.error
    return dict(p=str(p),candidate_knots=len(c.knots),
                neighboring_gains=[[str(x),box(c(x)-b(x)-e,c(x)-b(x)+e)] for x in neighbors],
                endpoints=[box(v-e,v+e) for v in endpoints],
                endpoint_bias=box(min(endpoints)-value-2*e,min(endpoints)-value+2*e),
                affine_bias=box(affine-value-2*e,affine-value+2*e))
if __name__=='__main__':
    raw=(co.HERE/'seal.json').read_bytes()
    seal=json.loads(raw)
    check(seal['inputs']==inputs(),'pin')
    pools,cohort=co.collect(co.setup(),co.VALID,co.TRAIN_SIZE,1)
    check(seal['cohort']==cohort,'cohort')
    t=co.table(pools,'clean')
    rows={}
    for key in ['linear','robust']:
        entry=seal['selection']['clean']
        w=tuple(map(F,entry['selected'][key]))
        rows[key]=witness(t,w)
        check(rows[key]['p']==entry['comparison'][key]['gain']['p'],'worst')
    print(pack(dict(healthy_calibration=rows,seal=sha(raw),program=sha(co.Path(__file__).read_bytes()))).decode())
