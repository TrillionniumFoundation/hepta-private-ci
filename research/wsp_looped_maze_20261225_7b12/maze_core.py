"""Finite maze fixtures, independent BFS and declared arithmetic ablations.

The layer equations follow the MIT-licensed LoopedWSP run_grid.py at ced6af4.
This module never imports a non-maze task or performs any optimization.
"""
import hashlib,json,random
from collections import deque
import numpy as np

CHARSET='# SGo'
DIRECTIONS=((1,0),(0,-1),(0,1),(-1,0))

def array_identity(weights):
    h=hashlib.sha256()
    for key in sorted(weights):
        a=np.ascontiguousarray(weights[key]);h.update(key.encode()+b'\0'+a.dtype.str.encode()+b'\0')
        h.update(json.dumps(list(a.shape)).encode()+b'\0'+a.tobytes())
    return h.hexdigest()

def generated(side,seed):
    rng=random.Random(seed);g=[['#']*side for _ in range(side)];stack=[(1,1)];g[1][1]=' '
    while stack:
        r,c=stack[-1]
        options=[(r+dr,c+dc) for dr,dc in ((2,0),(-2,0),(0,2),(0,-2))
                 if 0<r+dr<side-1 and 0<c+dc<side-1 and g[r+dr][c+dc]=='#']
        if not options:stack.pop();continue
        r2,c2=rng.choice(options);g[(r+r2)//2][(c+c2)//2]=g[r2][c2]=' ';stack.append((r2,c2))
    for _ in range(side):g[rng.randrange(1,side-1)][rng.randrange(1,side-1)]=' '
    g[1][1]='S';g[side-2][side-2]='G'
    return [''.join(x) for x in g]

def fixtures():
    out=[{'name':f'dfs_{n}_{seed}','rows':generated(n,seed)} for n in (7,11,15) for seed in (11,23,47)]
    g=[list('#'*7)]+[list('#'+' '*5+'#') for _ in range(5)]+[list('#'*7)]
    g[1][1]='S';g[5][5]='G';out.append({'name':'open_ties_7','rows':[''.join(x) for x in g]})
    g=[['#']*15 for _ in range(15)]
    for i,r in enumerate(range(1,14,2)):
        for c in range(1,14):g[r][c]=' '
        if r+1<14:g[r+1][13 if i%2==0 else 1]=' '
    g[1][1]='S';g[13][13]='G';out.append({'name':'serpentine_15','rows':[''.join(x) for x in g]})
    g=[['#']*7 for _ in range(7)];g[1][1]='S';g[1][2]='G'
    out.append({'name':'adjacent_7','rows':[''.join(x) for x in g]})
    stress=[]
    for n in (31,127):
        g=[['#']*n for _ in range(n)]
        for r in range(n-6,n-1):
            for c in range(n-6,n-1):g[r][c]=' '
        g[n-6][n-6]='S';g[n-2][n-2]='G'
        stress.append({'name':f'offset_patch_{n}','rows':[''.join(x) for x in g]})
    return out,stress

def independent_bfs(rows):
    n=len(rows)
    if any(len(row)!=n or any(x not in '# SG' for x in row) for row in rows):raise ValueError('SQUARE_MAZE_REQUIRED')
    flat=''.join(rows)
    if flat.count('S')!=1 or flat.count('G')!=1:raise ValueError('UNIQUE_ENDPOINTS')
    start=divmod(flat.index('S'),n);goal=divmod(flat.index('G'),n)
    parent={start:None};queue=deque([start])
    while queue:
        p=queue.popleft()
        if p==goal:break
        for dr,dc in DIRECTIONS:
            q=(p[0]+dr,p[1]+dc)
            if 0<=q[0]<n and 0<=q[1]<n and rows[q[0]][q[1]]!='#' and q not in parent:
                parent[q]=p;queue.append(q)
    if goal not in parent:return {'reachable':False,'distance':None,'canonical_rows':None}
    path=[];p=goal
    while p is not None:path.append(p);p=parent[p]
    answer=[list(row) for row in rows]
    for r,c in path[1:-1]:answer[r][c]='o'
    return {'reachable':True,'distance':len(path)-1,'canonical_rows':[''.join(row) for row in answer]}

def independent_check(rows,answer,oracle):
    n=len(rows)
    if answer is None or len(answer)!=n or any(len(r)!=n for r in answer):return {'valid':False,'shortest':False,'canonical':False}
    flat=''.join(rows);s=divmod(flat.index('S'),n);g=divmod(flat.index('G'),n)
    preserve=all(a==b or (a==' ' and b=='o') for row,out in zip(rows,answer) for a,b in zip(row,out))
    marked={(r,c) for r,row in enumerate(answer) for c,x in enumerate(row) if x in 'SGo'}
    adjacent=lambda p:[(p[0]+a,p[1]+b) for a,b in DIRECTIONS if (p[0]+a,p[1]+b) in marked]
    valid=preserve and all(len(adjacent(p))==(1 if p in (s,g) else 2) for p in marked)
    reached={s};queue=deque([s])
    while queue:
        for q in adjacent(queue.popleft()):
            if q not in reached:reached.add(q);queue.append(q)
    valid=valid and reached==marked and g in reached
    return {'valid':bool(valid),'shortest':bool(valid and len(marked)-1==oracle['distance']),
            'canonical':answer==oracle['canonical_rows']}

def edited_weights(original,arm):
    W={k:np.asarray(v,dtype=arm['dtype']).copy() for k,v in original.items()}
    name=arm['name']
    if name=='no_buffer_reset':W['L0.W2'][46:86,:]=0
    elif name=='no_pointer_reset':W['L0.W2'][30:38,:]=0
    elif name=='buffer_reset_repaired':
        W['L0.W2'][46:86,:]=0;W['L0.W2'][46:86,:]=original['L0.W2'][46:86,:]
        if array_identity(W)!=array_identity(original):raise ValueError('WEIGHT_ROUNDTRIP_FAILED')
    elif name=='block_relative_noise_1e-4':
        rng=np.random.Generator(np.random.PCG64(20261226))
        for k in sorted(W):
            if k.startswith('L0.'):
                draw=rng.standard_normal(W[k].shape);mask=W[k]!=0
                W[k][mask]*=1.+arm['noise_relative_sigma']*draw[mask]
    return W

def solve(W,rows,arm,case_index,loop_cap=None):
    dtype=np.dtype(arm['dtype']);scalar=dtype.type;n=len(rows);r,c=np.divmod(np.arange(n*n),n)
    ch=np.array([CHARSET.index(x) for row in rows for x in row]);h=W['emb.row'][r]+W['emb.col'][c]+W['emb.char'][ch]
    dr,dc=np.meshgrid(np.arange(-2,3),np.arange(-2,3),indexing='ij')
    rr,cc=r[:,None]+dr.ravel()[None],c[:,None]+dc.ravel()[None];inside=(rr>=0)&(rr<n)&(cc>=0)&(cc<n)
    nb=np.where(inside,rr*n+cc,0);limit=loop_cap if loop_cap is not None else arm.get('loop_cap',2*n*n)
    if limit=='side':limit=n
    noise=arm.get('noise_uniform_bound',0.);rng=np.random.Generator(np.random.PCG64(20261225+case_index))
    max_buffer=0.;max_boolean=0.;max_absolute=float(np.abs(h).max());dtype_ok=True;stable_at=None;failure=None
    for t in range(1,limit+1):
        Q,K,V=h@W['L0.Wq'],h@W['L0.Wk'],h@W['L0.Wv'];outs=[];q0=v0=0
        for _ in range(4):
            s=np.einsum('id,ijd->ij',Q[:,q0:q0+8],K[nb,q0:q0+8])/np.sqrt(scalar(8))
            s=np.where(inside,s,scalar(-np.inf));s=s-s.max(axis=1,keepdims=True);e=np.exp(s)
            a=e/e.sum(axis=1,keepdims=True);outs.append(np.einsum('ij,ijd->id',a,V[nb,v0:v0+8]));q0+=8;v0+=8
            dtype_ok=dtype_ok and s.dtype==dtype and e.dtype==dtype and a.dtype==dtype and outs[-1].dtype==dtype
        h2=h+np.hstack(outs)@W['L0.Wo']
        if noise:h2[:,15:35]+=(rng.uniform(-1.,1.,h2[:,15:35].shape)*noise).astype(dtype)
        hidden=np.maximum(h2@W['L0.W1']+W['L0.b1'],scalar(0.));h2=h2+hidden@W['L0.W2']+W['L0.b2']
        dtype_ok=dtype_ok and all(x.dtype==dtype for x in [h,Q,K,V,h2,hidden])
        if not np.isfinite(h2).all():failure='NONFINITE_STATE';break
        max_absolute=max(max_absolute,float(np.abs(h2).max()))
        max_buffer=max(max_buffer,float(np.abs(h2[:,15:35]).max()))
        b=h2[:,7:15];max_boolean=max(max_boolean,float(np.minimum(np.abs(b),np.abs(b-1)).max()))
        if max_absolute>1e12:failure='HIDDEN_MAGNITUDE_BOUND';break
        equal=np.array_equal(h2,h)
        if equal and stable_at is None:stable_at=t
        if equal and not noise:break
        h=h2
    answer=None
    if not failure:
        logits=h@W['out.W']+W['out.b'];dtype_ok=dtype_ok and logits.dtype==dtype
        ids=logits.argmax(axis=1);text=''.join(CHARSET[i] for i in ids);answer=[text[i*n:(i+1)*n] for i in range(n)]
    return answer,{'loops':t,'loop_cap':limit,'early_stop_allowed':not bool(noise),'first_equal_loop':stable_at,
                   'dtype':str(dtype),'all_intermediate_dtypes_correct':dtype_ok,'max_buffer_residual':max_buffer,
                   'max_boolean_deviation':max_boolean,'max_absolute_hidden':max_absolute,'numerical_failure':failure,
                   'final_state_sha256':hashlib.sha256(np.ascontiguousarray(h).tobytes()).hexdigest()}

def qualify_structure(W):
    if W['L0.W2'].shape!=(86,35):raise ValueError('EXPECTED_WRITTEN_SHAPE')
    for k in range(20):
        for offset,sgn in [(0,1.),(1,-1.)]:
            row=46+2*k+offset;column=W['L0.W1'][:,row];output=W['L0.W2'][row,:]
            expected=np.zeros(35);expected[15+k]=sgn
            if not np.array_equal(column,expected) or not np.array_equal(output,-expected) or W['L0.b1'][row]!=0:
                raise ValueError('EXACT_BUFFER_RESET_PATTERN')
    scalar_results=[]
    for dtype in [np.float32,np.float64]:
        x=np.array([-1e6,-1.,-0.,0.,1e-6,.01,.125,1.,1e6],dtype=dtype)
        y=x+np.maximum(-x,dtype(0))-np.maximum(x,dtype(0))
        scalar_results.append({'dtype':np.dtype(dtype).name,'all_reset_zero':bool(np.array_equal(y,np.zeros_like(y)))})
    if not all(x['all_reset_zero'] for x in scalar_results):raise ValueError('SCALAR_RESET_QUALIFICATION')
    cases,_=fixtures();adj=independent_bfs(cases[11]['rows']);tie=independent_bfs(cases[9]['rows'])
    if adj['distance']!=1 or tie['distance']!=8:raise ValueError('ORACLE_GOLDEN_DISTANCE')
    if tie['canonical_rows'][2][1]!='o' or tie['canonical_rows'][1][2]!=' ':raise ValueError('ORACLE_GOLDEN_TIE')
    return {'buffer_reset_units_verified':40,'scalar_reset':scalar_results,'independent_oracle_golden_cases':2,
            'original_weight_identity':array_identity(W)}
