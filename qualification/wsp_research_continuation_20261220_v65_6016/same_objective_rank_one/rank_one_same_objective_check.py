"""One exact check of a fixed BP objective, with no gradient or model forward."""
import gzip,hashlib,io,json,math,os,resource,signal,struct,sys,time,zipfile
from fractions import Fraction as F
from pathlib import Path
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def need(ok,why):
    if not ok:raise ValueError(why)
def rat(q):return [str(q.numerator),str(q.denominator)]
def stopped(signum,frame):raise TimeoutError('fixed resource limit')

def recover(p,count):
    def check(b,k):need(pin(b)==p['pins'][k],'input pin '+k);return b
    package=check(Path(p['package']).read_bytes(),'package')
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        fit=json.loads(check(z.read('reproduction/root_aware_edit/FIT_PROTOCOL.json'),'fit_protocol'))
        scan=json.loads(check(z.read('reproduction/root_aware_edit/SCAN_RESULT.json'),'scan_result'))
        flags=check(z.read('reproduction/root_aware_edit/FLAGS.u8'),'flags')
        original=json.loads(z.read('actual/fit/RESULT.json'))
        fixed=check(z.read('dependencies/fixed177_complete.zip'),'fixed177')
    del package
    with zipfile.ZipFile(io.BytesIO(fixed)) as z:
        cases=json.loads(check(z.read('reproduction/INPUT_INDEX.json'),'input_index'))['cases']
        previous={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in json.loads(check(z.read('reproduction/OUTPUT_MANIFEST.json'),'previous_manifest'))}
        e6=check(z.read('assets/'+p['pins']['e6']['sha256']+'.bin'),'e6')
        H=bytearray();b=bytearray();axis=[];target=None;lower=None;selected=scan['selected_target']
        need((selected['global_row'],selected['ordinal'],selected['state'])==(33686,79,33),'same selected target')
        with zipfile.ZipFile(io.BytesIO(e6)) as ez:
            for c in cases:
                n=c['states'];folder=str(c['ordinal']).zfill(3)+'_'+c['case_id']
                gz=z.read('actual177/'+folder+'/X85.f64le.gz')
                need(pin(gz)==previous[fit['previous_bulk']+'/'+folder+'/X85.f64le.gz'],'same X85')
                xs=gzip.decompress(gz);need(len(xs)==n*680,'whole X85')
                fw=ez.read(c['e6_forward_entry']);a=ez.read(c['e6_actions_entry'])
                need(pin(fw)==c['e6_forward_pin'] and pin(a)==c['e6_actions_pin'],'same parent output')
                need(len(fw)==n*400 and len(a)==n,'whole parent output')
                for i in range(n):
                    need(a[i]<6,'score index');q=struct.unpack_from('<6d',fw,i*400)
                    gap=float(q[a[i]])-float(q[1]);row=xs[i*680:(i+1)*680]+struct.pack('<d',1.)
                    if flags[count['old_states']+i]&4:
                        H.extend(row);b.extend(struct.pack('<d',gap-fit['margin']));axis.append((c['ordinal'],i))
                    if count['old_states']+i==selected['global_row']:
                        need(hashlib.sha256(xs[i*680:(i+1)*680]).hexdigest()==selected['x85_sha256'] and gap==selected['Q_gap'],'target identity')
                        target=row;lower=gap+fit['margin']
                count['worlds']+=1;count['old_states']+=n
    need(count['worlds']==177 and count['old_states']==76984 and len(axis)==22545,'whole original design')
    need(hashlib.sha256(H).hexdigest()==p['H_sha256'] and hashlib.sha256(b).hexdigest()==p['b_sha256'],'exact original matrix bytes')
    need(lower==p['target_lower'] and target is not None,'same lower')
    return H,b,axis,target,lower,fit,original

def exact_check(H,b,axis,target,lower,fit,out,cpu,count):
    x=tuple(F.from_float(v) for v in struct.unpack('<86d',target))
    ell=F.from_float(lower);lam=F.from_float(fit['l2_lambda'])
    S=sum((q*q for q in x),F(0));d=lam+2*S
    need(ell>0 and lam>0 and S>0,'positive theorem assumptions')
    L0=lam*ell*ell/d;signs=bytearray();bad=zero=0;first=None;minimum=bmin=None;penalty=F(0);size=0
    with (out/'EXACT_ROW_RESIDUALS.jsonl').open('xb') as f:
        for i,identity in enumerate(axis):
            if i%64==0:need(time.process_time()-cpu<57,'cooperative CPU budget')
            row=struct.unpack_from('<86d',H,i*688);bound=F.from_float(struct.unpack_from('<d',b,i*8)[0])
            need(all(math.isfinite(v) for v in row),'finite H')
            dot=sum((F.from_float(v)*q for v,q in zip(row,x)),F(0))
            r=bound*d-2*ell*dot;signs.append(1 if r>0 else 0 if r==0 else 2)
            count['exact_rows']+=1;count['exact_dot_products']+=1;count['exact_coefficient_products']+=86
            if r<0:
                bad+=1;penalty+=r*r
                if first is None:first={'row':i,'world_state':identity,'residual':rat(r),'bound':rat(bound),'dot':rat(dot)}
            zero+=int(r==0);minimum=r if minimum is None or r<minimum else minimum;bmin=bound if bmin is None or bound<bmin else bmin
            need(r.denominator&(r.denominator-1)==0,'dyadic residual')
            line=(json.dumps([i,identity,format(r.numerator,'x'),r.denominator.bit_length()-1],separators=(',',':'))+'\n').encode()
            size+=len(line);need(size<=4194304,'complete row file cap');f.write(line)
    need(count['exact_coefficient_products']==1938870,'all fixed terms')
    (out/'SIGNS.u8').write_bytes(signs)
    value=L0+penalty/(len(axis)*d*d)
    candidate={'x_pin':pin(target),'ell':rat(ell),'lambda':rat(lam),'S':rat(S),'d':rat(d),'u0':[rat(2*ell*q/d) for q in x],'objective_lower_bound':rat(L0),'objective_at_u0':rat(value),'F64_storage_performed':False}
    result={'status':'UNIQUE_GLOBAL_MINIMUM_CONDITION_PASSED' if bad==0 else 'CLOSED_FORM_INACTIVITY_CONDITION_REJECTED','all_b_positive':bool(bmin>0),'minimum_b':rat(bmin),'violating_rows':bad,'boundary_rows':zero,'first_violation':first,'minimum_residual':rat(minimum),'objective_lower_bound_exact':rat(L0),'objective_lower_bound_display':float(L0),'objective_at_u0_exact':rat(value),'objective_at_u0_display':float(value)}
    return candidate,result

def main():
    raw=Path(sys.argv[1]).read_bytes();p=json.loads(raw)
    need(hashlib.sha256(raw).hexdigest()==sys.argv[2] and pin(Path(__file__).read_bytes())==p['worker'],'fixed source and protocol')
    out=Path(p['output']);out.mkdir(parents=True,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(60,61));resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.signal(signal.SIGALRM,stopped);signal.signal(signal.SIGXCPU,stopped);signal.alarm(65)
    start=time.monotonic();cpu=time.process_time()
    count={'worlds':0,'old_states':0,'exact_rows':0,'exact_dot_products':0,'exact_coefficient_products':0,'solver_calls':0,'Actor_calls':0,'DP_calls':0,'gradient_calls':0,'stored_model_writes':0}
    result={'completed':False,'protocol':pin(raw),'counts':count,'development_only':True,'actual_original_Actor_or_DP_qualified':False}
    def js(name,obj):
        b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();need(len(b)<=4194304,'output file cap')
        with (out/name).open('xb') as f:f.write(b)
    try:
        js('INTENT.json',{'key':p['key'],'unique_candidate':'u0=2ell*x/(lambda+2||x||^2)','automatic_retry':False})
        H,b,axis,target,lower,fit,old=recover(p,count)
        js('DESIGN_IDENTITY.json',{'H':pin(H),'b':pin(b),'target':pin(target),'lower':lower,'original_loss':{k:old['arms'][k]['final_loss'] for k in ('bp_linear','bp_relu')},'old_losses_not_recomputed':True})
        candidate,report=exact_check(H,b,axis,target,lower,fit,out,cpu,count)
        js('EXACT_CANDIDATE.json',candidate);result.update(report,completed=True)
    except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e)}
    finally:
        signal.alarm(0)
        result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,outputs={f.name:pin(f.read_bytes()) for f in out.iterdir() if f.is_file()})
        js('RESULT.json',result)
    print(json.dumps({k:result.get(k) for k in ('completed','status','violating_rows','objective_lower_bound_display','objective_at_u0_display','cpu_seconds','wall_seconds','error')}),flush=True)
    return 0 if result['completed'] else 2

if __name__=='__main__':raise SystemExit(main())
