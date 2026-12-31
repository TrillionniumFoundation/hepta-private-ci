"""Six logits. Integer F32 weights with a common offset at the HIA interface."""
import numpy as np
from pathlib import Path
from rq_control import Engine,LEX
from rq_slots import compile_query,words
from sheet_split import check,canonical,sha
ROOT=Path(__file__).resolve().parent
TAGS=['project','max','min','count','sum','avg']
CLASSES=['old_'+v for v in TAGS]+['equal','text','number','tally','total_number','total_tally','total_text',
            'literal_count','literal_sum','literal_avg','max_word','min_word','max_scaled','min_scaled',
            'field_number','field_total','field_tally','word_unique','word_list','word_wh','under_sort',
            'total_noun','total_ambig','compound','sum_hint','mean_hint','positional',
            'number_only','tally_verb','total_real','total_header','ordinal_num','time_num','times','quantity']
def field():
    a=np.zeros((len(CLASSES),6),dtype='<f4')
    def put(k,t,v):a[CLASSES.index(k),TAGS.index(t)]=v
    for name in TAGS:put('old_'+name,name,16)
    put('equal','project',2);put('text','project',3)
    put('number','count',2);put('tally','count',4)
    put('total_number','count',44);put('total_tally','count',29)
    put('total_text','count',13)
    put('literal_count','count',41);put('literal_sum','sum',52);put('literal_avg','avg',45)
    put('max_word','max',17);put('min_word','min',17)
    put('max_scaled','max',24);put('min_scaled','min',24)
    put('field_number','count',-12);put('field_total','sum',-13)
    put('field_tally','count',-14)
    put('word_unique','count',9);put('word_list','project',9);put('word_wh','project',3)
    put('under_sort','count',-10);put('total_noun','count',16);put('total_ambig','count',7)
    put('compound','count',4);put('sum_hint','sum',24);put('mean_hint','avg',24)
    put('positional','project',5)
    put('number_only','count',18);put('tally_verb','count',7)
    put('total_real','count',14);put('total_header','project',14)
    put('ordinal_num','project',15);put('time_num','min',5)
    put('times','count',9);put('quantity','count',4)
    return a
def matrix(off=()):
    a=field()
    for c in off:
        check(c in CLASSES[6:],'immutable parent interface')
        a[CLASSES.index(c)]=0
    return a
def serialize(off=()):
    a=matrix(off)
    return dict(off=list(off),classes=CLASSES,tags=TAGS,digest=sha(a.tobytes()),f32=a.tolist(),offset=64)
class VoteVM(Engine):
    def __init__(self,deps):
        super().__init__(deps)
        from hepta.hia_agent_assembly import assemble_program
        self.program=assemble_program((ROOT/'r2q_vote.hepta').read_text())
        self.reset()
class Vote:
    def __init__(self,stored,vm=None):
        check(stored==serialize(stored['off']),'matrix')
        w=np.array(stored['f32'],dtype='<f4')
        check(stored['digest']==sha(w.tobytes()),'bytes')
        self.entries=(w+stored['offset']).ravel().astype(int).tolist()
        self.vm=vm
    def winner(self,attrs):
        sums=[0]*6
        for item in attrs:
            i=CLASSES.index(item)
            for j in range(6):
                k=6*i+j
                if self.vm:
                    raw=self.vm('address',i,j);check(k==raw,'address')
                    k=raw
                val=self.entries[k];old=sums[j]
                new=self.vm('vote',old,val)if self.vm else old+val
                check(new==old+val,'vote')
                sums[j]=new
        score=[a-len(attrs)*64 for a in sums]
        ranked=sorted(range(6),key=lambda i:(-score[i],i))
        return ranked[0],score[ranked[0]]-score[ranked[1]]
def attributes(data,schema,aggregate):
    w,ty,ev,places,pos,(sel,conds,flags),flat=data
    old=max(range(6),key=lambda i:1 if i==0 else aggregate[i])
    outcome=['old_'+TAGS[old]]
    if not sel:return outcome
    hh=schema[0];j=sel[0][1];h=hh[j];text=ty[j]=='text'
    keep={w[x]for k,x in enumerate(pos)if ev[k]!=15}
    s=' '+' '.join(w)+' '
    tally=' how many 'in s
    number=' number of 'in s
    total='total'in keep
    rich='count'in keep and 'count'not in h
    def emit(key,test):
        if test:outcome.append(key)
    emit('equal',not any(i in (2,3,5,6)for i in ev))
    emit('text',text)
    emit('number',number)
    emit('tally',tally)
    emit('total_number',total and number)
    emit('total_tally',total and tally)
    emit('total_text',total and text)
    emit('literal_count',rich or bool(keep&{'counts','occurrences','frequency'}))
    emit('literal_sum',bool((keep-{'total'})&{'sum','sums','summation','summed','sumtotal'}))
    emit('literal_avg',bool(keep&{'average','averaged','avg','mean'}))
    emit('max_word',bool(keep&{'maximal','highest','maximum','greatest','maximums','largest','tallest','biggest','farthest'}))
    emit('min_word',bool(keep&{'minimal','lowest','minimum','smallest','least','fewest','shortest','littlest'}))
    emit('max_scaled',not text and bool(keep&{'latest','most','farthest','newest','last','recent','best'}))
    emit('min_scaled',not text and bool(keep&{'earliest','first','worst','oldest'}))
    emit('field_number',number and 'number'in h and not total)
    emit('field_total',total and 'total'in h)
    emit('field_tally',tally and ('number'in h or 'amount'in h))
    emit('word_unique',bool(keep&{'distinct','different','unique'})and (tally or number))
    emit('word_list',bool(keep&{'list','show','display','identify'}))
    emit('word_wh',bool(keep&{'which','what','who','when','where'}))
    emit('under_sort',bool(keep&{'highest','lowest','average','most','least'}))
    emit('total_noun',total and ('number'in keep or 'count'in keep))
    emit('total_ambig',total and not text)
    emit('compound',tally and len(conds)>1)
    emit('sum_hint',bool(keep&{'combined','together','summed','added','add','plus','summing'}))
    emit('mean_hint',bool(keep&{'typical','averaging','averages','approximately','mean'}))
    emit('positional',bool(keep&{'position','located','called','name'}))
    emit('number_only','number'in keep and 'number'not in h and not number and not tally and not total)
    emit('tally_verb',tally and bool(keep&{'are','do','have','did','were'}))
    emit('total_real',total and not text and 'total'not in h)
    emit('total_header',total and 'total'in h and not number and not tally)
    emit('ordinal_num',not text and bool(keep&{'first','last'})and (not set(h).intersection({'year','day','season','month','date','rank'})))
    emit('time_num',not text and bool(keep&{'first','earliest'})and bool(set(h).intersection({'year','day','season','month','date','rank'})))
    emit('times','how'in keep and bool(keep&{'times','often'}))
    emit('quantity',bool(keep&{'quantity','amount'}))
    return outcome
class Proxy:
    def __init__(self,kind,op):self.kind=kind;self.op=op
    def run(self,events,mode):return [100*int(i==self.kind)for i in range(6)],self.op
def improved(data,schema,head,vote,clock='clock'):
    agg,op=head.run(data[2],clock)
    attrs=attributes(data,schema,agg)
    chosen,gap=vote.winner(attrs)
    pred,_=compile_query(data,'main',clock,Proxy(chosen,op))
    return pred,gap,attrs
