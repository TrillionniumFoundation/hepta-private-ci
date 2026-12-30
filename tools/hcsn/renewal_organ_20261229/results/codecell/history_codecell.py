"""Direct lexical bank, independent numerical ABI test. No queries or task labels required."""
import argparse,os,struct,math,itertools
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
import numpy as np
def fetch(ids,root,k):
    oid=ids[k];f=root/oid
    check(len(oid)==40 and set(oid)<=set('0123456789abcdef') and not f.is_symlink() and f.is_file() and f.stat().st_size<1000000)
    buf=f.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()==oid)
    return buf


HEADER=struct.pack('<8s14I',b'HCSNRZR1',1,16909060,64,4092,32,32,28,64,1,1,1,1,0,0)
def unpack(data):
    check(len(data)==16432 and data[:64]==HEADER)
    w=np.frombuffer(data,dtype='<f4',offset=64).astype(float)
    check(np.isfinite(w).all() and np.abs(w).max()<=16)
    return w


ALPH=np.array([-6.,-3.,0.,.5,1.,1.5,2.])
DATA="eJztVj2vTUEUPTPvqUTHf6D2kTwiCq2WUiRECDWFj0RDaH0WFLwI/0DQ0FOi4TdQvGonxL1n1t577T3n3kdEI97LyTozZ/aeNXutmbl1GP/q7H/EOjaGoWi/P7MuwSv3S03jBOFl3tLOsR9fZWwW7W9jKUW1bv2G+dNMlrtGAiMrC8O8mqsMXSrOB3aViNdhxVZV4sQ9p5iUliXSjxF6L0REaH4ZIwd+mHGh/kKfvD2UPJW+Lqtf7JilQlmU56xZZGr9rX9GWkRD4vR10MJU/17Yb5lnR9ACxUqstfARWpliTghrY206schzUaEqmSOHFH83OUOKubYb2ehtDzXJKlNyL9MCk++1xdr7nKx6ZtwYCocZcVqAppm9hR3ZPrhLo/mICM2tufWdPO/1onGVci59cmGib4L+7KdQk7I4vXm4xvxaasRGDViHoHexfRz2hluODz2O0zxi85BJiqN7g9Y6tlfiOTQebDTbgir4vqJlCP6XSWJ6+33Q27BMXCFmusoFBo/e1BLTus4tpiIDrUVsnPii8q5RtKUEgY2j8BXGzG3N/b6wp9t/RoOOIBdUbFjOwnaz8ehoNBcZfH7DgJvQONfQ7pLeFHZPmUdaJonX2eBWCQkmKJHX9RqkD9NnwsSqLE5IjxLS96UWE7lYXraDzh187Amm7B3r0//4YD929WW/1b5iVJVp/d03NZAqbT79fRAjtVp0tpt/iVzmJ5MykH7js7pgSP/4Dq1xLVFyPyer11IbMu6Mjek5wm9ZGfJ256Shnrod6vwo7c6/7OigN7qPgugx4AXgRQRcaTBcBb4Dvgfux/gDwJ3AXcDPwC/Ak8h7CvgR+Al4D3nvA58BnwN3I88e4F7gPuBW5NkGvA28A3wFfA18jLgnwHXgdnzfATwCvAa8BD6XgdfRfwO4DnwKPAg8BFxF3BbgceAJ4GHgGvicBp4Dnge+Ab4FfgB+B/4AnsG8Z4E3gZvpmf2Q9c3+2Uzv7KfN9P5TfbNfflXv7Mvf1TvrufaX9LsFvAt8AHwBfAl8CHykbeT9CvwGzPpnf/z3Q8N/xQ8/AR5v1EM="
import ast,re,base64,zlib,json,numpy as np,hashlib
from pathlib import Path
def check(ok):
    if not ok:raise ValueError('storage or algebra')
def sha(b):return hashlib.sha256(b).hexdigest()
def lexical(raw):
    check(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()=='0c3c5cb78c22bd3ac91315dae1d7190f2fbf0ffa')
    # Only literal tables. The comprehension and all statements are ignored.
    tables={}
    for node in ast.parse(raw.decode()).body:
        if isinstance(node,ast.Assign)and isinstance(node.targets[0],ast.Name)and node.targets[0].id in ('SEED','BANK','FOOD','AUTO','TRAVEL'):
            tables[node.targets[0].id]=ast.literal_eval(node.value)
    cols=['BANK','FOOD','AUTO','TRAVEL']
    terms={}
    for j,label in enumerate(cols):
        for row in [('',tables['SEED'][j],'','')]+list(tables[label]):
            for change,string in zip((2,1,-6),row[1:]):
                for word in string.split('|'):
                    if word:
                        token=' '.join(re.findall('[a-z0-9]+',word.casefold()))
                        terms.setdefault(token,[0]*4)[j]+=change
    names=sorted(terms)
    y=np.array([terms[n]for n in names],np.int8)
    check(y.shape==(733,4)and sorted(np.unique(y).tolist())==[-12,-6,0,1,2,3,4])
    groups=[];peaks=[]
    for width in [1024,2048,2560]:
        size=width-40-len(names)
        b=np.zeros((len(names),size))
        for i,n in enumerate(names):
            chars=list(map(ord,'^'+n+'$'))
            for u,v,w in zip(chars,chars[1:],chars[2:]):b[i,(257*(257*u+v)+w)%size]+=1
            b[i]/=np.linalg.norm(b[i])
        x=np.concatenate([.5*np.eye(len(names)),np.sqrt(.75)*b],axis=1)
        scores=(x@x.T-np.eye(len(names))).max(axis=1)
        u=np.linalg.solve(x@x.T,x)
        src=(np.array([-1.,-.5,0.,.25,.5,.75,1.],dtype='<f4')*.4)[np.searchsorted([-12,-6,0,1,2,3,4],y)].astype(float)
        first=(src.T@u).astype('<f4')
        peaks.append(sha(first.tobytes()))
        groups.append(np.argsort(-scores,kind='stable')[:64])
    return peaks,y,np.array(groups,dtype='<i8')

def archive(ids,root):
    data=zlib.decompress(base64.b64decode(DATA,validate=True))
    check(len(data)==733*4+3*64*8)
    y=np.frombuffer(data[:2932],np.int8).reshape(733,4)
    hot=np.frombuffer(data[2932:],'<i8').reshape(3,64)
    reports=[json.loads(fetch(ids,root,'R'+str(i)))for i in [12222,12223,12224,12226,12230]]
    local=[json.loads(b)for b in fetch(ids,root,'R12235').splitlines()]
    summaries=[]
    for a,p,order in zip(reports[:3],local,hot):
        check(a['keys']==733 and a['steps_per_arm']==1024 and a['hot_sha256']==sha(order.tobytes()) and len(set(order))==64)
        b=reports[3][a['size']]
        check(b['queries']==5500 and b['original_correct']==4813)
        row={'model':a['size'],'hot_sha256':a['hot_sha256'],'first_sha256':a['first_sha256'],'task_queries':5500,'task_parent_correct':4813}
        for arm in ('coupled','old_value','dual'):
            aa=a['arms'][arm];bb=b['arms'][arm]
            check(len(aa)==len(bb)==16 and aa[-1]['phase']=='restore' and bb[-1]['step']==1024)
            row[arm]=dict(final_hot=aa[-1]['hot_wrong'],final_cold=aa[-1]['cold_wrong'],
                          final_task_wrong=bb[-1]['wrong'],final_task_regressions=bb[-1]['regression_vs_original'],
                          worst_task_disagreement=max(v['wrong']for v in bb))
        check(p['size']==a['size'] and p['field_updates']==1024 and p['independent_weight_writes_per_edit']==4)
        row['sparse_control']={k:max(r[k]for r in p['stages']) for k in ('cold_errors','hot_errors','differences_with_minimum')}
        row['sparse_control']['final_shared_delta']=p['final_shared_delta']
        summaries.append(row)
    check(len(local)==3)
    typo={}
    for k,a in reports[4]['damaged'].items():
        n=reports[4]['clean'][k]['correct']
        check(n-a['regressions']+a['recoveries']==a['correct'])
        typo[k]=dict(original=n,damaged=a['correct'],regressions=a['regressions'],recoveries=a['recoveries'])
    return y,hot,dict(upstream=summaries,upstream_typo=typo,source_sha256=sha(y.tobytes()))

def address(i):
    word=0;mask=0
    for j in (3,5,6,7,9,10,11,12,13,14,15):
        if i&1:
            word|=1<<(j-1);mask^=j
        i>>=1
    check(i==0)
    for j in (1,2,4,8):
        if mask&j:word|=1<<(j-1)
    return word|((word.bit_count()&1)<<15)

def gain():
    f=1-.375*math.exp(-.85);dt=.525
    l=.5+f;db=math.exp(-.75*dt);gap=(l-.75)*dt
    g=.1875*f*dt*db*(-math.expm1(-gap)/gap)
    b=db*.5+g*.5+((1-db)*(9+2*f/l)/16-g*.5/l)
    return 6*(float(np.float32(b))-.375)

G=gain()
CODES=np.array([address(i)for i in range(733)],np.uint16)
POPS=np.array([i.bit_count()for i in range(65536)],np.uint8)
ZZ=np.array([G/(1+math.exp(16*d-24))for d in range(17)],'<f4').astype(float)

def bank(source):
    w=np.zeros((23,4092),'<f4')
    for i,code in enumerate(CODES):
        c,j=divmod(i,32);w[c,1024+j]=1.25
        gate=w[c,2112+32*j:2144+32*j]
        gate[:16]=[16 if int(code)&(1<<m)else -16 for m in range(16)]
        bias=24-16*int(POPS[code])
        a,b=divmod(bias,16)
        gate[16:]=a;gate[16:16+b]+=1
        w[c,3168+j:3328+j:32]=np.r_[source[i],1.]/G
    raw=b''.join(HEADER+row.tobytes()for row in w)
    check(len(raw)==377936)
    decoded=np.stack([unpack(raw[i:i+16432])for i in range(0,len(raw),16432)])
    check(np.array_equal(decoded,w))
    return w,raw

def certificate():
    dn=POPS[CODES[:,None]^CODES[None,:]]
    np.fill_diagonal(dn,16)
    check(dn.min()==4)
    # Every reachable product uses exactly a rounded activation and a rounded head coefficient.
    terms=ZZ[:,None]*(ALPH/G).astype('<f4').astype(float)[None,:]
    good=float(abs(terms[:2]-ALPH).max())
    v2=float(abs(terms[2]).max());v3=float(abs(terms[3:]).max())
    # At most eight codes at distance two (their flip pairs are disjoint). Distance >=3 for all competitors in a valid ball.
    # Sum absolute masses globally. Each side's 32-term positive or signed accumulation remains bounded.
    total=6+good+8*v2+733*v3
    rounding=total*((1+2**-24)*(1+2**-45)-1)+1.e-12
    valid=good+732*v3+rounding
    reject=8*v2+733*v3+rounding
    check(total<7 and valid<.25 and reject<.25)
    return dict(min_distance=4,activation_gain=G,matched_error=good,leak_at_two=v2,
                leak_after_two=v3,stored_roundoff_allowance=rounding,
                valid_uniform_bound=valid,reject_uniform_bound=reject,half_gap=.25)

def decode(w,source,all_words=False):
    # Independent ground truth enumerates assigned balls. Score computation only sees 16 input bits.
    oracle=np.full(65536,-1,np.int32)
    for mask in [0]+[1<<j for j in range(16)]:
        check((oracle[CODES^mask]==-1).all());oracle[CODES^mask]=np.arange(733)
    assigned=np.flatnonzero(oracle>=0)
    check(len(assigned)==12461)
    words=np.arange(65536)if all_words else assigned
    mat=w[:,3168:3328].copy().reshape(23,5,32).astype(float)
    gates=w[:,2112:3136].reshape(736,32)[:733].copy().astype(float)
    check((w[:,3136:3168]==0).all()and(w[:,4064:]==0).all() and(w[:,3328:4064]==0).all())
    check((w[:,:1024]==0).all() and(w[:,1056:2112]==0).all()and(w[:,1024:1056].ravel()[:733]==1.25).all())
    check((mat[-1,:,-3:]==0).all())
    max_good=max_bad=0.;wrong=qbad=0;bound=certificate()
    for i in range(0,len(words),512):
        q=words[i:i+512];idx=oracle[q];valid=idx>=0
        x=np.ones((len(q),32));x[:,:16]=((q[:,None]>>np.arange(16))&1)
        logits=x@gates.T
        dist=POPS[q[:,None]^CODES[None,:]]
        check((24-16*dist.astype(int)==logits).all())
        z=np.zeros((len(q),736));z[:,:733]=ZZ[((24-logits)/16).astype(int)]
        out=np.zeros((len(q),5))
        for h in range(23):
            tmp=np.zeros_like(out)
            for j in range(32):tmp+=z[:,32*h+j:j+32*h+1]*mat[h,:,j]
            out+=tmp.astype('<f4').astype(float)
        pred=ALPH[np.argmin(abs(out[valid,:4,None]-ALPH),axis=-1)]
        wrong+=int(np.sum((pred!=source[idx[valid]]).any(axis=1)))
        qbad+=int(np.sum((out[:,4]>=.5)!=valid))
        if np.any(valid):
            max_good=max(max_good,float(np.max(abs(out[valid]-np.column_stack([source[idx[valid]],np.ones(sum(valid))])))))
        if np.any(~valid):max_bad=max(max_bad,float(np.max(abs(out[~valid]))))
    check(wrong==qbad==0 and max_good<=bound['valid_uniform_bound'] and max_bad<=bound['reject_uniform_bound'])
    return dict(words=len(words),assigned=len(assigned),score_mismatches=wrong,presence_errors=qbad,
                max_assigned_error=max_good,max_unassigned_abs=max_bad if all_words else None)

def verify(ids,root,lexicon=None,bankfile=None):
    y,hot,r=archive(ids,root)
    if lexicon is not None:
        peaks,yy,hh=lexical(lexicon.read_bytes())
        check(np.array_equal(y,yy)and np.array_equal(hot,hh))
        check(peaks==[a['first_sha256']for a in r['upstream']])
    source=.5*y.astype(float)
    w,raw=bank(source)
    if bankfile:
        with bankfile.open('xb')as out:out.write(raw)
    r.update(bank_sha256=sha(raw),bytes=len(raw),uncompressed_int8_baseline_bytes=y.nbytes,
             nonzero_parameters=int((w!=0).sum()),coefficient_bound=float(abs(w).max()),
             analytically_rebuilt_first_matrices=[a['first_sha256']for a in r['upstream']]if lexicon else None,
             base=decode(w,source,True),certificate=certificate(),overwrites=[])
    for order in hot:
        target=source.copy();columns=np.argmax(abs(source)>0,axis=1)
        for i in order:
            h=columns[i]
            target[i,h]=-6 if source[i,h]>0 else 2
        new,edited=bank(target)
        check(np.count_nonzero(new!=w)==64)
        for _ in range(8):
            for want,expect in [(target,edited),(source,raw)]:
                for i in order:
                    c,j=divmod(i,32);h=columns[i]
                    off=3168+32*h+j;v=np.float32(want[i,h]/G)
                    check(w[c,off]!=v)
                    w[c,off]=v
                check(b''.join(HEADER+row.tobytes()for row in w)==expect)
        r['overwrites'].append(dict(sha256=sha(edited),writes=1024,changed_scalars=64,
                                matched_overwrites=8,bitwise_restores=8,readout=decode(new,target,True)))
    # Explicit 3 flip alias to a different vector. 2 flips never intersect an assigned ball.
    alias=None
    for i in range(1,len(CODES)):
        if POPS[CODES[i]]==4 and np.any(y[i]!=y[0]):
            word=int(CODES[i])&(int(CODES[i])-1)
            check(word.bit_count()==3 and (word^int(CODES[i])).bit_count()==1)
            alias=dict(original=0,other=i,received=word)
            break
    check(alias is not None)
    u=np.arange(733)[:,None]^(1<<np.arange(10))
    r.update(triple_error_alias=alias,uncoded_10bit_single_flips=int(u.size),
             uncoded_wrong_valid_addresses=int((u<733).sum()),distinct_banks=len(set([r['bank_sha256']]+[z['sha256']for z in r['overwrites']])))
    return r

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--lexicon',type=Path)
    p.add_argument('--write-bank',type=Path)
    a=p.parse_args()
    print(json.dumps(verify(json.loads(a.index.read_text()),a.cache,a.lexicon,a.write_bank),sort_keys=True,indent=1))
