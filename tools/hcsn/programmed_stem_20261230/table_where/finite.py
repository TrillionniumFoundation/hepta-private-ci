"""A finite in-memory comparison profile. No database, generated code or expression parser."""
from fractions import Fraction
import re
from where import normalize

PLAIN=re.compile(r'[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?')


class Ineligible(Exception):
    pass


def cast(x,kind):
    if x is None or type(x) not in (int,float,str):
        raise Ineligible('missing_or_type')
    s=normalize(x).strip()
    if kind=='text':
        return s.casefold()
    if kind!='real' or len(s)>80 or not PLAIN.fullmatch(s):
        raise Ineligible('nonplain_number')
    return Fraction(s.replace(',',''))


class Values:
    def __init__(self,types,rows):
        self.types=types
        self.n=len(rows)
        self.columns={}
        for j,kind in enumerate(types):
            try:
                self.columns[j]=tuple(cast(row[j],kind) for row in rows)
            except Ineligible:
                self.columns[j]=None

    def column(self,j):
        if type(j) is not int or not 0<=j<len(self.types):
            raise Ineligible('column')
        x=self.columns[j]
        if x is None:
            raise Ineligible('untyped_column')
        return x

    def value(self,structure):
        op,j,conds=structure
        if type(op) is not int or not 0<=op<=5:
            raise Ineligible('operator')
        if type(j) is not int or not 0<=j<len(self.types):
            raise Ineligible('column')
        chosen=list(range(self.n))
        for k,direction,v in conds:
            data=self.column(k)
            if type(direction) is not int or direction not in (0,1,2):
                raise Ineligible('comparator')
            if direction and self.types[k]!='real':
                raise Ineligible('text_order')
            right=cast(v,self.types[k])
            if not direction:
                chosen=[i for i in chosen if data[i]==right]
            elif direction==1:
                chosen=[i for i in chosen if data[i]>right]
            else:
                chosen=[i for i in chosen if data[i]<right]
        if op==3:
            return ('scalar',Fraction(len(chosen)))
        if not chosen:
            raise Ineligible('empty')
        if op and self.types[j]!='real':
            raise Ineligible('text_reduction')
        values=self.column(j)
        x=[values[i] for i in chosen]
        if op==0:
            return 'bag',self.types[j],tuple(sorted(x))
        if op==1:
            return 'scalar',max(x)
        if op==2:
            return 'scalar',min(x)
        total=sum(x,Fraction())
        return 'scalar',total if op==4 else total/len(x)

    def attempt(self,structure):
        try:
            return self.value(structure),None
        except Ineligible as problem:
            return None,problem.args[0]


def synthetic():
    t=Values(('text','real'),[('Lo',-2),('hi','1,000'),('Hi','-0.5'),('hi',1)])
    a=[(m,1,[(0,0,'HI')]) for m in range(6)]
    truth=[('bag','real',(Fraction(-1,2),Fraction(1),Fraction(1000))),
        ('scalar',1000),('scalar',Fraction(-1,2)),('scalar',3),
        ('scalar',Fraction(2001,2)),('scalar',Fraction(667,2))]
    if [t.value(z) for z in a]!=truth:
        raise ValueError('finite comparison mismatch')
    if t.value((0,0,[(1,1,'-1'),(1,2,5)]))!=('bag','text',('hi','hi')):
        raise ValueError('range reduction')
    for bad in [(5,0,[]),(3,1,[(0,2,'lo')]),(0,-1,[]),(4,1,[(1,0,'3%')]),(1,1,[(1,1,2000)])]:
        if t.attempt(bad)[0] is not None:
            raise ValueError('unexpected profile')
    return 12
