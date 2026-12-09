"""Compile four joint Bernoulli scores into six clamped hidden coordinates of the existing two-bit HMCELL3 packet."""
import collections,hashlib,json,math,os,random,struct,sys,time
from pathlib import Path
from corpus import enc,load,sha,write
from learn import choose_vocabulary,packet_eval,softmax,brier
Q=4096

def fit_joint(docs,train,vocab):
    counts=[collections.Counter() for _ in range(4)]
    ns=[0]*4
    for key,rec in train.items():
        c=rec['label'];ns[c]+=1;counts[c].update(docs[key]['identifiers'].keys())
    rows=[]
    for c,n in enumerate(ns):
        ps=[(counts[c][w]+1)/(n+2) for w in vocab]
        # d log p(x|c) expressed on signed (rather than 0/1) indicators.
        rows.append([.5*(math.log(p)-math.log1p(-p)) for p in ps]+[.5*sum(math.log(p)+math.log1p(-p) for p in ps)])
    # Shared additive functions cancel identically from every pair of class scores.
    rows=[[v-avg for v,avg in zip(row,[sum(col)/4 for col in zip(*rows)])] for row in rows]
    def project(scale):
        result=[[4*round(v*scale) for v in row] for row in rows]
        for c,row in enumerate(result):row[-1]-=c
        bounds=[sum(abs(x-y) for x,y in zip(result[i],result[j])) for i in range(4) for j in range(i)]
        return result,bounds
    for scale in [*range(1024,0,-1),*(2**(-i) for i in range(1,24))]:
        joint,bounds=project(scale)
        if max(bounds)<=Q:break
    else:raise ValueError('no representable scale')
    hidden=[[0]*64 for _ in range(65)];head=[[0]*2 for _ in range(65)]
    # max(a,b)-max(c,d) = b-d + relu(a-b) - relu(c-d).
    # For bounded x, clip(x-Q,-Q,Q)+Q evaluates exactly to relu(x).
    def wire(i,j,idx,rectify):
        for k in range(65):hidden[k][idx]=joint[i][k]-joint[j][k]
        if rectify:hidden[64][idx]-=Q
    for bit,(a,b,c,d) in enumerate(((1,3,0,2),(2,3,0,1))):
        idx=3*bit
        wire(b,d,idx,False);wire(a,b,idx+1,True);wire(c,d,idx+2,True)
        for unit,mult in enumerate((1,1,-1)):head[idx+unit][bit]=Q*mult
    weights=[w for row in hidden+head for w in row];assert len(weights)==4290 and all(-32768<=w<=32767 for w in weights)
    packet=b'HMCELL3\0'+struct.pack('<HHHHII',1,64,64,2,Q,len(weights))+struct.pack('<'+'h'*len(weights),*weights)
    return rows,joint,packet,dict(scale=scale,l1_pairwise_bounds=bounds,maximum=max(bounds),threshold=Q,
        active_hidden_coordinates=6,logical_hidden_width=64,signed_integer_parameters=len(weights),nonzero_parameters=sum(x!=0 for x in weights),
        ties='lowest numeric class; integer transformed score is 4*qclass-id',training_files=sum(ns))

def evaluate(v,rows,joint,packet):
    x=v+[1];raw=[sum(a*b for a,b in zip(x,w)) for w in rows];qs=[sum(a*b for a,b in zip(x,w)) for w in joint]
    qchoice=max(range(4),key=qs.__getitem__);logits=packet_eval(packet,v)
    wanted=[max(qs[1],qs[3])-max(qs[0],qs[2]),max(qs[2],qs[3])-max(qs[0],qs[1])]
    assert logits==[Q*a for a in wanted]
    native=sum((int(m>=0)<<bit) for bit,m in enumerate(logits));assert native==qchoice and len(set(qs))==4
    return dict(float_scores=raw,quantized_scores=qs,float_choice=max(range(4),key=raw.__getitem__),code=native,logits_q24=logits)

def main():
    out,docs_path,train_path,val_path=map(Path,sys.argv[1:]);docs=load(docs_path);train=load(train_path);val=load(val_path)
    vocab=choose_vocabulary(docs,train);rows,integer,packet,proof=fit_joint(docs,train,vocab)
    held=sorted(set(docs)-set(train)-set(val));assert held
    trm=load(out/'PERCEPTION.json');assert trm['vocabulary']==vocab and trm['training_set_digest']==sha(enc(train))
    allraw={**load(out/'TRAIN-AND-VALIDATION-RETURNS.json'),**load(out/'CONFIRMATION-SEALED.json')}
    rng=random.Random(11186245)
    stress=[[a]*64 for a in (1,-1)]+[[rng.choice((-1,1)) for _ in range(64)] for k in range(1024)]
    for i in range(4):
        for j in range(i):
            coeff=[a-b for a,b in zip(integer[i][:-1],integer[j][:-1])]
            for sign in (-1,1):stress.append([sign*(1 if c>=0 else -1) for c in coeff])
    for v in stress:evaluate(v,rows,integer,packet)
    pred={};start=time.monotonic_ns()
    for k,d in docs.items():
        vec=[1 if w in d['identifiers'] else -1 for w in vocab]
        pr=evaluate(vec,rows,integer,packet);orig=allraw[k]['ordinary_same_64']
        # Equal-posterior ties can differ at floating precision; retain every disagreement.
        pairs=[pr['float_scores'][j]-pr['float_scores'][0]-(orig['scores'][j]-orig['scores'][0]) for j in range(4)]
        assert max(map(abs,pairs))<1e-8
        pr['original_bayes']=orig['code'];pr['feature64']=allraw[k]['learned']['feature64'];pred[k]=pr
    grid=[0,.015625,.0625,.125,.25,.5,1,2,4]
    t=min(grid,key=lambda t:sum(brier(softmax([a/(4*proof['scale']) for a in pred[k]['quantized_scores']],t),y['label']) for k,y in val.items()))
    for k,pr in pred.items():pr['probs']=softmax([a/(4*proof['scale']) for a in pr['quantized_scores']],t)
    with (out/'joint.hmcell').open('xb') as f:f.write(packet);f.flush();os.fsync(f.fileno())
    sealed=write(out/'JOINT-CONFIRMATION.json',{k:pred[k] for k in held});train_sha=write(out/'JOINT-TR-VAL.json',{k:pred[k] for k in sorted(set(train)|set(val))})
    meta=dict(proof=proof,packet=sha(packet),bytes=len(packet),train_scores=train_sha,sealed=sealed,stress=len(stress),checked=len(pred),held=len(held),
        validation_temperature=t,elapsed_evaluation_ns=time.monotonic_ns()-start,formula='max(sA,sB)-max(sC,sD) = (sB-sD)+relu(sA-sB)-relu(sC-sD)',
        real_rows=rows,quantized_rows=integer,held_labels_opened_by_model=0)
    print('JOINT-SEALED',sealed,write(out/'JOINT-MODEL.json',meta),len(held),flush=True)
if __name__=='__main__':main()
