"""Independent audit of saved P50 certificates; no solver, pricing, exp/log or model imports."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import stat

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/p50_all_floor_column_generation_v1')
SCI, PAR = BASE/'actual_local_one', BASE/'launcher_run_01'
OUT = Path(__file__).resolve().parent
CHECKS, INPUT_IDS = [], {}

def check(label, ok):
    CHECKS.append({'name': label, 'passed': bool(ok)})
    if not ok:
        raise ValueError(label)

def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'computed_git_object': hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}

def rawfile(p):
    a = p.lstat()
    check('regular/'+str(p.relative_to(BASE)) if p.is_relative_to(BASE) else 'regular/'+p.name,
          stat.S_ISREG(a.st_mode) and not p.is_symlink())
    raw = p.read_bytes(); b = p.lstat()
    check('stable/'+p.name, (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) ==
          (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns))
    return raw

def parse(raw):
    def pairs(items):
        result = {}
        for k,v in items:
            check('JSON/unique/'+k, k not in result); result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def q(x):
    check('rational/pair', isinstance(x,list) and len(x)==2 and all(type(v) is str for v in x))
    n,d = map(int,x); value = F(n,d)
    check('rational/canonical', str(n)==x[0] and str(d)==x[1] and d>0 and (value.numerator,value.denominator)==(n,d))
    return value

def qs(xs): return [q(x) for x in xs]
def dot(a,b):
    check('dot/dimension', len(a)==len(b))
    return sum((x*y for x,y in zip(a,b)),F(0))
def wire(x):
    if isinstance(x,F): return [str(x.numerator),str(x.denominator)]
    if isinstance(x,dict): return {str(k):wire(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [wire(v) for v in x]
    return x
def canonical(x): return (json.dumps(wire(x),sort_keys=True,separators=(',',':'),ensure_ascii=True)+'\n').encode()

def manifest(root,name,count):
    raw = rawfile(root/name); m = parse(raw)
    records = m['files']; names = [r['name'] for r in records]
    check('manifest/'+name+'/namespace', len(names)==len(set(names)) and set(names)|{name}=={p.name for p in root.iterdir()} and len(names)+1==count)
    data = {name:raw}
    for r in records:
        name0 = r['name']; check('manifest/flat/'+name0, Path(name0).name==name0)
        data[name0] = rawfile(root/name0)
        check('manifest/identity/'+name0, identity(data[name0])=={k:r[k] for k in ('bytes','sha256','computed_git_object')})
    check('manifest/total/'+name, sum(len(data[n]) for n in names)==m['total_before_manifest'] and m['manifest_excludes_itself'] is True)
    return data,m

def row(terms,rhs,kind): return {'terms':sorted(terms),'rhs':F(rhs),'kind':kind}
def rv(row0,x): return sum((v*x[j] for j,v in row0['terms']),F(0))
def signatures(rows): return [(tuple(r['terms']),r['rhs']) for r in rows]

def independent_rows(feature):
    equalities = []
    for h in range(9):
        d = {5*h+i:F(1) for i in range(5)}
        if h: d[(h-1)//2]=F(-1,2)
        equalities.append(row(d.items(),int(h==0),'flow'))
    for a in range(4 if feature else 1):
        for i in range(5):
            equalities.append(row([(5*(2*a+1)+i,F(-1)),(5*(2*a+2)+i,F(1))],0,'alias'))
    minimum,cap,pair=[],[],[]
    for h in range(9):
        parent=(h-1)//2
        for i in range(5):
            minimum.append(row([(5*h+i,F(1))]+([(parent,F(-1,32))] if h else []),0 if h else F(1,16),'minimum'))
            cap.append(row([(5*h+i,F(-1))]+([(parent,F(5,16))] if h else []),0 if h else F(-5,8),'cap'))
        for i in range(5):
            for j in range(5):
                if i!=j:
                    pair.append(row([(5*h+i,F(-2)),(5*h+j,F(-1))]+([(parent,F(11,16))] if h else []),0 if h else F(-11,8),'pair'))
    return equalities,minimum+cap+pair

def localize(r,c):
    return row([(j-45*c,F(int(n),int(d))) for j,n,d in r['terms']],q(r['rhs']),r['kind'])

def audit_primal(block,x,label,quality=False):
    check(label+'/nonnegative45',len(x)==45 and all(v>=0 for v in x))
    for i,r in enumerate(block['E']): check(label+f'/E{i}',rv(r,x)==r['rhs'])
    slack=[]
    for i,r in enumerate(block['F']):
        v=rv(r,x)-r['rhs'];slack.append(v);check(label+f'/F{i}',v>=0)
    values=[dot(r,x) for r in block['Q']]
    if quality:
        for m in range(4):check(label+f'/floor{m}',values[m]>=block['kappa'][m])
    return values,slack

def policy_column(block,saved,label):
    name=saved['id']
    if saved['kind']=='slack':
        m=int(name.split(':')[1]);a=[F(0)]+[F(-int(i==m)) for i in range(4)]
        check(label+'/slack',0<=m<4 and name==f'slack:{m}' and saved['counts'] is None and q(saved['cost'])==q(saved['upper_cost'])==0 and qs(saved['quality'])==a[1:])
        return {'id':name,'kind':'slack','a':a,'x':[F(0)]*45,'lo':F(0),'hi':F(0),'saved':saved}
    ns=saved['counts'];check(label+'/9tables',len(ns)==9)
    for h,n in enumerate(ns):
        check(label+f'/P{h}',len(n)==5 and all(type(v) is int and 1<=v<=10 for v in n) and sum(n)==16 and all(2*n[i]+n[j]<=22 for i in range(5) for j in range(5) if i!=j))
    check(label+'/id',name=='baseline' or name=='policy:'+''.join(f'{v:02d}' for n in ns for v in n))
    x=[F(v,16) for v in ns[0]]
    for h in range(1,9):x.extend([F(ns[0][(h-1)//2]*v,512) for v in ns[h]])
    values,_=audit_primal(block,x,label)
    lo,hi=dot(block['lower'],x),dot(block['upper'],x)
    check(label+'/cost',q(saved['cost'])==lo and q(saved['upper_cost'])==hi and 0<lo<=hi<=1)
    check(label+'/quality',qs(saved.get('quality',saved.get('a',[])[1:]))==values)
    if 'occupancy' in saved:check(label+'/saved_x',qs(saved['occupancy'])==x)
    if 'a' in saved:check(label+'/saved_a',qs(saved['a'])==[F(1)]+values)
    return {'id':name,'kind':'policy','a':[F(1)]+values,'x':x,'lo':lo,'hi':hi,'saved':saved}

def verify_dual(block,p,x,lo,label):
    y=qs(p['equality_dual']);mu=qs(p['local_dual']);lam=qs(p['quality_dual'])
    check(label+'/dual_shapes',len(y)==len(block['E']) and len(mu)==270 and len(lam)==4)
    check(label+'/nonnegative_dual',all(v>=0 for v in mu+lam))
    for j in range(45):
        v=sum((a*dict(r['terms']).get(j,F(0)) for a,r in zip(y,block['E'])),F(0))
        v+=sum((a*dict(r['terms']).get(j,F(0)) for a,r in zip(mu,block['F'])),F(0))
        v+=sum((lam[m]*block['Q'][m][j] for m in range(4)),F(0))
        check(label+f'/dual_column{j}',v==block['lower'][j])
    t=lo-dot(lam,[dot(qr,x) for qr in block['Q']])
    value=sum((v*r['rhs'] for v,r in zip(y,block['E'])),F(0))+sum((v*r['rhs'] for v,r in zip(mu,block['F'])),F(0))+dot(lam,block['kappa'])
    check(label+'/t',q(p['t'])==t)
    check(label+'/dual_value',value==t+dot(lam,block['kappa']))
    for i,(v,r) in enumerate(zip(mu,block['F'])):check(label+f'/pricing_complementarity{i}',v*(rv(r,x)-r['rhs'])==0)
    return lam,t,value

def basis_matrix(pool,basis): return [[pool[k]['a'][i] for k in basis] for i in range(5)]
def matmul(a,b):return [[dot(r,[b[k][j] for k in range(len(b))]) for j in range(len(b[0]))] for r in a]
def lexpositive(v):return next((x>0 for x in v if x),False)

def main():
    data,man=manifest(SCI,'ARTIFACT_MANIFEST.json',21);parent,pm=manifest(PAR,'LAUNCHER_MANIFEST.json',6)
    spec=parse(data['INPUT.original.json']);run=parse(parent['launch.original.json']);receipt=parse(data['RECEIPT.json']);pr=parse(parent['LAUNCHER_RECEIPT.json'])
    result=parse(data['RESULT.json']);normal=parse(rawfile(BASE/'ROOT_NORMAL_EXECUTION.json'))
    check('source/final_pin',identity(data['SOURCE.original.py'])['computed_git_object']=='b380a46fa9b45a1baf5db4a183c8d9bcb2c85ccd')
    check('carrier/final_pin',identity(parent['launcher.original.py'])['computed_git_object']=='be71809d535ae5835b1ba8d7d4a1bd18b795dc11')
    check('input/final_pin',identity(data['INPUT.original.json'])['computed_git_object']=='1f228a7e63e9d468874104504a033b0b79709fb0')
    check('run/final_pin',identity(parent['launch.original.json'])['computed_git_object']=='e3c0850621a9cee0600db2fb39ab312f88dd90d5')
    for role,item in spec['files'].items():
        actual=identity(data[item['copy_name']]);check('input/'+role,actual=={'bytes':item['bytes'],'sha256':item['sha256'],'computed_git_object':item['git_blob']})
    for name,b in data.items():check('cap/'+name,len(b)<=spec['output_caps'][name])
    check('total/cap',sum(map(len,data.values()))<=16<<20 and sum(map(len,parent.values()))<=2<<20)
    check('normal/terminal',normal['terminal']['exit_code']==0 and parse(normal['terminal']['output'].encode())['child_returncode']==0)
    check('normal/command',normal['request']==parse(rawfile(BASE/'PROCESS.json'))['arguments'])
    check('argv/child',pr['child_argv']==run['child_argv'] and receipt['argv']==run['child_argv'][5:])
    check('normal/exits',pr['child_returncode']==pr['parent_exit_code']==receipt['exit_code']==0 and pr['logs_complete'] and pr['child_reaped'] and not pr['child_wall_timeout'])
    check('normal/scientific_status',man['status']==receipt['status']==result['status']=='EXACT_ALL_ROOTS_CLOSED' and man['complete_publication'] and result['all_roots_exact'])
    check('normal/no_reinterpretation',result['new_exp']==result['new_log']==result['new_model_actor_codec_HIA']==0 and not result['actor_F32_ratio_guard_verified'] and not result['old_unguarded_F32_class_retroactively_certified'])
    check('resources/observed',result['cpu_seconds_before_publication']<140 and result['wall_seconds_before_publication']<170 and pr['parent_elapsed_before_publication_seconds']<200 and pr['child_phase_elapsed_seconds']<180)
    check('resources/perprocess',not pr['cgroup_claim'] and pr['child_processes_created']==1 and pr['parent_limits']['AS']==[128<<20,256<<20])
    public=parse(data['MAPPING_PUBLIC.original.json']);feature=parse(data['MAPPING_FEATURE.original.json']);cache=parse(data['EXP_CACHE.original.json'])
    check('mapping/base_identity',len(public['variables'])==360 and len(public['leaves'])==584 and len(public['equalities'])==112 and len(feature['equalities'])==232)
    for k in public:
        if k not in ('equalities','schema'):check('mapping/same/'+k,public[k]==feature[k])
    table={r['reward_q32_raw']:(F(int(r['lower_grid_integer']),1<<192),F(int(r['upper_grid_integer']),1<<192)) for r in cache['rows']}
    check('cache/408',len(table)==len(cache['rows'])==408 and cache['grid_bits']==192 and cache['center_q32_raw']==2662452046)
    lower=[F(0)]*360;upper=[F(0)]*360;quality=[[F(0)]*360 for _ in range(4)]
    paths=[(['STOP'],4,F(1))]
    for a in range(4):
        for si,sig in enumerate((-1,1)):
            h=2*a+si+1;paths.append(([a,sig,'STOP'],5*h+4,F(1)))
            for b in range(4):
                for sig2 in (-1,1):paths.append(([a,sig,b,sig2],5*h+b,F(1,2)))
    for index,leaf in enumerate(public['leaves']):
        c,l=divmod(index,73);path,j,chance=paths[l];j+=45*c
        check(f'leaf{index}/mapping',leaf['index']==index and leaf['context']==c and leaf['leaf']==l and leaf['path']==path and leaf['variable']==j and q(leaf['chance'])==chance)
        lo,hi=table[leaf['reward_q32_raw']];lower[j]+=chance*lo;upper[j]+=chance*hi
        for m in range(4):quality[m][j]+=chance*q(leaf['quality'][m])
    baseline=qs(public['baseline_occupancy']);old_interval=parse(data['BASELINE_INTERVAL.original.json'])
    for name,v in [('lower',lower),('upper',upper)]:
        saved=old_interval['partition_interval'][name];check('baseline/global/'+name,dot(v,baseline)/8==F(int(saved['numerator']),int(saved['denominator'])))
    blocks={};rawmaps={'public_history':public,'actor_feature':feature}
    for domain,mapping in rawmaps.items():
        for c in range(8):
            E,Fs=independent_rows(domain=='actor_feature');rawE=[localize(r,c) for r in mapping['equalities'] if all(45*c<=j<45*c+45 for j,_,_ in r['terms'])]
            rawF=[localize(r,c) for r in mapping['greater_equal_inequalities'] if r['kind']=='minmass' and all(45*c<=j<45*c+45 for j,_,_ in r['terms'])]
            check(f'{domain}/{c}/originalE',sorted(signatures(E))==sorted(signatures(rawE)));check(f'{domain}/{c}/original_minmass',sorted(signatures(Fs[:45]))==sorted(signatures(rawF)))
            ks=[];Q=[r[45*c:45*c+45] for r in quality]
            for m in range(4):
                rr=[r for r in mapping['greater_equal_inequalities'] if r['kind']=='quality' and r['context']==c and r['modality']==m]
                check(f'{domain}/{c}/quality_unique{m}',len(rr)==1);loc=localize(rr[0],c);ks.append(loc['rhs'])
                check(f'{domain}/{c}/quality_coeff{m}',dict(loc['terms'])=={j:v for j,v in enumerate(Q[m]) if v})
            block={'E':E,'F':Fs,'Q':Q,'kappa':ks,'lower':lower[45*c:45*c+45],'upper':upper[45*c:45*c+45]}
            block['hash']=hashlib.sha256(canonical(block)).hexdigest();blocks[domain,c]=block
    catalogs=parse(data['COLUMN_CATALOG.json'])['roots'];base_records=parse(data['BASELINE.json'])['records'];finals=parse(data['CERTIFICATES.json'])['complete_roots_only']
    check('records/16',len(catalogs)==len(base_records)==len(finals)==16)
    pools={};states={};root_reports=[]
    for record in catalogs:
        key=(record['domain'],record['context']);block=blocks[key];pool={}
        for saved in record['columns']:
            check('catalog/unique',saved['id'] not in pool);pool[saved['id']]=policy_column(block,saved,f'{key}/column/{saved["id"][:18]}')
        pools[key]=pool
        base=pool['baseline'];c=key[1];check(f'{key}/base_x',base['x']==baseline[45*c:45*c+45]);audit_primal(block,base['x'],f'{key}/baseline',True)
        initial=['baseline']+[f'slack:{m}' for m in range(4)];B0=basis_matrix(pool,initial)
        states[key]={'basis':initial,'x':[F(1)]+[base['a'][m+1]-block['kappa'][m] for m in range(4)],'B0':B0,'pool':set(initial),'closed':False,'seen':{tuple(initial)}}
    for rec in base_records:
        key=rec['domain'],rec['context'];b=blocks[key];base=pools[key]['baseline']
        check(f'{key}/baseline_record',rec['matrix_sha256']==b['hash'] and qs(rec['quality'])==base['a'][1:] and qs(rec['kappa'])==b['kappa'] and qs(rec['cost_interval'])==[base['lo'],base['hi']])
    queries=[parse(s) for s in data['QUERIES.jsonl'].splitlines()];pivots=[parse(s) for s in data['PIVOTS.jsonl'].splitlines()]
    check('logs/complete_records',data['QUERIES.jsonl'].endswith(b'\n') and data['PIVOTS.jsonl'].endswith(b'\n') and len(queries)==138 and len(pivots)==106)
    pivot_index=0;closed_order=[]
    for qi in range(69):
        begin,end=queries[2*qi:2*qi+2];key=(begin['domain'],begin['context']);b=blocks[key];state=states[key];pool=pools[key]
        check(f'query{qi}/pair',begin['kind']=='BEGIN' and end['kind']=='END' and begin['id']==end['id']==qi+1 and key==(end['domain'],end['context']))
        check(f'query{qi}/basis',begin['basis']==end['basis']==state['basis'] and not state['closed'])
        check(f'query{qi}/matrix',end['matrix_sha256']==b['hash'] and begin['fixed_B0_sha256']==hashlib.sha256(canonical(state['B0'])).hexdigest())
        dual=[q(begin['v'])]+qs(begin['lambda']);matrix=basis_matrix(pool,state['basis'])
        for i in range(5):check(f'query{qi}/basis_equations{i}',dot(matrix[i],state['x'])==([F(1)]+b['kappa'])[i] and dot(dual,pool[state['basis'][i]]['a'])==pool[state['basis'][i]]['lo'])
        for name in state['pool']:check(f'query{qi}/existing_nonnegative/{name[:18]}',pool[name]['lo']-dot(dual,pool[name]['a'])>=0)
        pc=end['certificate'];col=policy_column(b,pc['column'],f'query{qi}/priced')
        lam,t,value=verify_dual(b,pc,col['x'],col['lo'],f'query{qi}')
        check(f'query{qi}/dual_binding',lam==dual[1:] and q(end['v'])==dual[0] and q(pc['full_dual_value'])==value)
        rc=t-dual[0];check(f'query{qi}/rc',q(end['reduced_cost'])==rc and rc<=0)
        if rc==0:
            state['closed']=True;state['dual']=dual;state['priced']=pc;closed_order.append(key);continue
        pb,pe=pivots[2*pivot_index:2*pivot_index+2];pivot_index+=1;identifier=col['id']
        check(f'pivot{pivot_index}/pair',pb['kind']=='BEGIN' and pe['kind']=='END' and pb['id']==pe['id']==pivot_index and (pb['domain'],pb['context'])==key==(pe['domain'],pe['context']))
        check(f'pivot{pivot_index}/entry',pb['basis']==pe['before_basis']==state['basis'] and pb['entering']==identifier and identifier not in state['pool'] and q(pb['reduced_cost'])==q(pe['reduced_cost'])==rc)
        state['pool'].add(identifier);check(f'pivot{pivot_index}/catalog_entry',pools[key][identifier]['x']==col['x'])
        check(f'pivot{pivot_index}/entry_record',pe['entering_column']==pc['column'])
        T=[qs(r) for r in pe['fixed_B0_transform']];check(f'pivot{pivot_index}/B_T_B0',matmul(matrix,T)==state['B0'])
        direction=qs(pe['direction']);check(f'pivot{pivot_index}/direction',[dot(r,direction) for r in matrix]==col['a'])
        check(f'pivot{pivot_index}/x_before',qs(pe['actual_x_before'])==state['x'])
        check(f'pivot{pivot_index}/rhs',qs(pe['rhs'])==[F(1)]+b['kappa'])
        eligible=[i for i,v in enumerate(direction) if v>0]
        expected={str(i):[state['x'][i]/direction[i]]+[v/direction[i] for v in T[i]] for i in eligible}
        actual={k:qs(v) for k,v in pe['ratios'].items()};check(f'pivot{pivot_index}/all_ratios',actual==expected and bool(eligible))
        leave=pe['leaving_index'];check(f'pivot{pivot_index}/lex_min',leave in eligible and all(actual[str(leave)]<actual[str(j)] for j in eligible if j!=leave) and lexpositive(actual[str(leave)]))
        newbasis=state['basis'].copy();check(f'pivot{pivot_index}/leaving',pe['leaving']==newbasis[leave]);newbasis[leave]=identifier
        check(f'pivot{pivot_index}/new_basis',newbasis==pe['after_basis'] and tuple(newbasis) not in state['seen']);state['seen'].add(tuple(newbasis))
        after=qs(pe['actual_x_after']);newmatrix=basis_matrix(pool,newbasis)
        check(f'pivot{pivot_index}/after_feasible',all(v>=0 for v in after) and [dot(r,after) for r in newmatrix]==[F(1)]+b['kappa'])
        step=state['x'][leave]/direction[leave];pred=[state['x'][i]-step*direction[i] for i in range(5)];pred[leave]=step
        check(f'pivot{pivot_index}/actual_step',after==pred)
        check(f'pivot{pivot_index}/formal_before',all(lexpositive([state['x'][i]]+T[i]) for i in range(5)))
        check(f'pivot{pivot_index}/scope',pe['epsilon_applied_to_real_floors'] is False and pe['entering_rule_is_Bland'] is False)
        state['basis']=newbasis;state['x']=after
    check('sequence/all69_53',pivot_index==53 and len(closed_order)==16 and closed_order==[(d,c) for d in ('public_history','actor_feature') for c in range(8)])
    for f in finals:
        key=f['domain'],f['context'];b=blocks[key];state=states[key];pool=pools[key]
        check(f'{key}/final_basis',[v['id'] for v in f['basis']]==state['basis'] and qs(f['basis_values'])==state['x'])
        for v in f['basis']:check(f'{key}/final_column_record',v==pool[v['id']]['saved'])
        x=[sum((weight*pool[name]['x'][j] for name,weight in zip(state['basis'],state['x'])),F(0)) for j in range(45)]
        check(f'{key}/final_x',x==qs(f['primal_occupancy']))
        values,slack=audit_primal(b,x,f'{key}/FINAL',True);qslack=[a-k for a,k in zip(values,b['kappa'])]
        check(f'{key}/quality_fields',values==qs(f['quality']) and qslack==qs(f['quality_slack']) and b['kappa']==qs(f['original_kappa']))
        lo,hi=dot(b['lower'],x),dot(b['upper'],x);check(f'{key}/same_primal_cost',qs(f['cost_interval_same_primal'])==[lo,hi] and 0<lo<=hi<=1)
        p=f['pricing'];px=qs(p['occupancy']);plo,phi=dot(b['lower'],px),dot(b['upper'],px)
        check(f'{key}/pricing_same',px==qs(state['priced']['column']['occupancy']) and qs(p['cost_interval'])==[plo,phi])
        lam,t,value=verify_dual(b,p,px,plo,f'{key}/FINAL_dual')
        check(f'{key}/objective_equality',lo==q(f['full_dual_value'])==value==dot(state['dual'],[F(1)]+b['kappa']) and t==state['dual'][0]==q(f['master_v']))
        for m in range(4):check(f'{key}/floor_complementarity{m}',lam[m]*qslack[m]==0)
        for i,(mu,r) in enumerate(zip(qs(p['local_dual']),b['F'])):check(f'{key}/primal_complementarity{i}',mu*(rv(r,x)-r['rhs'])==0)
        counts=[]
        for h in range(9):
            reach=F(1) if h==0 else x[(h-1)//2]/2;check(f'{key}/reach{h}',reach>0)
            counts.append([16*x[5*h+i]/reach for i in range(5)])
        flags=[all(v.denominator==1 for v in n) for n in counts]
        root_reports.append({'domain':key[0],'context':key[1],'lo':lo,'hi':hi,'quality':values,'kappa':b['kappa'],'quality_slack':qslack,'conditional_count_words':counts,'D16_integral_nodes':flags,'all_nodes_D16_necessary_condition':all(flags),'matrix_sha256':b['hash']})
        check(f'{key}/final_scope',f['matrix_sha256']==b['hash'] and f['conditional_root_mass']==1 and q(f['global_prior'])==F(1,8) and f['policy_mixture_is_shared_NN_realization'] is False)
    global_bounds={}
    for domain in ('public_history','actor_feature'):
        roots=[r for r in root_reports if r['domain']==domain];lo=sum((r['lo'] for r in roots),F(0))/8;hi=sum((r['hi'] for r in roots),F(0))/8
        saved=result['global_cost_bounds'][domain]
        check(domain+'/global_once_eighth',qs(saved['cost_interval'])==[lo,hi] and q(saved['global_context_prior'])==F(1,8) and saved['CE_bounds'] is None and saved['log_computed'] is False)
        global_bounds[domain]={'lower_cost':lo,'same_primal_upper_cost':hi,'integral_roots':sum(r['all_nodes_D16_necessary_condition'] for r in roots),'integral_nodes':sum(sum(r['D16_integral_nodes']) for r in roots)}
    check('counters/exact',result['counters']=={'new_columns':53,'pivot_admission_attempts':53,'pivots_verified_saved':53,'pricing_admission_attempts':69,'pricing_verified_saved':69})
    report={'schema':'hepta.p50.control.actual-saved-audit.v1','status':'ALL_SAVED_CERTIFICATES_INDEPENDENTLY_VERIFIED','checks':len(CHECKS),'all_passed':all(c['passed'] for c in CHECKS),
      'source_imports':0,'new_DP_LP_model_exp_log_calls':0,'normal_launch_count_observed':1,'query_pairs_verified':69,'pivot_pairs_verified':53,'roots':root_reports,'global_cost_bounds':global_bounds,
      'artifacts':{'science':{n:identity(v) for n,v in data.items()},'parent':{n:identity(v) for n,v in parent.items()}},'resources':{'child':{k:result[k] for k in ('cpu_seconds_before_publication','wall_seconds_before_publication','maxrss_native_units','checked_fraction_results','explicit_need_calls')},'parent_receipt':pr},
      'limitations':['Only fixed c-minus P50 LP exact closure; no true-exponential optimizer or log computed.','Conditional-count integrality is necessary, not a proof of shared NN realization.','No retroactive F32 ratio-profile or deployment claim.']}
    for name,value in [('REPORT.json',report),('CHECKS.json',CHECKS)]:
        with (OUT/name).open('x') as f:json.dump(wire(value),f,ensure_ascii=False,indent=2);f.write('\n')
    print(json.dumps({'checks':len(CHECKS),'all_passed':True,'queries':69,'pivots':53,'closed':16,'D16':{k:{x:v[x] for x in ('integral_roots','integral_nodes')} for k,v in global_bounds.items()}},sort_keys=True))

if __name__=='__main__':main()
