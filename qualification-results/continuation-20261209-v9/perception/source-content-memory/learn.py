"""Fit the same two-bit integer association head on three source encodings in a label-isolated process."""
import collections,functools,hashlib,json,math,os,random,struct,sys,time
from pathlib import Path
from corpus import enc,load,sha,write
Q=4096
def grouped_order(labels,epoch):
    pools=collections.defaultdict(list)
    for ident,r in labels.items():pools[(r['label'],r['group'])].append(ident)
    rng=random.Random(92237+epoch);groups=sorted(pools);rng.shuffle(groups)
    for values in pools.values():rng.shuffle(values)
    return [pools[g][i] for i in range(max(map(len,pools.values()))) for g in groups if i<len(pools[g])]
def choose_vocabulary(docs,tr):
    dfs=[collections.Counter() for _ in range(4)];ns=[0]*4
    for name,row in tr.items():
        label=row['label'];dfs[label].update(docs[name]['identifiers'].keys());ns[label]+=1
    total=sum(dfs,collections.Counter());n=sum(ns);words=[w for w in total if total[w]>=2]
    by=[]
    for c in range(4):
        def score(w):
            # Class-balanced posterior log odds; one pseudo-observation in either direction.
            yes=dfs[c][w];rest=total[w]-yes
            return math.log((yes+1)/(ns[c]-yes+1))-math.log((rest+1)/(n-ns[c]-rest+1))
        by.append(iter(sorted(words,key=lambda w:(-score(w),w))))
    selected=[];used=set()
    while len(selected)<64:
        for ranked in by:
            word=next(w for w in ranked if w not in used);selected.append(word);used.add(word)
    return selected
@functools.lru_cache(maxsize=50000)
def hashed(word):return int.from_bytes(hashlib.sha256(word.encode()).digest()[:8],'big')
def mask_bits(word):return [1 if word&(1<<(63-i)) else -1 for i in range(64)]
def representations(key,d,vocab):
    terms=d['identifiers'];vec=[0]*64
    for w,cnt in terms.items():
        value=hashed(w);n=min(3,cnt)
        for j in range(64):vec[j]+=n if value&(1<<(63-j)) else -n
    return {'sha':mask_bits(int(key[:16],16)),'simhash':[1 if x>=0 else -1 for x in vec],
            'learned':[1 if w in terms else -1 for w in vocab]}
def fit(bits,labels):
    weights=[[0]*65 for _ in range(2)];avg=[[0]*65 for _ in range(2)];n=0;updates=[]
    for epoch in range(12):
        count=0
        for k in grouped_order(labels,epoch):
            v=bits[k]+[1];target=labels[k]['label']
            for bit,w in enumerate(weights):
                sign=1 if target&(1<<bit) else -1
                if sign*sum(a*b for a,b in zip(w,v))<=0:
                    for j,num in enumerate(v):w[j]+=sign*num
                    count+=1
                for j,num in enumerate(w):avg[bit][j]+=num
            n+=1
        updates.append(count)
    ws=[[round(x*128/n) for x in row] for row in avg];assert all(-32768<=x<=32767 for a in ws for x in a)
    params=[Q if i==j else 0 for i in range(65) for j in range(64)]+[ws[j][i] for i in range(65) for j in range(2)]
    packet=b'HMCELL3\0'+struct.pack('<HHHHII',1,64,64,2,Q,len(params))+struct.pack('<'+'h'*len(params),*params)
    return ws,packet,updates
def packet_eval(pkt,v):
    fmt,dim,hid,bits,q,n=struct.unpack('<HHHHII',pkt[8:24]);assert (fmt,dim,hid,bits,q,n)==(1,64,64,2,4096,4290)
    w=struct.unpack('<'+'h'*n,pkt[24:]);x=[n*q for n in v]+[q]
    h=[max(-q,min(q,(sum(a*b for a,b in zip(x,w[j:4160:64]))+2048)//q)) for j in range(64)]+[q]
    return [sum(a*b for a,b in zip(h,w[4160+j::2])) for j in range(2)]
def bit_score(v,ws):
    logits=[sum(a*b for a,b in zip(v+[1],w)) for w in ws];code=sum((int(x>=0)<<j) for j,x in enumerate(logits))
    margins=[x/max(1,math.sqrt(sum(a*a for a in w))) for x,w in zip(logits,ws)]
    scores=[sum((1 if c&(1<<j) else -1)*a for j,a in enumerate(margins)) for c in range(4)]
    return code,scores,logits
def bayes_models(docs,tr,vocab):
    dfs=[collections.Counter() for _ in range(4)];counts=[collections.Counter() for _ in range(4)];ns=[0]*4
    for k,row in tr.items():
        c=row['label'];terms=docs[k]['identifiers'];ns[c]+=1;dfs[c].update(terms.keys());counts[c].update(terms)
    vocab_all=set().union(*counts);sums=[sum(x.values()) for x in counts]
    def evaluate(terms):
        small=[sum(math.log(((dfs[c][w]+1) if w in terms else (ns[c]-dfs[c][w]+1))/(ns[c]+2)) for w in vocab) for c in range(4)]
        full=[sum(n*math.log((counts[c][w]+1)/(sums[c]+len(vocab_all))) for w,n in terms.items() if w in vocab_all) for c in range(4)]
        return {'ordinary_same_64':small,'ordinary_full':full}
    return evaluate,dict(tokens=len(vocab_all),class_counts=ns,full_count_entries=sum(map(len,counts)))
def softmax(scores,t):
    vals=[(z-max(scores))*t for z in scores];e=[math.exp(x) for x in vals];return [x/sum(e) for x in e]
def brier(p,y):return sum((v-int(i==y))**2 for i,v in enumerate(p))
def main():
    output=Path(sys.argv[1]);docs=load(Path(sys.argv[2]));tr=load(Path(sys.argv[3]));va=load(Path(sys.argv[4]))
    assert set(tr).isdisjoint(va);confirmed=sorted(set(docs)-set(tr)-set(va));assert confirmed
    start=time.monotonic_ns();cpu=time.process_time_ns();vocab=choose_vocabulary(docs,tr)
    vectors={k:representations(k,d,vocab) for k,d in docs.items()};ordinary,meta=bayes_models(docs,tr,vocab)
    models={};files={};weights={};update={};pred={};domain=['sha','simhash','learned']
    for typ in domain:
        weights[typ],files[typ],update[typ]=fit({k:v[typ] for k,v in vectors.items()},tr)
        target=output/(typ+'.hmcell')
        with target.open('xb') as f:f.write(files[typ]);f.flush();os.fsync(f.fileno())
        models[typ]=sha(files[typ])
    peer={k:confirmed[(i+1)%len(confirmed)] for i,k in enumerate(confirmed)}
    for k,d in docs.items():
        vk=vectors[k];pred[k]={}
        for typ in domain+['masked','wrong_source']:
            key=typ if typ in domain else 'learned'
            x=vk[key] if typ in domain else ([-1]*64 if typ=='masked' else vectors[peer.get(k,k)][key])
            code,scores,l=bit_score(x,weights[key])
            # Independent full matrix implementation checks both raw integer logits and every sign.
            numeric=packet_eval(files[key],x);assert numeric==[n*Q for n in l]
            feature=''.join('1' if n>0 else '0' for n in x)
            pred[k][typ]=dict(code=code,scores=scores,logits_q24=numeric,feature64=hex(int(feature,2))[2:].zfill(16))
        for typ,score in ordinary(d['identifiers']).items():pred[k][typ]=dict(code=max(range(4),key=score.__getitem__),scores=score)
    temps={};grid=[0,.015625,.0625,.125,.25,.5,1,2,4]
    for a in next(iter(pred.values())):
        temps[a]=min(grid,key=lambda t:sum(brier(softmax(pred[k][a]['scores'],t),v['label']) for k,v in va.items()))
    for k,p in pred.items():
        for a,v in p.items():v['probs']=softmax(v['scores'],temps[a])
    heads=write(output/'PERCEPTION.json',dict(schema='hepta.research.source-identifier-presence64.v1',vocabulary=vocab,
             input='owner-attested identifier count inventory with source identity',bit_order='MSB first',training_set_digest=sha(enc(tr)),held_out_inputs_used_for_feature_selection=0))
    hit=write(output/'CONFIRMATION-SEALED.json',{k:pred[k] for k in confirmed});pv=write(output/'TRAIN-AND-VALIDATION-RETURNS.json',{k:pred[k] for k in sorted(set(tr)|set(va))})
    meta.update(weights=models,updates=update,heads=heads,validation_temperatures=temps,train_validation=pv,confirm=hit,train=len(tr),validation=len(va),held=len(confirmed),
                acquired_labels={'train':len(tr),'validation':len(va),'confirmation':0},elapsed_ns=time.monotonic_ns()-start,cpu_ns=time.process_time_ns()-cpu)
    print('SEALED',hit,write(output/'LEARNING.json',meta),len(confirmed),flush=True)
if __name__=='__main__':main()
