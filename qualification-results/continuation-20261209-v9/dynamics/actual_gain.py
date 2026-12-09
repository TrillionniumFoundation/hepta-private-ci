"""One predeclared readout gain, actual archived head and 36 original evaluations."""
import ast,hashlib,io,json,os,resource,struct,sys,tarfile,time,traceback
from fractions import Fraction as F
from pathlib import Path
import numpy as np
BASE=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
CJ=BASE/'native_same_cut_conditional_jacobian_v1'; R=CJ/'results'
OUT=BASE/'native_same_cut_actual_fourth_readout_gain_root_v1'
FUN=CJ/'source/original/qualification/hcsn_continuation_20261207/clock_sensitivity/native_kinetics_v1/kinetic_readout.py'
PINS={'result':'cfae7476e026b4b5614e93d9088a901657791116ca73500b5173c7f55bccc844','function':'0e999ca1c132cadc894ed7b7146df207bac594da82d8c8620f429c5c5ceecdc2','circuit':'8bf487d27346cb50022150ee5766cdf3cfed8c3ad9ff43d95e1133b85b1c13a8'}
NAMES=['J','risk_0_0','risk_0_1','risk_1_0','risk_1_1','mesh'];H=2**-10
cost=dict(source_bytes=0,stage_archive_bytes=0,stage_records=0,tars_read=0,npy_read=0,npy_file_bytes=0,npy_raw_bytes=0,stage_npz=0,stage_npz_bytes=0,stage_output_arrays=0,stage_output_raw_bytes=0,matched_center_head_arrays=0,matched_center_array_bytes=0,changed_weight_multiplications=0,analytic_cohort_rows=0,analytic_output_positions=0,dual_vertex_products=0,center_reproductions=0)
def sha(b):return hashlib.sha256(b).hexdigest()
def body(path,pin,size=None):
    raw=path.read_bytes();cost['source_bytes']+=len(raw);assert sha(raw)==pin and (size is None or len(raw)==size),str(path);return raw
def enc(x):return (json.dumps(x,allow_nan=False,indent=2,sort_keys=True)+'\n').encode()
def save(p,b):
    with p.open('xb') as f:assert f.write(b)==len(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
def exact(a,b):return a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
def word(v):return struct.pack('<d',float(v)).hex()
def six(a):return np.asarray([a['J'],*np.asarray(a['risk_view_family']).flat,a['mesh']],dtype='<f8')
def read_stage(s,names):
    rec=s['record'];d=json.loads(body(R/rec['path'],rec['sha256'],rec['bytes']));cost['stage_records']+=1
    t=d['archive'];raw=body(R/t['path'],t['sha256'],t['bytes']);cost['tars_read']+=1;cost['stage_archive_bytes']+=len(raw)
    desc={x['name']:x for x in d['captures']};assert len(desc)==len(d['captures']) and set(names)<=set(desc)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tar:
        ms=tar.getmembers();by={m.name:m for m in ms};assert len(ms)==len(by)
        out={}
        for n in names:
            item=desc[n];m=by[item['member']];assert m.isfile() and not m.issym() and m.size==item['bytes'] and item['kind']=='original_array'
            data=tar.extractfile(m).read();assert sha(data)==item['sha256']
            a=np.load(io.BytesIO(data),allow_pickle=False);ab=a.tobytes(order='C');assert a.dtype.str==item['dtype'] and list(a.shape)==item['shape'] and len(ab)==item['raw_bytes'] and sha(ab)==item['raw_sha256']
            assert np.isfinite(a).all();cost['npy_read']+=1;cost['npy_file_bytes']+=len(data);cost['npy_raw_bytes']+=len(ab);a.setflags(write=False);out[n]=a
    return d,out
def archive(path,vals):
    f=io.BytesIO();np.savez_compressed(f,**vals);b=f.getvalue();save(path,b)
    with np.load(io.BytesIO(b),allow_pickle=False) as z:
        assert set(z.files)==set(vals) and all(exact(vals[k],z[k]) for k in vals)
    cost['stage_npz']+=1;cost['stage_npz_bytes']+=len(b);cost['stage_output_arrays']+=len(vals);cost['stage_output_raw_bytes']+=sum(a.nbytes for a in vals.values())
    return {'file':path.name,'sha256':sha(b),'bytes':len(b),'arrays':len(vals)}
def analytic(center,Y,U,Q):
    P=center['normalized_prediction'];V=center['prediction'];E=center['objective_residual'];D=center['mesh_delta']
    # Weight-square term changes: original ridge is from the actual center.
    rdata=2*float(np.sum(E*P)/512);a2data=float(np.sum(P*P)/512)
    ridge=float(center['objective_components'][1]);mesh=float(center['objective_components'][2])
    fu=((V-Y)/Q).reshape(2,64,4,2,2);gu=(V/Q).reshape(2,64,4,2,2)
    rr=2*np.mean(fu*gu,axis=(1,2,4));r2=np.mean(gu*gu,axis=(1,2,4))
    a1=np.array([rdata+2*ridge+2*mesh,*rr.flat,2*mesh]);a2=np.array([a2data+ridge+mesh,*r2.flat,mesh])
    assert np.isfinite(a1).all() and np.isfinite(a2).all() and min(a2)>=0
    return a1,a2,{'data':rdata,'ridge':2*ridge,'mesh':2*mesh,'J':float(a1[0])}
def ff(x):return F.from_float(float(x))
def screen(vs,columns):
    verdict={}
    for k,h in columns.items():
        ps=[sum(F(y)*ff(u) for y,u in zip(v['weights'],h,strict=True)) for v in vs]
        cost['dual_vertex_products']+=len(vs)
        signs={}
        for s in (-1,1):
            z=[s*p for p in ps]
            signs[str(s)]={'all_strict':all(t<0 for t in z),'objective_strict_rest_weak':all(t<0 if F(v['weights'][0])>0 else t<=0 for t,v in zip(z,vs,strict=True))}
        verdict[k]={'y_dot_h_exact':list(map(str,ps)),'y_dot_h_approx':list(map(float,ps)),'by_gain_sign':signs}
    return verdict
def main():
    wall=time.perf_counter_ns();cpu=time.process_time_ns();out=[];headcost={};cur={};inter={}
    OUT.mkdir(mode=0o700);save(OUT/'driver.py',Path(__file__).read_bytes());save(OUT/'PROTOCOL.md',Path(sys.argv[1]).read_bytes())
    try:
        prior=json.loads(body(R/'RESULT.json',PINS['result']));cir=json.loads(body(BASE/'native_same_cut_circuit_and_escape_depth_root_v1/CIRCUITS.json',PINS['circuit']))
        fr=body(FUN,PINS['function']);T=ast.parse(fr,filename=str(FUN));terms=[v for v in T.body if (isinstance(v,ast.FunctionDef) and v.name in ('evaluate','empty_head_cost')) or (isinstance(v,ast.Assign) and any(isinstance(q,ast.Tuple) and [getattr(i,'id','') for i in q.elts]==['RIDGE','MESH'] for q in v.targets))]
        assert len(terms)==3;ns={'np':np,'time':time};exec(compile(ast.Module(body=terms,type_ignores=[]),str(FUN),'exec'),ns);assert ns['MESH']==10 and ns['RIDGE']==1e-4
        headcost=ns['empty_head_cost']();head=ns['evaluate']
        stages={s['label']:s for s in prior['stages']};train=stages['002-original-train']
        tkeys=['original_train__old_selected__'+s+'__target_10' for s in ('930823','930827')]
        _,Tg=read_stage(train,tkeys)
        for i,(old,dual) in enumerate(zip(prior['rows'],cir['rows'],strict=True)):
            id=old['point'];cur={'point':id,'phase':'input join','point_ordinal':i};inter={};assert id==dual['point'] and old['contraction']['jacobian_fp64_le']==dual['input_words'] and old['driver_actual_same_cut_frame_head_join_passed'] is True
            nms=['prediction','normalized_prediction','objective_residual','mesh_delta','protected_risk','physical_risk','objective_components','objective_total']
            wkeys=['weights','scale','units','original_output_scale'];sn=stages[f'{3+i*4:03d}-{id}-inputs'];cd=old['contraction_stage']
            inp,arr=read_stage(sn,['original_head__'+n for n in wkeys]+['original_gate__sham__'+n for n in nms])
            con,fa=read_stage(cd,['paired_original_feature']);pt=inp['record']['point'];pin=inp['record']['fixed_head_pin'];assert pt['id']==id and pin==con['record']['same_cut_pair']['fixed_head_pin'] and con['record']['same_cut_pair']['full64_same_cut_frame_head_join_passed']
            ow={n:arr['original_head__'+n] for n in wkeys}
            for n in wkeys:
                d=pin['Q_descriptor'] if n=='original_output_scale' else pin['head_descriptors'][n]
                a=ow[n];assert sha(a.tobytes())==d['sha256'] and a.dtype.str==d['dtype'] and list(a.shape)==d['shape']
            X=fa['paired_original_feature'];Y=Tg['original_train__'+pt['target_key']];W=ow['weights'];U=ow['units'];Q=ow['original_output_scale']
            assert X.shape==(2,64,4,226) and W.shape==(226,4) and Y.shape==(64,4,4) and np.all(ow['scale']>0) and np.all(U>0) and np.all(Q>0)
            metrics={};caps={};inter.update(original_feature=X,original_target=Y,original_scale=ow['scale'],original_units=U,original_Q=Q)
            for n,a in [('center',0.0),('plus',H),('minus',-H)]:
                cur['phase']='original evaluate '+n
                wn=W if n=='center' else W*(1.0+a)
                if n!='center':cost['changed_weight_multiplications']+=W.size
                hh=dict(ow,weights=wn);capture={};caps[n]=capture;inter[n+'__W']=wn
                try:metrics[n]=head(X,Y,hh,Q,capture,headcost)
                finally:inter.update({n+'__'+k:v for k,v in capture.items()})
                if n=='center':
                    assert metrics[n]==old['fixed_head_metrics']==pt['baseline'] and set(capture)==set(nms)
                    for k,v in capture.items():
                        assert exact(v,arr['original_gate__sham__'+k]),k;cost['matched_center_head_arrays']+=1;cost['matched_center_array_bytes']+=v.nbytes
                    cost['center_reproductions']+=1
            cur['phase']='fixed fourth column and exact old-dual joining';z,p,m=[six(metrics[k]) for k in ('center','plus','minus')]
            t,b,comps=analytic(caps['center'],Y,U,Q);central=(p-m)/(2*H)
            # Actual parameterized code endpoints versus a center-based real quadratic; disclose floating roundoff.
            residplus=p-(z+H*t+H*H*b);residminus=m-(z-H*t+H*H*b)
            inter.update(analytic=t,quadratic_coefficient=b,center_six=z,plus_six=p,minus_six=m,central=central,one_sided_plus=(p-z)/H,one_sided_minus=(z-m)/H,plus_polynomial_residual=residplus,minus_polynomial_residual=residminus)
            s=screen(dual['vertices'],{'analytic':t,'central':central});cost['analytic_cohort_rows']+=1;cost['analytic_output_positions']+=Y.size*2
            ar=archive(OUT/(id+'.npz'),inter);cur['phase']='sealed point response'
            row={'point':id,'input_stage':sn['record'],'feature_stage':cd['record'],'head_identity':pin['head_sha256'],'target':pt['target_key'],'original_metrics':metrics,'source_words':dual['input_words'],'rows':NAMES,'gain':H,'analytic_words':list(map(word,t)),'central_words':list(map(word,central)),
                 'analytic':t.tolist(),'central':central.tolist(),'quadratic_coefficients':b.tolist(),'analytic_components':comps,'centered_fd_max_abs_error':float(max(abs(t-central))),'endpoint_polynomial_max_abs_error':float(max(max(abs(residplus)),max(abs(residminus)))),'actual_pure_gain_mixed_improvement':{k:bool(v[0]<z[0] and np.all(v[1:]<=z[1:])) for k,v in [('plus',p),('minus',m)]},'vertices':len(dual['vertices']),'projected_duals':s,'originals':ar}
            save(OUT/(id+'.json'),enc(row));out.append(row);inter={}
        assert len(out)==12 and headcost['evaluations']==headcost['predict_matmuls']==36 and headcost['evaluation_target_positions']==73728 and cost['matched_center_head_arrays']==96 and headcost['fit_attempts']==0
        result={'schema':'hepta.readout-gain-single-coordinate-diagnostic.v1','originals':PINS,'protocol_sha256':sha((OUT/'PROTOCOL.md').read_bytes()),'driver_sha256':sha((OUT/'driver.py').read_bytes()),'rows':out,'head_cost':headcost,'cost':cost,
                'new_physical_trajectories':0,'evaluation_source':'two untouched AST function definitions and original constants from pinned kinetic_readout.py; actual numpy execution','numpy':np.__version__,'python':sys.version,'new_task_samples':0,'adoption':False,'authority':'UNANCHORED','wall_before_output_ns':time.perf_counter_ns()-wall,'cpu_before_output_ns':time.process_time_ns()-cpu,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        rb=enc(result);save(OUT/'RESULT.json',rb);print(json.dumps({'sha256':sha(rb),'bytes':len(rb),'cost':cost,'original_head_cost':headcost,'wall_ns':time.perf_counter_ns()-wall,'cpu_ns':time.process_time_ns()-cpu,'rows':[[v['point'],v['analytic_components']['J'],v['centered_fd_max_abs_error'],v['vertices'],v['projected_duals']['analytic']['by_gain_sign'],v['actual_pure_gain_mixed_improvement']] for v in out]}),flush=True)
    except BaseException as e:
        fail={'status':'ACTUAL_FAILURE','event':cur,'cost':cost,'head_cost':headcost,'completed':[v['point'] for v in out],'error':repr(e),'traceback':traceback.format_exc(),'archive_failure':None,'wall_ns':time.perf_counter_ns()-wall,'cpu_ns':time.process_time_ns()-cpu,'adoption':False}
        if inter:
            try:fail['partial_raw']=archive(OUT/'partial.npz',inter)
            except BaseException as x:fail['archive_failure']=repr(x)
        save(OUT/'FAILURE.json',enc(fail));print(json.dumps(fail),flush=True);raise
if __name__=='__main__':main()
