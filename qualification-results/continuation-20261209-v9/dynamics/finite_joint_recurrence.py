"""One predeclared readout gain, actual archived head and 36 original evaluations."""
import ast,hashlib,io,json,os,resource,struct,sys,tarfile,time,traceback
from fractions import Fraction as F
from pathlib import Path
import numpy as np
BASE=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
CJ=BASE/'native_same_cut_conditional_jacobian_v1'; R=CJ/'results'
OUT=BASE/'native_finite_joint_recurrence_readout_root_v1'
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

def main():
    t=time.perf_counter_ns();cpu=time.process_time_ns();rows=[];headcost={};cur={};rawout={}
    OUT.mkdir(mode=0o700);save(OUT/'driver.py',Path(__file__).read_bytes());save(OUT/'PROTOCOL.md',Path(sys.argv[1]).read_bytes())
    try:
        plans=json.loads(body(BASE/'native_single_axis_coupled_plan_root_v1/PLAN.json','0000c6a29b25cc7b282037b879f108d8f07fa2113a4776925416fb9472126061'))
        gainroot=BASE/'native_same_cut_actual_fourth_readout_gain_root_v1'
        gain=json.loads(body(gainroot/'RESULT.json','54caad25080cc0ee6a7a0ecf3080ffad0d5f4d3d27eba7bb2fc7234d3cfec7a1'))
        src=BASE/'native_recurrence_epoch_full64_fd_v1';binding=json.loads(Path(sys.argv[2]).read_bytes());ix=json.loads(body(src/'ARCHIVE-INDEX.json',binding['index']))['files']
        old=json.loads(body(src/'results/RESULT.json',binding['result']));assert old['all_216_trajectories_completed'] and old['new_forward_states']==216 and len(old['rows'])==12
        rootexec=json.loads(body(src/'EXECUTION.json',binding['execution']));assert rootexec['status']=='COMPLETE' and rootexec['child_started'] and rootexec['child_returncode']==0 and rootexec['archives']['archive_index']['sha256']==binding['index']
        save(OUT/'PHYSICAL-SOURCE-BINDING.json',enc(binding))
        # Execute the unmodified original function bodies and constants; no head refit.
        fr=body(FUN,PINS['function']);T=ast.parse(fr,filename=str(FUN));terms=[v for v in T.body if (isinstance(v,ast.FunctionDef) and v.name in ('evaluate','empty_head_cost')) or (isinstance(v,ast.Assign) and any(isinstance(q,ast.Tuple) and [getattr(i,'id','') for i in q.elts]==['RIDGE','MESH'] for q in v.targets))]
        assert len(terms)==3;ns={'np':np,'time':time};exec(compile(ast.Module(body=terms,type_ignores=[]),str(FUN),'exec'),ns);headcost=ns['empty_head_cost']();C=np.array([1.,1.,-1.,-1.]);drows=[q for q in plans['rows'] if q['axis'] in ('self','cross')];assert len(drows)==24
        for idx,rec in enumerate(drows):
            i=idx//2;g=gain['rows'][i];point=g['point'];axis=rec['axis'];case=point+'__axis-'+axis;assert rec['point']==point==old['rows'][i]['point']
            if rec['decision']!='ELIGIBLE':
                rows.append({'point':point,'axis':axis,'decision':rec['decision'],'actual_evaluations':0});continue
            cur={'point':point,'phase':'artifact and physical state binding'};rawout={}
            spec=g['originals'];z=io.BytesIO(body(gainroot/spec['file'],spec['sha256'],spec['bytes']))
            with np.load(z,allow_pickle=False) as arc:
                a={k:arc[k] for k in ('center__W','original_target','original_units','original_scale','original_Q','center__normalized_prediction','center__mesh_delta','center__objective_components','center_six')}
            W,Y,U,S,Q=[a[k] for k in ('center__W','original_target','original_units','original_scale','original_Q')];assert sha(W.tobytes()) and exact(a['center_six'],six(g['original_metrics']['center']))
            tag=rec['endpoint'];dy,common,contrast=[float(F(v)) for v in rec['exact_parameter_deltas']]
            desired=2**-11 if tag=='plus_half' else -2**-11;assert word(dy)==word(desired) and max(abs(common+contrast),abs(common-contrast))<=1/64
            full=axis+'_'+tag;stage=f'p{i:02d}-head-'+full
            key='results/'+stage+'/RECORD.json';ss=ix[key];rr=json.loads(body(src/key,ss['sha256'],ss['bytes']));rr0=rr['record'];pin=rr0['head_pin']
            assert rr['stage']==stage and rr['complete_archive_roundtrip'] and rr0['parameter_label']==full and pin['point']==point and pin['head_sha256']==g['head_identity'] and pin['frozen_W_S_U_Q']
            assert [(v['label'],v['mesh'],v['tick']) for v in rr0['pair']]==[(full,0,104),(full,1,208)]
            for n,v in [('weights',W),('scale',S),('units',U)]:assert pin['head_descriptors'][n]['sha256']==sha(v.tobytes())
            assert pin['Q_descriptor']['sha256']==sha(Q.tobytes())
            ts=ix['results/'+stage+'/ORIGINALS.tar.gz'];assert ts==rr['archive'];tb=body(src/('results/'+stage+'/ORIGINALS.tar.gz'),ts['sha256'],ts['bytes'])
            ds=[v for v in rr['occurrences'] if v['name']=='paired_full_feature'];assert len(ds)==1;d=ds[0]
            with tarfile.open(fileobj=io.BytesIO(tb),mode='r:gz') as tar:
                ms=[m for m in tar.getmembers() if m.name==d['member']];assert len(ms)==1 and ms[0].isfile() and ms[0].size==d['bytes'];b=tar.extractfile(ms[0]).read()
            assert sha(b)==d['sha256'];features=np.load(io.BytesIO(b),allow_pickle=False);assert features.shape==(2,64,4,226) and features.dtype.str==d['dtype']=='<f8' and sha(features.tobytes())==d['raw_sha256'] and np.isfinite(features).all()
            cost['stage_records']+=1;cost['tars_read']+=1;cost['stage_archive_bytes']+=len(tb)
            refs=[{'stage':stage,'stage_record':ss,'archive':ts,'feature':d,'paired_origins':rr0['pair'],'head_pin':pin,'actual_labeled_parameter':full,'FD_half_six_words':old['rows'][i]['six_fd_words_le'][axis]['half']}]
            basew={'scale':S,'weights':W,'units':U}
            delta=common+contrast*C;Wt=W*(1+delta);rawout.update(paired_actual_feature=features,original_w=W,changed_w=Wt,original_s=S,original_u=U,original_q=Q,original_target=Y,applied_gain=delta)
            # Charge unchanged-head baseline on exactly the same actual physical state separately from the coupled evaluation.
            outputs={};metrics={}
            for lab,w in [('state_only',W),('coupled',Wt)]:
                cur['phase']='actual '+lab;ca={};outputs[lab]=ca
                try:metrics[lab]=ns['evaluate'](features,Y,dict(basew,weights=w),Q,ca,headcost)
                finally:rawout.update({lab+'__'+n:v for n,v in ca.items()})
            assert metrics['state_only']==rr0['metrics'],'independent reproduction of genuine R endpoint eight original metrics'
            so,co=six(metrics['state_only']),six(metrics['coupled']);ce=a['center_six'];from_center=co-ce;from_state=co-so
            P=a['center__normalized_prediction'];D=a['center__mesh_delta']
            pureq=float(np.sum((P*delta)**2)/512+1e-4*np.sum((W*delta)**2)+10*np.sum((D*delta)**2)/256)
            predicted=rec['predicted_linear_changes'][0]+pureq
            rawout.update(center_six=ce,state_only_six=so,coupled_six=co,coupled_minus_center=from_center,coupled_minus_state=from_state)
            cur['phase']='seal';ar=archive(OUT/(case+'.npz'),rawout)
            r={'point':point,'axis':axis,'eligibility':rec['decision'],'applied_role':'existing two output families, no new latent state','actual_parameter_delta':dy,'actual_common_contrast':[common,contrast],'changed_gain_by_family':[float(delta[0]),float(delta[2])],
                'references':refs,'metrics':metrics,'center_baseline':g['original_metrics']['center'],'center_six':ce.tolist(),'state_only_six':so.tolist(),'coupled_six':co.tolist(),'coupled_minus_center':from_center.tolist(),'coupled_minus_state_only':from_state.tolist(),
                'head_quadratic_J_prediction':pureq,'linear_plus_pure_head_quadratic_J_prediction':predicted,'actual_minus_predicted_J':float(from_center[0]-predicted),
                'coupled_all_six_strict_vs_center':bool(np.all(from_center<0)),'coupled_mixed_vs_center':bool(from_center[0]<0 and np.all(from_center[1:]<=0)),
                'state_only_mixed_vs_center':bool(so[0]<ce[0] and np.all(so[1:]<=ce[1:])),
                'coupled_vs_center_failed_rows':[n for n,v in zip(NAMES,from_center,strict=True) if v>=0],'actual_evaluations':2,'originals':ar}
            save(OUT/(case+'.json'),enc(r));rows.append(r);rawout={}
        assert headcost['evaluations']==headcost['predict_matmuls']==24 and headcost['evaluation_target_positions']==49152 and headcost['fit_attempts']==0 and len(rows)==24
        report={'schema':'hepta.fixed-analytic-plan-real-recurrence-endpoint-real-head.v1','physical_FD_gate':old['status'],'rows':rows,'head_cost':headcost,'cost':cost,'evidence_scope':'actual 12 eligible finite programs in 24 preregistered recurrence-axis pairs; 12 ineligible kept','new_physical_trajectories':0,'old_physical_cost_reference':'native_recurrence_epoch_full64_fd_v1 actual 216 trajectories counted separately','calibration_or_new_tasks':False,'adoption':False,'universal_direction':False,'wall_before_output_ns':time.perf_counter_ns()-t,'cpu_before_output_ns':time.process_time_ns()-cpu,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        b=enc(report);save(OUT/'RESULT.json',b);print(json.dumps({'sha256':sha(b),'bytes':len(b),'head_cost':headcost,'wall_ns':time.perf_counter_ns()-t,'cpu_ns':time.process_time_ns()-cpu,'tested':[[v['point'],v['axis'],v['coupled_minus_center'],v['coupled_mixed_vs_center'],v['state_only_mixed_vs_center']] for v in rows if v.get('actual_evaluations')]}))
    except BaseException as e:
        d={'error':repr(e),'traceback':traceback.format_exc(),'where':cur,'cost':cost,'head_cost':headcost,'rows':rows,'wall_ns':time.perf_counter_ns()-t,'cpu_ns':time.process_time_ns()-cpu}
        if rawout:
            try:d['partial']=archive(OUT/'partial.npz',rawout)
            except BaseException as se:d['partial_error']=repr(se)
        save(OUT/'FAILURE.json',enc(d));print(json.dumps({'where':cur,'error':repr(e),'traceback':d['traceback']}));raise
if __name__=='__main__':main()
