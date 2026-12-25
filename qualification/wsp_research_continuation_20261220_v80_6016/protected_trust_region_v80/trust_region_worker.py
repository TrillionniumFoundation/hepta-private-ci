"""Fixed protected-response comparison using saved Pocket4 data only."""
import hashlib,json,math,struct,time
from fractions import Fraction as Q
from pathlib import Path
from candidate_worker import integer_rows
from modular_cloud_binding import factors

CAPS={'svd_calls':2,'solve_calls':1,'numpy_matmul_calls':80,
'numpy_matmul_scalar_product_terms':500000000,'bisection_steps':80,
'projected_gradient_steps':2000,'exact_integer_product_terms':77184}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def experiment(np,original,save,event,budget,q):
    counts={k:0 for k in CAPS}; returns={k:0 for k in CAPS}; clocks={}
    def now(): return time.process_time(),time.monotonic()
    started=now()
    def clock(name,t):
        clocks[name]={'CPU_seconds':time.process_time()-t[0],'wall_seconds':time.monotonic()-t[1]}
    def begin(k,n=1):
        budget();require(counts[k]+n<=CAPS[k],'operation_cap:'+k);counts[k]+=n
    def done(k,n=1): returns[k]+=n
    def mm(label,a,b):
        require(a.ndim==b.ndim==2 and a.shape[1]==b.shape[0],'matmul_shape')
        n=int(a.shape[0]*a.shape[1]*b.shape[1])
        begin('numpy_matmul_calls');begin('numpy_matmul_scalar_product_terms',n)
        event('MATMUL_BEGIN',{'label':label,'shapes':[list(a.shape),list(b.shape)],'terms':n})
        v=a@b;require(bool(np.isfinite(v).all()),'finite_matmul')
        done('numpy_matmul_calls');done('numpy_matmul_scalar_product_terms',n);return v
    def arr(name,a):
        require(bool(np.isfinite(a).all()),'finite_saved_array')
        dtype='<f4' if a.dtype.itemsize==4 else '<f8'
        save(name,np.ascontiguousarray(a,dtype=dtype).tobytes(),{'shape':list(a.shape),'dtype':dtype})
    def rat(x): return {'numerator':str(x.numerator),'denominator':str(x.denominator),'display':float(x)}
    def frac(x): return Q(int(x['numerator']),int(x['denominator']))
    def svd(label,a,n):
        begin('svd_calls');event('SVD_BEGIN',{'label':label,'shape':list(a.shape),'truncation':False},sync=True)
        u,s,vt=np.linalg.svd(a,full_matrices=False)
        require(u.shape==(768,n) and s.shape==(n,) and vt.shape==(n,n),'fixed_SVD_shapes')
        require(bool(np.isfinite(u).all() and np.isfinite(s).all() and np.isfinite(vt).all() and (s>0).all()),'finite_full_positive_spectrum')
        done('svd_calls')
        for suffix,value in [('U',u),('S',s),('VT',vt)]:arr(label+'_'+suffix+'.f64le',value)
        err=mm(label+'_RECONSTRUCT',u*s,vt)-a
        ou=mm(label+'_U_ORTH',u.T,u)-np.eye(n);ov=mm(label+'_V_ORTH',vt,vt.T)-np.eye(n)
        info={'min':float(s[-1]),'max':float(s[0]),'condition':float(s[0]/s[-1]),
              'reconstruct_max_abs':float(np.max(np.abs(err))),
              'reconstruct_relative_F':float(np.linalg.norm(err)/np.linalg.norm(a)),
              'U_orth_max_abs':float(np.max(np.abs(ou))),'V_orth_max_abs':float(np.max(np.abs(ov)))}
        event('SVD_RETURN',{'label':label,'info':info},sync=True);return u,s,vt,info
    try:
        nr=Path(q['norm_actual_root'])
        norm=json.loads((nr/'RESULT.json').read_bytes())
        require(norm['status']=='COMPLETED_NORM_DIAGNOSTIC','same_completed_norm')
        layer_sq=frac(norm['layer_budget_squared']);global_sq=frac(norm['global_budget_squared'])
        exact=json.loads((nr/'ANCHOR_RELATIVE_TARGET_EXACT.json').read_bytes())
        require(exact['shape']==[4,504] and exact['scale']=='2^-447','same_parent_target')
        target=np.array([[float(Q(int(v),1<<447)) for v in row] for row in exact['integer_rows']],dtype=np.float64)
        x=np.frombuffer(original['scorer1_packed'],dtype='<f4').reshape(72,7,768)
        require(bool(np.isfinite(x).all()),'finite_original_features')
        kp=x[32:].reshape(280,768).T.astype(np.float64);kt=x[:32].reshape(224,768).T.astype(np.float64)
        dp,dt=target[:,:280],target[:,280:]
        packet=(Path(q['candidate_actual_root'])/'BASELINE_RANK4.safetensors').read_bytes()
        ff=factors(packet);br=ff['model.scorer.1.B']['bytes'];b=np.frombuffer(br,dtype='<f4').reshape(4,4).astype(np.float64)
        head=Path(q['head_original_root'])
        baser=(head/'base_scorer_1_rows.part00.f32le').read_bytes()
        pr=(head/'parent_scorer_1.part00.f32le').read_bytes()[:12288]
        base=np.frombuffer(baser,dtype='<f4').reshape(4,768);parent=np.frombuffer(pr,dtype='<f4').reshape(4,768)
        bi=integer_rows(br,4,4);basei=integer_rows(baser,4,768);pi=integer_rows(pr,4,768)
        fixed_other={};other_ideal=Q(0);other_cpu=Q(0)
        for stem,rows,width,edited in [('scorer_3',1,768,768),('act_head_2',2,256,64)]:
            key='model.scorer.3' if stem=='scorer_3' else 'model.act_head.2'
            abr=ff[key+'.A']['bytes'];bbr=ff[key+'.B']['bytes']
            ob=(head/('base_'+stem+('_rows' if stem=='scorer_3' else '')+'.part00.f32le')).read_bytes()
            op=(head/('parent_'+stem+'.part00.f32le')).read_bytes()
            oai=integer_rows(abr,1,edited);obi=integer_rows(bbr,rows,1)
            obase=integer_rows(ob,rows,width);oparent=integer_rows(op,rows,width)
            begin('exact_integer_product_terms',rows*edited)
            oi=[[(obi[i][0]*oai[0][j] if j<edited else 0)+((obase[i][j]-oparent[i][j])<<149)
                 for j in range(width)] for i in range(rows)]
            done('exact_integer_product_terms',rows*edited)
            begin('exact_integer_product_terms',rows*width)
            osq=Q(sum(v*v for row in oi for v in row),1<<596)
            done('exact_integer_product_terms',rows*width)
            oc=np.frombuffer(ob,dtype='<f4').reshape(rows,width).copy()
            oc[:,:edited]+=mm('FIXED_OTHER_'+stem,np.frombuffer(bbr,dtype='<f4').reshape(rows,1),
                              np.frombuffer(abr,dtype='<f4').reshape(1,edited))
            oci=integer_rows(np.ascontiguousarray(oc,dtype='<f4').tobytes(),rows,width)
            begin('exact_integer_product_terms',rows*width)
            ocsq=Q(sum((oci[i][j]-oparent[i][j])**2 for i in range(rows) for j in range(width)),1<<298)
            done('exact_integer_product_terms',rows*width)
            other_ideal+=osq;other_cpu+=ocsq
            fixed_other[stem]={'ideal_squared':rat(osq),'CPU_squared':rat(ocsq)}
        reserved=max(other_ideal,other_cpu)
        available_global=global_sq-reserved
        if available_global<=0:
            clock('worker_total',started)
            return {'schema':'pocket4.protected-response-trust-region.v80',
              'status':'BLOCKED_FIXED_OTHER_BUDGET','fixed_other':fixed_other,
              'original_global_radius_squared':rat(global_sq),'fixed_other_reserved':rat(reserved),
              'remaining_global_squared':rat(available_global),'operation_attempts':counts,'operation_returns':returns,
              'clocks':clocks,'new_full_model_forward':0,'production_mutations':0,'quality_qualified':False,
              'candidate_count':0,'SVD_or_solver_called':False,
              'scope':'Same other factors cannot leave positive scorer1 budget under this conservative two-arithmetic envelope'}
        rho=math.sqrt(float(min(layer_sq,available_global)));design=rho*(1-2**-12)
        clock('input_binding_and_target_conversion',started)
        t=now()
        up,sp,vp,act_info=svd('ACT_SVD',kp,280)
        e0=mm('E0_FROM_ACT_RIGHT',mm('ACT_TARGET_RIGHT',dp,vp.T)/sp,up.T)
        e0_sq=float(np.sum(e0*e0));require(e0_sq<design*design,'positive_remaining_radius')
        radius=math.sqrt(design*design-e0_sq)
        z=kt-mm('ACT_PROJECT_BACK',up,mm('ACT_PROJECT_COORDS',up.T,kt))
        r=dt-mm('E0_PRICE',e0,kt)
        uz,sz,vz,price_info=svd('PROJECTED_PRICE_SVD',z,224)
        rv=mm('RESIDUAL_RIGHT_COORDS',r,vz.T)
        residual_unreachable=r-mm('RESIDUAL_RIGHT_BACK',rv,vz)
        unreachable_sq=float(np.sum(residual_unreachable*residual_unreachable))
        e0_error=mm('E0_PROTECTION',e0,kp)-dp
        z_orth=mm('Z_ACT_ORTHOGONALITY',up.T,z)
        uz_protect=mm('UZ_PROTECTION',uz.T,kp)
        begin('solve_calls');event('SOLVE_BEGIN',{'shape':[4,4]},sync=True)
        binv=np.linalg.solve(b,np.eye(4));require(bool(np.isfinite(binv).all()),'finite_B_inverse');done('solve_calls')
        binv_error=mm('B_INVERSE_CHECK',b,binv)-np.eye(4)
        clock('shared_preprocessing',t)
        def loss(c):return float((np.sum((c*sz-rv)**2)+unreachable_sq)/2)
        unconstrained=rv/sz
        unorm=float(np.linalg.norm(unconstrained))
        radial=unconstrained*min(1.0,radius/unorm) if unorm else unconstrained.copy()
        t=now();lo=hi=0.0
        if unorm<=radius:direct=unconstrained.copy();lam=0.0
        else:
            hi=float(np.linalg.norm(rv*sz)/radius)
            require(math.isfinite(hi) and hi>0,'finite_analytic_bracket')
            trial=rv*sz/(sz*sz+hi)
            require(float(np.sum(trial*trial))<=radius*radius*(1+1e-13),'numeric_upper_bracket')
            for _ in range(80):
                begin('bisection_steps');mid=lo+(hi-lo)/2;c=rv*sz/(sz*sz+mid)
                if float(np.sum(c*c))>radius*radius:lo=mid
                else:hi=mid
                done('bisection_steps')
            lam=hi;direct=rv*sz/(sz*sz+lam)
        dual=float(np.sum(r*r)/2-np.sum(rv*rv*sz*sz/(sz*sz+lam))/2-lam*radius*radius/2)
        clock('direct_secular_solution',t)
        t=now();pg=np.zeros_like(rv);tau=1/float(sz[0]*sz[0])
        curve=[{'step':0,'loss':loss(pg),'coordinate_norm':0.0}]
        for step in range(1,2001):
            begin('projected_gradient_steps')
            pg=pg-tau*(pg*sz-rv)*sz
            length=float(np.linalg.norm(pg))
            if length>radius:pg*=radius/length
            require(bool(np.isfinite(pg).all()),'finite_PGD');done('projected_gradient_steps')
            if step in (1,32,256,2000):
                curve.append({'step':step,'loss':loss(pg),'coordinate_norm':float(np.linalg.norm(pg)),
                              'CPU_seconds':time.process_time()-t[0]})
        clock('projected_gradient_2000',t)
        save('PROJECTED_GRADIENT_TRACE.json',{'step_size':tau,'checkpoints':curve,'full_network_training':False})
        t=now()
        hsize=struct.unpack('<Q',packet[:8])[0];header=json.loads(packet[8:8+hsize])
        aentry=header['model.scorer.1.A'];start,end=aentry['data_offsets']
        require(aentry['dtype']=='F32' and aentry['shape']==[4,768] and end-start==12288,'exact_A_slot')
        arms={}
        for name,c in [('protection_only',np.zeros_like(rv)),('radial',radial),
                       ('analytic',direct),('projected_gradient_2000',pg)]:
            e=e0+mm(name+'_NULLSPACE',c,uz.T)
            pe=mm(name+'_ACT',e,kp)-dp;te=mm(name+'_PRICE',e,kt)-dt
            a64=mm(name+'_FACTOR_MAP',binv,parent.astype(np.float64)+e-base.astype(np.float64))
            fe=base.astype(np.float64)+mm(name+'_FACTOR_CHECK',b,a64)-parent.astype(np.float64)-e
            a32=a64.astype(np.float32);require(bool(np.isfinite(a32).all()),'finite_F32_factor')
            ar=np.ascontiguousarray(a32,dtype='<f4').tobytes();ai=integer_rows(ar,4,768)
            begin('exact_integer_product_terms',12288)
            ideal=[[sum(bi[row][h]*ai[h][col] for h in range(4))+((basei[row][col]-pi[row][col])<<149)
                    for col in range(768)] for row in range(4)]
            done('exact_integer_product_terms',12288)
            begin('exact_integer_product_terms',3072)
            ideal_sq=Q(sum(v*v for row in ideal for v in row),1<<596)
            done('exact_integer_product_terms',3072)
            cpu=base+mm(name+'_CPU_F32_WEIGHT',b.astype(np.float32),a32)
            cr=np.ascontiguousarray(cpu,dtype='<f4').tobytes();ci=integer_rows(cr,4,768)
            begin('exact_integer_product_terms',3072)
            cpu_sq=Q(sum((ci[row][col]-pi[row][col])**2 for row in range(4) for col in range(768)),1<<298)
            done('exact_integer_product_terms',3072)
            ce=cpu.astype(np.float64)-parent.astype(np.float64)
            cpa=mm(name+'_CPU_ACT',ce,kp)-dp;cpr=mm(name+'_CPU_PRICE',ce,kt)-dt
            candidate=bytearray(packet);candidate[8+hsize+start:8+hsize+end]=ar;candidate=bytes(candidate)
            require(candidate[:8+hsize+start]==packet[:8+hsize+start] and candidate[8+hsize+end:]==packet[8+hsize+end:],
                    'all_non_A_bytes_unchanged')
            save(name+'.safetensors',candidate);arr(name+'_E.f64le',e);arr(name+'_CPU_EFFECTIVE.f32le',cpu)
            arms[name]={'spectral_objective':loss(c),'matrix_objective':float(np.sum(te*te)/2),
              'E_F64_norm':float(np.linalg.norm(e)),'ACT_F64_L2':float(np.linalg.norm(pe)),
              'ACT_F64_max_abs':float(np.max(np.abs(pe))),'factor_map_max_abs':float(np.max(np.abs(fe))),
              'ideal_stored_norm_squared_exact':rat(ideal_sq),'CPU_stored_norm_squared_exact':rat(cpu_sq),
              'ideal_pass_layer':ideal_sq<=layer_sq,'ideal_pass_global':ideal_sq+other_ideal<=global_sq,
              'CPU_pass_layer':cpu_sq<=layer_sq,'CPU_pass_global':cpu_sq+other_cpu<=global_sq,
              'CPU_ACT_L2':float(np.linalg.norm(cpa)),'CPU_PRICE_objective':float(np.sum(cpr*cpr)/2),
              'packet':{'bytes':len(candidate),'sha256':hashlib.sha256(candidate).hexdigest()},
              'other_five_tensors_and_header_unchanged':True,
              'changed_A_words':int(np.sum(a32.view('<u4')!=np.frombuffer(ff['model.scorer.1.A']['bytes'],dtype='<u4').reshape(4,768))),
              'quality_qualified':False}
        clock('all_four_storage_diagnostics',t);clock('worker_total',started)
        require(counts==returns and counts['svd_calls']==2 and counts['solve_calls']==1
                and counts['projected_gradient_steps']==2000 and counts['exact_integer_product_terms']==77184,
                'complete_fixed_operations')
        return {'schema':'pocket4.protected-response-trust-region.v80','status':'COMPLETED_PROTECTED_RESPONSE_DIAGNOSTIC',
          'original_layer_radius_squared':rat(layer_sq),'original_global_radius_squared':rat(global_sq),
          'fixed_other':fixed_other,'fixed_other_reserved':rat(reserved),'remaining_global_squared':rat(available_global),
          'radius':rho,'design_radius':design,'fixed_guard_fraction':'2^-12','remaining_radius':radius,
          'E0_norm':math.sqrt(e0_sq),'ACT_SVD':act_info,'projected_PRICE_SVD':price_info,
          'E0_ACT_max_abs':float(np.max(np.abs(e0_error))),'Z_ACT_basis_max_abs':float(np.max(np.abs(z_orth))),
          'UZ_ACT_max_abs':float(np.max(np.abs(uz_protect))),'B_inverse_max_abs_error':float(np.max(np.abs(binv_error))),
          'unconstrained_nullspace_norm':unorm,'unreachable_target_squared_numeric':unreachable_sq,
          'analytic':{'lambda':lam,'bracket':[lo,hi],'primal_numeric':loss(direct),'dual_numeric':dual,
            'signed_primal_dual_gap_numeric':loss(direct)-dual,'rigorous_interval_gap_claimed':False},
          'arms':arms,'clocks':clocks,'operation_attempts':counts,'operation_returns':returns,
          'shared_preprocessing_in_total':True,'full_model_forward':0,'full_model_training':0,
          'new_data':0,'production_mutations':0,'new_HIA':0,'quality_qualified':False,
          'Pocket4_ROCm_equivalence_claimed':False,'full_network_direct_vs_BP_quality_claimed':False,
          'exact_real_ACT_after_F32_storage_claimed':False,'exact_rank_inherited_not_recomputed':True}
    finally:
        save('OPERATIONS.json',{'attempts':counts,'returned':returns,'caps':CAPS,
          'scalar_operations_reductions_LAPACK_casts_hashes_not_FLOPs_counted':True})


