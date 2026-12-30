"""Independent multi-terminal Shannon evaluation on the published normalized nodes."""
from pathlib import Path
import sys,ast,json
from functools import cache,reduce
from itertools import combinations
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import main_delta_next as audit
ROOT=Path(__file__).resolve().parent
need=audit.need

def proof(r,run):
    table=r['typed_DAG']
    # Use nonpositive IDs for leaves 0,1,2,..., disjoint from decisions.
    nodes={}
    pool={}
    def branch(q,lo,hi):
        if lo==hi:return lo
        need(all(x<=0 or nodes[x][0]>q for x in (lo,hi)),'order')
        k=q,lo,hi
        if k not in pool:
            i=len(nodes)+1
            pool[k]=i
            nodes[i]=k
        return pool[k]

    @cache
    def join(op,*args):
        keys=[nodes[i][0] for i in args if i>0]
        if not keys:
            if op=='ite':return args[1] if args[0] else args[2]
            if op=='and':return -int(all(args))
            if op=='or':return -int(any(args))
            if op=='not':return -int(not args[0])
            if op=='distinct':return -int(args[0]!=args[1])
            raise ValueError(op)
        k=min(keys)
        def child(side):
            return join(op,*(nodes[i][side] if i>0 and nodes[i][0]==k else i for i in args))
        return branch(k,child(1),child(2))

    @cache
    def visit(i):
        op,t,a,z=table[i]
        need(all(0<=v<i for v in a),'DAG')
        if op=='const':return -int(z)
        if op in ('bvule','='):
            l,h=sorted(a)
            need(table[l][1]==table[h][1] and table[l][1][0]=='bv' and l!=h,'order atom')
            head=(table[l][1][1],l,h)
            # First bit means equal. Second bit, used only if unequal, means lower ID is less.
            neq=0 if op=='=' else branch(head+(1,),-int(a[0]==h),-int(a[0]==l))
            return branch(head+(0,),neq,-1)
        if op in ('ite','distinct','not'):return join(op,*(visit(j) for j in a))
        need(op in ('and','or'),'unsupported '+op)
        return reduce(lambda u,v:join(op,u,v),map(visit,a))
    expected=dict(r['Boolean_node_to_BDD'])
    real={i:visit(i) for i in expected}
    tgt=dict(r['normalized_node_map'])[r['original_assertions'][-1]]
    need(visit(tgt)==0 and visit(526)!=0 and visit(573)!=0,'outcomes')
    # Import the archive only after independently evaluating the circuit.
    old={0:0,1:-1}
    for j,(q,lo,hi) in enumerate(r['ROBDD_nodes'][2:],2):
        need(lo<j and hi<j and lo!=hi,'reduced')
        old[j]=branch(tuple(q),old[lo],old[hi])
    need(len(set(old.values()))==len(old),'unique')
    need(all(real[i]==old[v] for i,v in expected.items()),'Boolean functions')
    inv=run['normalization']['terminal_inventory']
    cells=inv['sides']
    checks=0
    for side in cells:
        guards=[visit(v['normalized_guard']) for v in side['outcomes']]
        need(len(guards)==17 and all(g==old[z['guard_BDD']] for g,z in zip(guards,side['outcomes'])),'guards')
        need(reduce(lambda u,v:join('or',u,v),guards)==-1,'coverage')
        for a,b in combinations(guards,2):
            need(join('and',a,b)==0,'overlap')
            checks+=1
    pairs=inv['all_17_terminal_correspondences']
    def project(o):
        return visit(o['normalized_guard']),o['kind'],o.get('returned_constant'),o['memory']
    for p in pairs:
        x,y=(cells[i]['outcomes'][p[k+'_outer_ITE_index']] for i,k in enumerate(('core','machine')))
        need(project(x)==project(y) and x['memory']==1,'terminal')
    need(len(pairs)==17 and all({p[k+'_outer_ITE_index'] for p in pairs}==set(range(17))
         for k in ('core','machine')),'permutation')
    return dict(checked=len(real),target=tgt,violation_false=True,changed_controls_nonzero=2,
        covered_sides=len(cells),disjoint_pairs=checks,correspondences=len(pairs),ids_checked=len(old))

def check_range(read):
    d=json.loads((ROOT/'main_delta_42.json').read_bytes())
    item,=d['ranges']
    need(item['to']=='adb081b28a1daa46552f022510e37db7a520270b','source')
    need([audit.inspect(item,read)]==d['findings'],'pinned objects')
    def raw(i):
        return read(item['changes'][i][1])
    def obj(i):
        return json.loads(raw(i))
    try:ast.parse(raw(166))
    except SyntaxError as e:need(e.lineno==11,'wrong error')
    else:raise ValueError('old syntax control')
    ast.parse(raw(167))
    x=obj(163)
    b=obj(162)
    proj=b['complete_projection']
    need(proj['bytes']==len(raw(163)) and proj['sha256']==sha256(raw(163)).hexdigest(),'parent')
    del x['private_tensor_identities']
    x.update(complete_projection=proj,schema='hepta.structured-context-original-result-overview.v1')
    for m in x['modalities'].values():
        for k in ['functional_identity_passed','pre_restore_parameter_values_flags_grads_rng_equal',
                  'scope','initialization','fixed_meter_passed','head_signal_and_fd_passed']:
            del m[k]
        m['original_input_E_and_head_gradient_checks']=m.pop('gradient_identity')
        small=m['original_theta_gradient_identity']
        m['original_theta_gradient_identity']={k:small[k] for k in ('passed','comparison_summary')}
        orig=m['continuation_and_reset'].pop('reset')
        m['reset']={k:orig[k] for k in ('slot_zero','initial_states_half','retained_context_identity',
                     'retained_embedding_identity') if k in orig}
        f=m.pop('focused_rejections')
        for row in f['cases']:
            for k in ('meter_before','meter_after','advance_before','advance_after'):
                row.pop(k,None)
        m['mutation_and_poison_rejections']={k:f[k] for k in ('cases','passed','poison_retries',
                                                       'appended_failed_rows','rejection_calls')}
    need((json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()==raw(162),'projection bytes')
    ctx=obj(41)
    need(ctx['positive_count']==8 and ctx['negative_count']==44 and ctx['journal_records']==52 and
         not ctx['external_receipt_truth_verified'] and ctx['all_cases_passed'],'critic')
    return dict(summary_bytes=len(raw(163)),overview_bytes=len(raw(162)),
        overview_sha256=sha256(raw(162)).hexdigest(),weak_fd=b['weak_fd_pairs'],pairs=b['fd_pairs'],
        reported_critic_cases=ctx['journal_records'],proof=proof(obj(199),obj(202)))

if __name__=='__main__':
    import subprocess
    root=sys.argv[1]
    d=json.loads((ROOT/'main_delta_42.json').read_bytes())
    need(audit.offline(root,d['ranges'])==d['findings'],'endpoints')
    result=check_range(lambda k:subprocess.check_output(['git','cat-file','blob',k],cwd=root))
    print(json.dumps(result,sort_keys=True,indent=2))
