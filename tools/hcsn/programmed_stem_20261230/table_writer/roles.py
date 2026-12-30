"""A disjoint field of editable role weights on the frozen HCSN table stem."""
import json,hashlib,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'table_cell'))
from model import Table,lemma,tokens,find,need
ROLES=('leading_attribute','largest_count','smallest_count','mean_count','measured_many',
       'measured_number','total_quantity','rows_with_amount','explicit_combination','nominal_statistic',
       'plain_cardinal','alternative_max','alternative_min','alternative_mean')
N=len(ROLES)


def identity(w):
    need(w.shape==(N,6) and w.dtype==np.int8 and np.max(abs(w.astype(int)))<=16)
    return hashlib.sha256(w.tobytes()).hexdigest()


def locate(text,headers,types,col):
    q=list(map(lemma,tokens(text)))
    hs=[list(map(lemma,tokens(h))) for h in headers]
    j=col
    # The perspective is always local to the question, with no row labels or table ID.
    def seek(phrase):return find(q,list(map(lemma,phrase.split())))
    def anyof(*terms):return any(seek(a)>=0 for a in terms)
    def first(*terms):return min((seek(a) for a in terms if seek(a)>=0),default=-1)
    numeric=j>=0 and types[j]=='real'
    at=next((p for p in range(len(q)) if j>=0 and q[p] in hs[j] and q[p] not in ('of','the','in')), -1)
    before=first('number of','how many','amount of','count of')
    peak=first('most','highest','greatest','biggest','maximum','largest','max')
    low=first('fewest','least','lowest','minimum','smallest','min')
    avg=first('average','mean','avg')
    order=first('most','highest','greatest','biggest','maximum','largest','fewest','least','lowest','minimum','smallest','average','total')
    rows=anyof('rows','entries','records','times','different','instances','in all','are there','were there')
    if j>=0 and 0<=at<order and q[0] in ('what','which','who','where','give','list','name','show'):
        if any(q[i] in ('with','has','had','have','for','that','whose','when') for i in range(at+1,order)):
            return 0,at
    if before>=0:
        if 0<=peak<before: return 1,peak
        if 0<=low<before: return 2,low
        if 0<=avg<before: return 3,avg
        if rows and anyof('amount of','how much','total','sum','number of'): return 7,before
        if anyof('total','combined','together','altogether','altogether in','in total','sum of') and numeric:
            return 6,before
        if numeric and not rows and 0<at-before<=4 and anyof('did','does','was','is','has','had','for','by','of the'):
            return (4 if seek('how many')>=0 else 5),before
    if anyof('combined','combined total','sum of','put together','in total','added up','altogether'):
        return 8,first('combined','sum of','put together','in total','added up','altogether')
    if j>=0 and at>=0 and any(w in hs[j] for w in ('average','total','mean','highest','maximum','minimum')):
        if not anyof('average of','sum of','how many','count','in total'):
            return 9,at
    if anyof('how often','how many','count','number of'):
        return 10,first('how often','how many','count','number of')
    if anyof('uppermost','peak','longest','largest','biggest','heaviest','maximum','most','maximal','greatest'):
        return 11,first('uppermost','peak','longest','largest','biggest','heaviest','maximum','most','maximal','greatest')
    if anyof('bottommost','minimum','fewest','shortest','cheapest','least','smallest','minimal'):
        return 12,first('bottommost','minimum','fewest','shortest','cheapest','least','smallest','minimal')
    if anyof('typical','averaging','mean','on average','arithmetic mean'):
        return 13,first('typical','averaging','mean','on average','arithmetic mean')
    return -1,-1


def project(a,r,i,w):
    if r<0 or not np.any(w[r]):return a
    need(0<=i<len(a))
    delta=w[r].astype(np.int64)
    # Negative components apply to the whole window; excitation occurs once.
    z=a+np.minimum(0,delta)
    z[i]+=np.maximum(0,delta)
    return np.clip(z,0,16)


class Reader:
    def __init__(self):
        self.base=Table()

    def code(self,text,headers,types):
        j,a=self.base.encode(text,headers,types)
        r,i=locate(text,headers,types,j)
        return j,a,r,i

    def run(self,item,w,mode='hia48'):
        j,a,r,i=item
        return self.base.read(project(a,r,i,w),mode),j
