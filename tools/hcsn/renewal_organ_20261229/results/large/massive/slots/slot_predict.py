"""Prediction-only entry. Independently load head and check the integer projection on all calls."""
from slot_write import *
from slot_data import get
CHOICES=('both','all','english','loose')
def predict_all(d,src,bank_dir,storage,patch,lock,part='train'):
    n={'dev':2033,'train':11514}[part]
    need(json.loads((src/'slot_source.json').read_bytes())['part']==part,'source split')
    X=get(src,'x')
    need(len(X)==n,'panel')
    model=(patch/'slot_write.json').read_bytes()
    need(sha(model)==lock,'weights')
    meta=json.loads(model)
    checkpoint=patch/'slot_heads.npz'
    need(sha(checkpoint.read_bytes())==meta['sha256'],'bytes')
    base=(storage/'mass_store.json').read_bytes()
    need(sha(base)==LOCK,'parent')
    codesets={};compare={}
    A,C,P,spans=bank(X,'hcsn',storage/'intent_1B.npz')
    labels={'base':P.argmax(1)}
    tracks={'hcsn':spans}
    lex=Extension()
    with np.load(checkpoint,allow_pickle=False)as f:
        for size in ('0.1B','0.5B','1B'):
            entry=json.loads(base)['models'][size]
            filename=storage/entry['file']
            need(sha(filename.read_bytes())==entry['sha256'],'address')
            with np.load(filename,allow_pickle=False)as old:
                candidate=old['selected']
            need(np.array_equal(f['prior_'+size],candidate[ROWS]),'parent')
            H,_=source(bank_dir,size,lex.M)
            before=digest(candidate)
            for key in CHOICES:
                block=meta['arms'][size][key]
                candidate[ROWS]=f[key+'_'+size]
                need(digest(candidate)==block['weights'],'writer')
                current=codes(H,candidate)
                need(digest(current)==block['code'],'readout')
                need(np.array_equal(current,codesets.setdefault(key,current)),'distinct size')
                need(np.array_equal(current[:199],C[:199]),'changed conventional code')
                pred=np.argmax(A@current.astype('i4'),1)
                need(np.array_equal(pred,labels.setdefault(key,pred)),'class')
                if key=='both':
                    yhat=[]
                    for i in range(0,len(A),256):
                        hidden=A[i:i+256]@H
                        yhat.extend(np.argmax(hidden@candidate.astype(float).T,1))
                    compare[size]=int((np.asarray(yhat)!=pred).sum())
                    labels['dense_'+size]=np.array(yhat)
                candidate[ROWS]=f['prior_'+size]
                need(digest(candidate)==before,'undo')
    for arm in ('simple','chart','ewma','reset'):
        B,_,_,v=bank(X,arm,storage/'intent_1B.npz')
        tracks[arm]=v
        labels[arm]=np.argmax(B@codesets['both'].astype('i4'),1)
    need(all(len(v)==2*n for v in labels.values()),'n')
    rc=dump(d,'routes.json',{k:v.tolist()for k,v in labels.items()})
    sc=dump(d,'terms.json',tracks)
    save(d,'slot_seal.json',dict(part=part,source=sha((src/'slot_source.json').read_bytes()),input=sha((src/'utterances.json').read_bytes()),lock=lock,
        routes=rc,terms=sc,n=len(X),dense_changes=compare,
        arms={k:sha(v.astype('u1').tobytes())for k,v in labels.items()}))
