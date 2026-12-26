"""Pinned local public inputs, common F32 repair capture; no fitting/test IO."""
import ast
import hashlib
import json
from pathlib import Path
import struct
import time
import numpy as np
from execution_io import dump,save_array,sha
BASE=Path(__file__).resolve().parent

def identity(state):
    h=hashlib.sha256()
    for name in sorted(state):
        t=state[name].detach().cpu().contiguous();h.update(name.encode()+b'\0')
        h.update(str(t.dtype).encode()+b'\0');h.update(json.dumps(list(t.shape)).encode()+b'\0');h.update(t.numpy().tobytes())
    return h.hexdigest()

def load_train_only(root,dataset,assets):
    values=[];pins=[]
    for name,magic,header in [('train-images-idx3-ubyte',2051,16),('train-labels-idx1-ubyte',2049,8)]:
        raw=(root/'data'/dataset/name).read_bytes()
        assert sha(raw)==assets['data'][dataset][name]['sha256']
        assert struct.unpack('>II',raw[:8])==(magic,60000)
        if header==16:assert struct.unpack('>II',raw[8:16])==(28,28) and len(raw)==16+60000*784
        else:assert len(raw)==8+60000
        a=np.frombuffer(raw,dtype=np.uint8,offset=header)
        values.append(a.reshape(60000,28,28) if header==16 else a)
        pins.append({'name':name,'SHA256':sha(raw),'bytes':len(raw)})
    return values,pins

def prepare(case_id,root,out):
    import torch
    begin=time.process_time();wall=time.perf_counter();assert torch.get_num_threads()==1
    assets=json.loads((BASE/'reused/ASSET_SPEC.json').read_text())
    case=next(x for x in assets['cases'] if x['id']==case_id)
    structural=json.loads((BASE/'reused/PUBLIC_CHECKPOINT_STRUCTURAL_AUDIT.json').read_text())
    expected=next(x for x in structural['cases'] if x['id']==case_id)
    path=BASE/'reused/original/train_small_models.py'
    pin=next(x for x in assets['sources'] if x['path']=='train_small_models.py')
    assert sha(path.read_bytes())==pin['sha256']
    cls=[x for x in ast.parse(path.read_text()).body if isinstance(x,ast.ClassDef) and x.name=='MLP32'];assert len(cls)==1
    namespace={'nn':torch.nn};exec(compile(ast.Module(body=cls,type_ignores=[]),str(path),'exec'),namespace)
    cp=root/'original'/case['path'];assert sha(cp.read_bytes())==case['sha256']
    state=torch.load(cp,map_location='cpu',weights_only=True)
    assert set(state)=={'features.1.weight','features.1.bias','classifier.weight','classifier.bias'}
    assert all(v.dtype==torch.float32 and bool(v.isfinite().all()) for v in state.values())
    sid=identity(state);assert sid==expected['tensor_identity_for_Torch_crosscheck']
    split=BASE/'reused'/assets['split_files'][case['dataset']]
    ids=np.array(json.loads(split.read_text())['repair_indices'],dtype=np.int64)
    assert len(ids)==len(set(ids.tolist()))==200
    (images,labels),pins=load_train_only(root,case['dataset'],assets)
    y=np.array(labels[ids],dtype=np.int64,copy=True);assert np.bincount(y,minlength=10).tolist()==[20]*10
    x=torch.from_numpy(np.array(images[ids],copy=True)).float().unsqueeze(1).div_(255)
    model=namespace['MLP32']().cpu().eval();model.load_state_dict(state,strict=True)
    with torch.no_grad():
        h=model.features(x);z=model(x);head=torch.nn.functional.linear(h,state['classifier.weight'],state['classifier.bias'])
    assert z.numpy().tobytes()==head.numpy().tobytes() and identity(model.state_dict())==sid
    H=h.numpy().copy();Z=z.numpy().copy();assert H.shape==(200,32) and Z.shape==(200,10)
    recalls=[float((Z.argmax(1)[y==c]==c).mean()) for c in range(10)];row=min(range(10),key=recalls.__getitem__)
    other=Z.astype(np.float64);other[np.arange(200),y]=-np.inf;T=np.zeros((200,10),dtype=np.float64)
    T[np.arange(200),y]=np.maximum(0.,other.max(1)+3.-Z[np.arange(200),y].astype(np.float64))
    out.mkdir(parents=True,exist_ok=False)
    bank=out/'COMMON_REPAIR_INPUTS.npz'
    banksha=save_array(bank,H=H,T=T,source_logits=Z,source_weight=state['classifier.weight'].numpy(),source_bias=state['classifier.bias'].numpy(),repair_labels=y)
    receipt={'case':case_id,'checkpoint_SHA256':case['sha256'],'source_tensor_identity':sid,'diagnosed_row':row,
             'repair_source_recall':recalls,'common_bank_sha256':banksha,'H_F32_SHA256':sha(H.tobytes()),'T_F64_SHA256':sha(T.tobytes()),
             'split_SHA256':sha(split.read_bytes()),'inputs':pins,'author_class_source_SHA256':pin['sha256'],
             'class_AST_SHA256_runtime_format':sha(ast.dump(cls[0],include_attributes=False).encode()),
             'source_unchanged':True,'full_model_feature_noop_bitwise':True,'full_model_calls':1,'feature_extractor_calls':1,'head_noop_calls':1,
             'real_updates':0,'validation_evaluations':0,'test_access':False,'CPU_seconds':time.process_time()-begin,'wall_seconds':time.perf_counter()-wall,
             'torch':torch.__version__,'Torch_threads':torch.get_num_threads()}
    dump(out/'COMMON_INPUT_RECEIPT.json',receipt);return receipt
