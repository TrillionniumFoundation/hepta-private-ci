"""Read-only examination of the published 257-coordinate edit; no forward."""
from pathlib import Path
import ast,hashlib,json,os,resource,sys,time
ROOT=Path('/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467')
def main():
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    sys.dont_write_bytecode=True;os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
    import numpy as np
    sys.path.insert(0,str(ROOT/'assets_stage_v1/assets/source'))
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    raw=(ROOT/'cpu_epoch_v2/drivers/same257_lr0.py').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='722437414dca6080cae0cc727bf6966d141be4b361c770e4a2ec97d31994e13c'
    t=ast.parse(raw);v={n.targets[0].id:ast.literal_eval(n.value) for n in t.body[:3]};patch=v['WSP_PATCH']
    with np.load(ROOT/'assets_stage_v1/assets/downloads/hf/weights/instances/ncc5c260f/model.npz',allow_pickle=False) as z:base={k:z[k] for k in z.files}
    assert params_sha256(base)==patch['base_params_sha256']
    child={k:a.copy() for k,a in base.items()};changes=[]
    for item in patch['changed_tensors']:
        flat=child[item['name']].reshape(-1);ix=item['indices']
        assert flat[ix].astype('<f4').tobytes().hex()==item['before_hex']
        flat[ix]=np.frombuffer(bytes.fromhex(item['after_hex']),dtype='<f4')
        changes.append({'tensor':item['name'],'shape':list(base[item['name']].shape),'coordinates':len(ix),'first':min(ix),'last':max(ix)})
    assert params_sha256(child)=='6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
    def relation(matrix,target):
        matrix=np.asarray(matrix,dtype=np.float64);target=np.asarray(target,dtype=np.float64)
        coeff,_,rank,_=np.linalg.lstsq(matrix.T,target,rcond=None);rows=[]
        for i,row in enumerate(matrix):
            scale=float(np.dot(row,target)/np.dot(row,row))
            rows.append({'index':i,'l2':float(np.linalg.norm(row-target)),'optimal_scalar':scale,'scaled_residual_l2':float(np.linalg.norm(scale*row-target)),
                         'cosine':float(np.dot(row,target)/(np.linalg.norm(row)*np.linalg.norm(target))),
                         'F32_exact_copy':bool(np.array_equal(row.astype(np.float32).view(np.uint32),target.astype(np.float32).view(np.uint32)))})
        return {'nearest_rows':sorted(rows,key=lambda x:x['l2'])[:6],'row_span_rank':int(rank),'span_coefficients':coeff.tolist(),
                'span_residual_l2':float(np.linalg.norm(matrix.T@coeff-target)),'target_l2':float(np.linalg.norm(target))}
    eb=base['tok_emb.weight'];hw=base['head.weight'];hb=base['head.bias']
    r={'completed':True,'parent_sha256':params_sha256(base),'child_sha256':params_sha256(child),
       'parameter_count':sum(a.size for a in base.values()),'changed':changes,
       'unchanged_tensors':[k for k in base if np.array_equal(base[k].view(np.uint32),child[k].view(np.uint32))],
       'token_ID':dict(getattr(S,'TOKEN_ID',{})),'action_ID':dict(getattr(S,'ACTION_ID',{})),
       'embedding_row7':relation(eb,child['tok_emb.weight'][7]),
       'head_row3_with_bias':relation(np.c_[hw,hb],np.r_[child['head.weight'][3],child['head.bias'][3]]),
       'head_bias_before':float(hb[3]),'head_bias_after':float(child['head.bias'][3]),
       'new_model_forwards':0,'new_gradient_steps':0,'new_test_queries':0,'new_weight_candidates':0,
       'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start}
    p=ROOT/'parameter_mechanism_v2';p.mkdir(exist_ok=False)
    (p/'RESULT.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print(json.dumps(r))
if __name__=='__main__':main()
