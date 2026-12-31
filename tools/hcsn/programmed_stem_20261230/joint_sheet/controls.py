"""Component tests on synthetic paper studies. No GUI handles or output writes."""
from io import BytesIO
from collections import Counter
import numpy as np
from PIL import Image
from cards import LOTS,png
from engine_read import Reader,Invalid,PIN
from review import need,rolled,read_pixels
from work import rejected


def grade(plan,row):
    if plan is None:
        return 'refused'
    if plan.row==row and (plan.kind,plan.rate,plan.end,plan.total,plan.add)==rolled(row):
        return 'right'
    return 'wrong'


def damage(raw):
    a=np.array(Image.open(BytesIO(raw)))
    a[77:98,104:119]=255
    f=BytesIO()
    Image.fromarray(a).save(f,format='PNG')
    return f.getvalue()


def probes(page):
    reader=Reader(page)
    counts={k:Counter(right=0,wrong=0,refused=0) for k in
            ('page','direct','swap','sum','multiply','restore')}
    bad=Counter()
    fields=0
    for i,lot in enumerate(LOTS):
        original=png(lot,i)
        rows=read_pixels(original)
        need(rows==lot)
        for row in rows:
            n=row[4]
            a,b,c=row[1:4]
            terms=[a+(b-a)*j if c-b==b-a else a*(b//a)**j for j in range(n)]
            baseline=rolled(row)
            need(baseline[2:4]==(terms[-1],sum(terms)))
            counts['direct']['right']+=1
        for arm,count in counts.items():
            if arm=='direct':continue
            observed=reader.raster(original,arm)
            for row,seen in zip(rows,observed,strict=True):
                try:
                    plan=reader.solve(seen,arm)
                except Invalid:
                    plan=None
                count[grade(plan,row)]+=1
        fields+=sum(len(r) for r in rows)
        wrong=[('blank_digit',damage(original)),('wrong_file',png(LOTS[1-i],i))]
        for name,values in (
            ('constant',(3,3,3,5,100)),('inconsistent',(5,8,10,6,10)),
            ('fractional_ratio',(4,6,9,5,50)),('overflow',(7,35,175,8,200)),
            ('horizon',(3,5,7,2,100))):
            wrong.append((name,png(((lot[0][0],*values),)+lot[1:],i)))
        for name,image in wrong:
            bad[name]+=rejected(reader.infer,image,i+1)
    # A syntactically valid change of stock is deliberately not rejectable by format.
    lot=LOTS[0]
    replacement=((*lot[0][:-1],112),)+lot[1:]
    new=reader.infer(png(replacement,0),1)
    need(new[0].add!=reader.infer(png(lot,0),1)[0].add)
    return dict(page=PIN,fields=fields,observed_rows=len(LOTS)*6,weight_sha=reader.sources,
                row_scoring=counts,invalid_lots_blocked=bad,trials_per_error=2,
                legal_but_substituted_stock_accepted=True)
