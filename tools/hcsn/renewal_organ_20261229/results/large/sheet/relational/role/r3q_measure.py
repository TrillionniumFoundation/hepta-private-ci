"""Typed measure semantics. Additional concepts are shared across tables."""
from r3q_schema import MEASURES,ORDINAL,IDENT
from rq_slots import stem,NOISE
from sheet_split import check,sha
import numpy as np
WEIGHTS={
  'amount':12,'quantity':5,'additive':1,'unit':5,'ordinal':-6,'timeline':-10,'identity':-6,'percent':-3,
  'frequency':-4,'unique':-14,'aggregate':3,'sum':11,'average':-8,'numeric_question':4,
  'of':-8,'predicate':4,'tallies':-2,'amount_noun':1,'total_how':2,'total_question':4,'total_follow':5,
  'countable':-7,'countable_wh':-6,'how_real':5,'how_ordinal':-3,'linear':-3,'header_hit':4,
  'prefix_header':3,'plural_header':1,'current_count':1,'current_project':0,'sum_marker':5,
  'is':0,'does':1,'tally_num':-1,'possession':2,'in_all':6,'post_total':3,'ordered':0,
  'many_count':-9,'total_declared':-1,'empty':0,'notmany':1,'text':-6,'duration':-1,
  'categorical':-9,'sum_role':6,'how_unit':6,'how_entity':-10,'how_did':6,'how_be':-5,'how_possess':2,'scope':4,'project_order':9,'project_pronoun':2}
INDEX=tuple(WEIGHTS.keys())
def measures(schema,data,answer):
    w,ty,ev,places,pos,(sel,conds,flags),_=data
    if not answer or not sel:return ()
    j,a,where=answer
    body=tuple(w[i]for z,i in enumerate(pos)if ev[z]!=15)
    s=' '+' '.join(body)+' '
    roots=set(stem(x)for x in body)
    keep=set(body)
    h=schema[0][j];heads=set(stem(x)for x in h)-NOISE
    found=bool(heads and heads<=roots)
    total='total'in keep
    tally=' how many 'in s;num=' number of 'in s
    cue=total or tally or num or ' how much 'in s
    additive=bool(heads&(MEASURES-ORDINAL))
    sort=bool(heads&ORDINAL)
    person=bool(heads&IDENT)
    noun=bool(heads&{'point','vote','score','salary','population','touchdown','goal','revenue','run','gold','silver','bronze','medal','attendance','budget','cost','amount','sum','win','yard','population','price','capacity','loss','minute','wicket'})
    units=bool(heads&{'km','m','kg','mile','dollar','million','usd','minute','hour','second','area','km2','yearly'})
    mention=any(tuple(w[k:k+len(h)])==h for k in range(len(w)))and bool(h)
    early=any(tuple(w[k:k+len(h)])==h for k in range(min(len(w),6)))and bool(h)
    countnoun=any(x in keep for x in ('people','records','rows','players','countries','teams','seasons','events','individuals','members','cities','states','athletes','episodes','races','years','entries','names'))
    before_total=any(body[i]=='total'and stem(body[i+1])in heads for i in range(len(body)-1))
    hints=lambda group:any(' '+q+' 'in s for q in group)
    z=[]
    def emit(k,v):
        if v:z.append(k)

    emit('amount',' how much ' in s)
    emit('quantity',bool({'amount','quantity','value'}&keep))
    emit('additive',additive)
    emit('unit',units)
    emit('ordinal',sort)
    emit('timeline',bool(heads&{'year','season','day','week','month','date','episode','age'}))
    emit('identity',person)
    emit('percent',bool(heads&{'percent','percentage','rate','average','ratio'}))
    emit('frequency',bool(keep&{'count','times','often','frequency'}))
    emit('unique',bool(keep&{'different','unique','distinct'}))
    emit('aggregate',total)
    emit('sum',bool(keep&{'sum','sums','add','summed','combined','together','plus'}))
    emit('average',bool(keep&{'average','mean','avg'}))
    emit('numeric_question',cue)
    emit('of',num)
    emit('predicate',any(o for c,o,v in where))
    emit('tallies',tally)
    emit('amount_noun',noun)
    emit('total_how',total and tally)
    emit('total_question',total and 'total' not in h and not num)
    emit('total_follow',before_total)
    emit('countable',countnoun)
    emit('countable_wh',countnoun and bool({'are','were','there'}&keep))
    emit('how_real',tally and found)
    emit('how_ordinal',sort and tally)
    emit('linear',bool(keep&{'name','list','show','give'}))
    emit('header_hit',mention)
    emit('prefix_header',early)
    emit('plural_header',any(x.endswith('s')for x in h))
    emit('current_count',a==3)
    emit('current_project',a==0)
    emit('sum_marker',hints(('add up','in total','combined','altogether')))
    emit('is',bool({'is','was'}&keep))
    emit('does',bool({'did','does','do'}&keep))
    emit('tally_num',num and tally)
    emit('possession',bool({'has','have','had','get','got','earned','received','scored'}&keep))
    emit('in_all',hints(('in all','in total','put together')))
    emit('post_total',bool(body)and body[-1]=='total')
    emit('ordered',bool({'most','fewest','earliest','highest','lowest','maximum','minimum'}&keep))
    emit('many_count',hints(('are there','were there','of the','different')))
    emit('total_declared','total'in h)
    emit('empty',not where)
    emit('notmany',not tally)
    emit('text',ty[j]=='text')
    emit('duration',bool({'year','day','week','age','time'}&roots))
    emit('how_did',tally and bool(keep&{'did','does','do'}))
    emit('how_be',tally and bool(keep&{'are','were','is','was'}))
    emit('how_possess',tally and bool(keep&{'has','have','had','got','earned','received','scored'}))
    emit('scope',len(where)>1)
    emit('project_order',a==0 and any(o for c,o,v in where))
    emit('project_pronoun',a==0 and bool({'which','what'}&keep))
    emit('categorical',heads and not found and countnoun)
    emit('sum_role',total and additive and 'total'not in h and not num)
    emit('how_unit',tally and additive and not sort)
    emit('how_entity',tally and person)
    return tuple(z)
def score(attrs):
    return sum(WEIGHTS[k] for k in attrs)

CONCEPT=('current_count','aggregate','of','tallies','how_did','how_be','predicate','scope','prefix_header','additive','ordinal','possession')
def context(attrs):
    return sum(1<<i for i,k in enumerate(CONCEPT)if k in attrs)
def eligible(answer,ty,gate):
    return bool(answer and not gate and answer[1]in (0,3)and ty[answer[0]]=='real')
def change(answer):
    return [answer[0],4,answer[2]]
def matrix(indices=()):
    # Six-wide layout shared with the HIA v9 parent. Channel 4 = SUM.
    arr=np.zeros((len(INDEX)+(1<<len(CONCEPT)),6),dtype='<f4')
    for i,k in enumerate(INDEX):arr[i,4]=WEIGHTS[k]
    for k in indices:
        check(type(k)is int and 0<=k<1<<len(CONCEPT),'row bounds')
        arr[len(INDEX)+k,4]=32
    return arr
class Switch:
    def __init__(self,indices=(),vm=None):
        self.rows=frozenset(indices)
        self.array=matrix(self.rows)
        self.digest=sha(self.array.tobytes())
        self.values=(self.array+64).astype(int).ravel().tolist()
        self.vm=vm
    def reduce(self,idx):
        total=0
        for r in idx:
            a=r*6+4
            if self.vm:check(self.vm('address',r,4)==a,'address')
            prev=total;weight=self.values[a]
            total=self.vm('vote',prev,weight)if self.vm else prev+weight
            check(total==prev+weight,'addition')
        return total-64*len(idx)
    def pick(self,attrs):
        u=self.reduce([INDEX.index(k)for k in attrs])
        k=context(attrs)
        v=self.reduce([len(INDEX)+k])
        check(u==score(attrs) and v==32*int(k in self.rows),'lookup')
        return u,v
def edit(groups,floor=1):
    # Every changed row is a pre-existing semantic class. No lexemes or example ids.
    slots=sorted(k for k,(ok,harm)in groups.items()if ok>=floor and harm==0)
    base=matrix();before=sha(base.tobytes());after=matrix(slots)
    check(np.count_nonzero(after-base)==len(slots),'rank one coefficients')
    test=after.copy()
    for k in reversed(slots):test[len(INDEX)+k,4]-=32
    check(before==sha(test.tobytes()),'rollback')
    return dict(shape=list(after.shape),row_order=INDEX,context=CONCEPT,threshold=floor,enabled=slots,
             before=before,after=sha(after.tobytes()),restored=sha(test.tobytes()),offset=64,increment=32)
