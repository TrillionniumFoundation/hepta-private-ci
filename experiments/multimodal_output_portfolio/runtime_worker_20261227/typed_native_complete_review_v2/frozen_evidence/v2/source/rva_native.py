"""Saved two-atom wire originals and exact real-word local derivative checks.
No native process, exp/log/tanh/sqrt, model or target is called here.
"""
import hashlib,math
from fractions import Fraction as F
from collections import Counter
from rva_common import check,eq,canonical,f,fw,unword,close,projection,jsonout

PRIMAL=('mean_increment','mean_utility','covariance','cross_moment','z','normalized_weight_minus','normalized_weight_plus','maximum_weight','scaled_total_weight','normalization_residual','condition_estimate','increment_eigenvalue_lower_estimate','maximum_relative_residual')
VJP=('weight_minus','increment_minus','utility_minus','weight_plus','increment_plus','utility_plus','duration_seconds','maximum_relative_linear_residual')
def audit(native_rows,binding,steps):
    kinds=Counter((v['operation'],v['phase']) for _,_,v in native_rows)
    expected={('native_worker_start','request'):1,('native_worker_start','returned'):1,('native_numeric','request'):42,('native_numeric','returned'):42,('native_c0_scalar','request'):20,('native_c0_scalar','returned'):20,('native_c0_reverse','request'):20,('native_c0_reverse','returned'):20,('native_worker_terminal','returned'):1}
    check('all167 native original callbacks',dict(kinds)==expected)
    num={};scalars=[];reverse=[];pending=None;rp=None;rows=[];wire=[];primal_by_handle={};wire_vjp={}
    for name,frame,v in native_rows:
        op,phase=v['operation'],v['phase']
        if op in ('native_worker_start','native_worker_terminal'):check('native build binding '+name,v['binding']==binding)
        if op=='native_numeric':
            seq=v['sequence'];row=num.setdefault(seq,{})
            check('unique numeric phase '+name,phase not in row);row[phase]=(name,frame,v)
        if op=='native_c0_scalar':
            if phase=='request':check('scalar request balanced',pending is None);pending=(name,frame,v)
            else:
                check('scalar returned after original request',pending is not None and frame>pending[1]);scalars.append((pending,(name,frame,v)));pending=None
        if op=='native_c0_reverse':
            if phase=='request':check('reverse request balanced',rp is None);rp=(name,frame,v)
            else:check('reverse returned after original request',rp is not None and frame>rp[1]);reverse.append((rp,(name,frame,v)));rp=None
    check('42 sequential native transactions',sorted(num)==list(range(1,43)) and pending is None and rp is None)
    commands=Counter();stdout=0;public_binding=None
    for seq in range(1,43):
        check('numeric pair '+str(seq),set(num[seq])=={'request','returned'})
        rn,rf,r=num[seq]['request'];sn,sf,s=num[seq]['returned'];rb=bytes.fromhex(r['raw_hex']);sb=bytes.fromhex(s['raw_hex']);stdout+=len(sb)
        request=rb[:-1].decode('ascii').split('\t');response=sb[:-1].decode('ascii').split('\t');cmd=r['command'];commands[cmd]+=1
        check('exact raw wire '+str(seq),rf<sf and rb.endswith(b'\n') and sb.endswith(b'\n') and b'\r' not in rb+sb and len(rb)<=2048 and len(sb)<=2048 and request[:2]==[cmd,str(seq)] and s['command']==cmd and hashlib.sha256(rb[:-1]).hexdigest()==r['request_sha256'] and hashlib.sha256(sb).hexdigest()==s['return_sha256'] and response[:4]==['OK',str(seq),cmd,r['request_sha256']] and response[-1]=='DENY_ALL')
        wire.append({'sequence':seq,'command':cmd,'request_capture':rn,'return_capture':sn,'request_frame':rf,'return_frame':sf,'request_sha256':r['request_sha256'],'return_sha256':s['return_sha256'],'request_raw_hex':r['raw_hex'],'return_raw_hex':s['raw_hex']})
        if cmd=='HELLO':
            public_binding=dict(binding,covariance_profile_digest=response[5])
            check('HELLO ABI',seq==1 and len(response)==10 and request[2:]==['ndu.native-c0.numeric.v1'] and response[4]=='ndu.native-c0.numeric.v1' and response[6:9]==['1000000','1024','4096'])
        elif cmd=='QUIT':check('QUIT all20 contexts',seq==42 and request==['QUIT','42'] and len(response)==6 and response[4]=='20')
        elif cmd=='LINEARIZE':
            check('LINEARIZE ABI',len(request)==9 and len(response)==22 and response[4]==str(seq))
            vals=tuple(unword(x) for x in request[3:]);w0,w1,x0,x1,y0,y1=map(f,vals);S=w0+w1;q=w0/S;p=w1/S;dx=x1-x0;dy=y1-y0
            check('nondegenerate exact saved word law '+str(seq),w0>0 and w1>0 and S>0 and dx!=0)
            mu=q*x0+p*x1;m=q*y0+p*y1;C=q*p*dx*dx;B=q*p*dy*dx;z=dy/dx
            actual=dict(zip(PRIMAL,map(unword,response[8:-1])))
            refs={'mean_increment':mu,'mean_utility':m,'covariance':C,'cross_moment':B,'z':z,'normalized_weight_minus':q,'normalized_weight_plus':p,'maximum_weight':max(w0,w1),'scaled_total_weight':S/max(w0,w1),'normalization_residual':F(0),'condition_estimate':F(1),'increment_eigenvalue_lower_estimate':C,'maximum_relative_residual':F(0)}
            for k,ref in refs.items():close('L%d/%s'%(seq,k),actual[k],ref,rows)
            primal=dict(actual,handle=seq,request_digest=r['request_sha256'],law_digest=response[5],estimate_digest=response[6],receipt_digest=response[7],conditioning_digest=request[2],input_words=tuple(request[3:]),authority='DENY_ALL',duration_micros=1000000,convention='Increment')
            primal_by_handle[seq]={'primal':primal,'inputs':vals,'exact':(S,q,p,dx,dy,m),'frames':(rf,sf)}
        elif cmd=='VJP':
            check('VJP ABI',len(request)==6 and len(response)==17)
            handle=int(request[2]);check('VJP prior handle',handle in primal_by_handle and handle not in wire_vjp)
            state=primal_by_handle[handle];primal=state['primal'];check('fresh same primal digests',request[3]==primal['request_digest'] and response[4:7]==[str(handle),primal['law_digest'],primal['estimate_digest']])
            a,b=map(lambda x:f(unword(x)),request[4:]);S,q,p,dx,dy,m=state['exact'];w0,w1,x0,x1,y0,y1=map(f,state['inputs'])
            actual=dict(zip(VJP,map(unword,response[8:-1])))
            refs={'weight_minus':a*(y0-m)/S,'weight_plus':a*(y1-m)/S,'increment_minus':b*dy/(dx*dx),'increment_plus':-b*dy/(dx*dx),'utility_minus':a*q-b/dx,'utility_plus':a*p+b/dx,'duration_seconds':F(0),'maximum_relative_linear_residual':F(0)}
            for k,ref in refs.items():close('V%d/%s'%(seq,k),actual[k],ref,rows)
            actual.update(seed_digest=response[7],law_digest=response[5],estimate_digest=response[6],authority='DENY_ALL')
            wire_vjp[handle]={'return':actual,'mean_seed':unword(request[4]),'z_seed':unword(request[5]),'frames':(rf,sf),'sequence':seq}
        else:raise ValueError('Unplanned native command')
    check('native actual40 plus HELLOQUIT',commands=={'LINEARIZE':20,'VJP':20,'HELLO':1,'QUIT':1} and set(wire_vjp)==set(primal_by_handle))
    step_map={dict(s['native_primal'])['handle']:s for s in steps}
    check('all20 actual scalar states bound',len(step_map)==20 and set(step_map)==set(primal_by_handle))
    paired=[]
    for request,ret in scalars:
        rn,rf,r=request;sn,sf,v=ret;s=v['step'];p=dict(s['native_primal']);h=p['handle'];state=primal_by_handle[h];binding0=r['conditioning']
        raw=canonical(binding0).rstrip(b'\n');check('scalar conditioning hash '+str(h),hashlib.sha256(raw).hexdigest()==r['conditioning_digest']==p['conditioning_digest'])
        check('scalar exact native primal '+str(h),eq(p,state['primal']) and rf<state['frames'][0]<state['frames'][1]<sf)
        pure={k:x for k,x in step_map[h].items() if k!='__retained_class__'}
        check('scalar original batch state '+str(h),eq(s,pure))
        check('scalar retained domains '+str(h),s['profile']=='hepta.hcsn.native-weighted-regression-c0.research.v1' and s['denominator']>0 and s['monotonicity_margin']>0 and not v['old_closed_step_reused'] and not v['covariance_forced_to_one'])
        checks0={'coefficients':eq(r['coefficients'],s['coefficients']),'increment_derivatives':eq(r['increment_probability_derivatives'],s['increment_probability_derivatives']),'raw_weight_words':tuple(binding0['raw_weight_words'])==p['input_words'][:2],'increment_words':tuple(binding0['increment_words'])==p['input_words'][2:4],'child_words':tuple(binding0['child_words'])==p['input_words'][4:],'HELLO_public_binding':binding0['native_binding']==public_binding}
        for label,passed in checks0.items():check('scalar original '+str(h)+'/'+label,passed)
        check('scalar coefficient/increment originals '+str(h),eq(r['coefficients'],s['coefficients']) and eq(r['increment_probability_derivatives'],s['increment_probability_derivatives']) and tuple(binding0['raw_weight_words'])==p['input_words'][:2] and tuple(binding0['increment_words'])==p['input_words'][2:4] and tuple(binding0['child_words'])==p['input_words'][4:] and binding0['native_binding']==public_binding)
        rho,k,A=map(f,s['coefficients']);u=f(s['value']);D=f(s['denominator']);m=f(s['mean']);cb=s['coefficient_derivatives']
        close('scalar denominator '+str(h),s['denominator'],1+rho+3*k*u*u,rows)
        close('scalar coefficient rho '+str(h),cb[0],-u/D,rows);close('scalar coefficient cubic '+str(h),cb[1],-u**3/D,rows)
        t2=-f(cb[2])*D;close('saved cubic residual '+str(h),s['residual'],(1+rho)*u+k*u**3-m+A*t2,rows)
        close('net fee '+str(h),v['net_value'],u-f(v['outside_fee']),rows)
        paired.append({'handle':h,'scalar_request_capture':rn,'scalar_return_capture':sn,'conditioning':projection(binding0),'step':projection(s),'outside_fee':projection(v['outside_fee'])})
    reverses={}
    for req,ret in reverse:
        rn,rf,r=req;sn,sf,v=ret;s=r['step'];h=dict(s['native_primal'])['handle'];w=wire_vjp[h];out=v['returned'];bar=f(r['value_bar']);D=f(s['denominator'])
        check('reverse step exact original '+str(h),eq(s,{k:x for k,x in step_map[h].items() if k!='__retained_class__'}) and h not in reverses and rf<w['frames'][0]<w['frames'][1]<sf)
        check('reverse seeds wire exact '+str(h),fw(r['mean_utility_seed'])==fw(w['mean_seed']) and fw(r['z_seed'])==fw(w['z_seed']) and r['mean_increment_covariance_raw_cross_seeds']==0 and r['old_closed_child_probability_vjp_called'] is False and eq(out['native_return'],w['return']))
        close('mean implicit seed '+str(h),r['mean_utility_seed'],bar/D,rows);close('z implicit seed '+str(h),r['z_seed'],bar*f(s['g_z'])/D,rows)
        n=w['return'];inc=s['increment_probability_derivatives'];expected=f(n['weight_plus'])-f(n['weight_minus'])+f(n['increment_minus'])*f(inc[0])+f(n['increment_plus'])*f(inc[1])
        close('full probability chain '+str(h),out['probability_plus'],expected,rows)
        check('exact native children '+str(h),eq(out['children'],(n['utility_minus'],n['utility_plus'])) and (all(f(x)*bar>0 for x in out['children']) if bar else all(x==0 for x in out['children'])))
        for i,x in enumerate(out['features']):close('feature chain %d/%d'%(h,i),x,bar*f(s['feature_derivatives'][i]),rows)
        for i,x in enumerate(out['full_state'][:8]):close('boundary chain %d/%d'%(h,i),x,2*f(out['features'][i])/f(-.05-(-.45)),rows)
        check('full400 nonboundary zero '+str(h),len(out['full_state'])==400 and all(f(x)==0 for x in out['full_state'][8:]))
        for i,x in enumerate(out['coefficient_bars']):close('coefficient chain %d/%d'%(h,i),x,bar*f(s['coefficient_derivatives'][i]),rows)
        check('outside fee and fixedh derivative '+str(h),f(out['current_fee'])==-bar and out['duration_storage_bar']==0 and out['fixed_h1_no_physical_clock_derivative'] is True)
        reverses[h]={'value_bar':r['value_bar'],'returned':out,'request_capture':rn,'return_capture':sn}
    terminals=[v for _,_,v in native_rows if v['operation']=='native_worker_terminal'];t=terminals[0]
    check('native terminal stdout and context completeness',t['exit_code']==0 and not t['failed'] and not t['terminated_on_failure'] and t['stdout_tail_hex']==t['stderr_hex']=='' and t['commands']==42 and t['contexts']==20 and t['stdout_bytes']==stdout)
    jsonout('NATIVE_WIRE_AND_LOCAL_ARITHMETIC.json',{'passed':True,'original_callback_counts':{a+':'+b:n for (a,b),n in kinds.items()},'transactions':wire,'exact_saved_word_comparisons':rows,'scalar_pairs':paired,'reverse_pairs':projection(reverses),'new_native_calls':0,'scope':'Exact two-atom real law from raw F64 words; local fixed seeds. Tolerance 2^-42*(1+abs(reference)); not whole IEEE graph, hard codec gradient, or derivative through a physical duration.'})
    return reverses,{'callbacks':167,'LINEARIZE':20,'VJP':20,'HELLO':1,'QUIT':1,'comparisons':len(rows),'new_native_calls':0}
