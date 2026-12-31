"""Controlled examples, not open language. Pure local policy. No training or answer imports."""
import struct,hashlib,re
from collections import Counter

# bit 1: food/beverage. bit 0: property/content. Expressions carry semantic information explicitly.
ROLES=(5,4,9,7)
SCENE='scene';USE='use';FULL='example'
OPTIONS=(SCENE,USE,FULL)
POLICIES=('none','fixed','active1','fixed_twice','active2','robust2','one_full','two_full')
def role_set(key,value):
    if key==FULL:return 1<<value
    return sum(1<<j for j in range(4)if (j>>(key==SCENE))&1==value)

def cues(word):
    return {
      SCENE:(('use '+word+' for the pizza','keep '+word+' on the food side'),
             ('use '+word+' for the drink','keep '+word+' on the beverage side')),
      USE:(('set the option to '+word,'the setting should be '+word),
           ('include '+word+' itself','the item should be '+word)),
      FULL:(('make the crust '+word,'use '+word+' for the crust'),
            ('scatter '+word+' on the pizza','please top it with '+word),
            ('send a '+word+' bottle of water','measure out '+word+' of water'),
            ('pour me some '+word,'bring a glass of '+word))
    }
def mask(word,key,text):
    if type(text)is not str or text.split().count(word)!=1 or key not in OPTIONS:return 0
    rows=cues(word)[key]
    seen=[i for i,pair in enumerate(rows)if text in pair]
    return role_set(key,seen[0])if len(seen)==1 else 0
def compile_table():
    out=[]
    for i in range(512):
        old,obs=divmod(i,16)
        z=old&obs if old<16 else 0
        role=ROLES[z.bit_length()-1]if z.bit_count()==1 else 0
        bits=(int(bool(z))<<8)|(z<<4)|role
        out.extend(1. if bits&(1<<j)else -1. for j in range(8,-1,-1))
    return struct.pack('<4608f',*out)
TABLE=compile_table()
def read(m,u):
    if type(m)is not int or type(u)is not int or not (0<=m<32 and 0<=u<16):raise ValueError('mask')
    row=struct.unpack_from('<9f',TABLE,36*(16*m+u))
    bits=sum(int(v>0)<<(8-j)for j,v in enumerate(row))
    return (bits>>4)&15,bits&15
def ask_best(m):
    # smallest worst-case branch under truthful answers, stable tie order
    return min((SCENE,USE),key=lambda k:max((m&role_set(k,v)).bit_count()for v in (0,1)))
def challenge(x,step,key):
    return (x['focus'],x['revision'],step,key)
def parse(response,expected):
    if response is None:return None
    if type(response)is not list or len(response)!=5:return 0
    if any(type(x)is not type(y)or x!=y for x,y in zip(response,expected)):return 0
    return mask(expected[0],expected[3],response[4])
def run(x,reply,policy):
    if policy not in POLICIES:raise ValueError('policy')
    if set(x)!={'focus','text','possible','revision'}:raise ValueError('item')
    if type(x['focus'])is not str or re.fullmatch('[a-z]{8}',x['focus'])is None or x['text'].split().count(x['focus'])!=1:
        raise ValueError('literal')
    if type(x['possible'])is not int or not 0<x['possible']<16 or x['possible'].bit_count()not in (2,4):
        raise ValueError('possible')
    if type(x['revision'])is not int or x['revision']<1:raise ValueError('revision')
    z=x['possible'];f=0
    robust=policy in ('robust2','two_full')
    calls={'none':0,'fixed':1,'active1':1,'one_full':1}.get(policy,2)
    c=Counter()
    for step in range(1,calls+1):
        if policy in ('fixed','fixed_twice'):k=SCENE
        elif policy in ('one_full','two_full'):k=FULL
        else:k=ask_best(z|f if robust else z)
        request=challenge(x,step,k)
        c['requests']+=1
        c['capacity']+=1+(k==FULL)
        msg=reply(request)
        evidence=parse(msg,request)
        if evidence is None:
            c['silent']+=1;continue
        if not evidence:
            c['malformed']+=1
            return 0,dict(c)
        c['valid']+=1
        c['received_capacity']+=1+(k==FULL)
        if robust:f=read(f,evidence)[0]|read(z,15^evidence)[0]
        z=read(z,evidence)[0]
        feasible=z|f if robust else z
        if not feasible:
            c['inconsistent']+=1
            return 0,dict(c)
        if policy=='active2'and feasible.bit_count()==1:break
    final=z|f if robust else z
    return read(final,15)[1],dict(c)
def proof():
    for m in range(32):
        for u in range(16):
            z=m&u if m<16 else 0
            e=ROLES[z.bit_length()-1]if z.bit_count()==1 else 0
            if read(m,u)!=(z,e):raise ValueError('F32')
    # All possible pairs of evidence subsets including erasure-as-universal at this level.
    n=0
    for m in range(1,16):
        for a in range(1,16):
            for b in range(1,16):
                zero=m;one=0
                for v in (a,b):
                    one=read(one,v)[0]|read(zero,15^v)[0]
                    zero=read(zero,v)[0]
                direct=sum(1<<j for j in range(4)if (m>>j)&1 and ((a|b)>>j)&1)
                if direct!=zero|one:raise ValueError('one lie')
                n+=1
    return dict(rows=512,truth_sets=n,table=hashlib.sha256(TABLE).hexdigest())
