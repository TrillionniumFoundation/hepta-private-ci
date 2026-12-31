"""Orthogonally compressed protected edit of the actual final hidden vector."""
from mass_prompts import Extension,np,need
from mass_lex import top,read,sha,report,Path,json
from joint_margin_dual import solve_joint_margin_edit
from clock_draw import save
BANK='3f19d422673899d806b3cb2bbf622db039d64a0da879269c8aad24318a5fb89b'
def digest(x):return sha(x.tobytes(order='C'))
def source(path,key,M):
    if key=='table':
        return np.eye(len(M)),M.T.copy().astype('<f4')
    b=(path/'mass_features.json').read_bytes()
    need(sha(b)==BANK,'bank')
    one=json.loads(b)[key]
    with np.load(path/(key+'.npz'),allow_pickle=False)as f:
        H=f['H'];U=f['U']
    need((digest(H),digest(U))==(one['matrix'],one['dct']),'hidden')
    return H,(M.T@U.T/(2048*.75665075)).astype('<f4')
def margin(scores,y):
    row=np.arange(len(y));z=scores.copy();z[row,y]=-np.inf
    return scores[row,y]-z.max(1)
def edit(H,parent,X,y,cut,target,guard=1/512):
    V=X@H
    A=np.vstack([H[:cut],V])
    B,R=np.linalg.qr(A.T,mode='reduced')
    need(np.min(abs(np.diag(R)))>.01 and B.shape[1]==len(A),'basis')
    q=np.eye(len(A),cut)
    W=parent.astype(float)
    sol=solve_joint_margin_edit(W@B,V@B,y,margins=target+guard,protected_basis=q)
    info=sol.diagnostics.copy()
    del info['wall_seconds']
    child=(W+sol.requested_delta@B.T).astype('<f4')
    diff=child.astype(float)-W
    old=H@W.T;new=H@child.astype(float).T
    drift=abs((new-old)[:cut]).max()
    strength=margin(X@new,y)
    direct=margin(V@child.astype(float).T,y)
    f32=margin(V.astype('<f4')@child.T,y)
    info.update(request=target,guard=guard,changed=int((W!=child).sum()),full_shape=child.shape,
        parent_digest=digest(parent),child_digest=digest(child),old_drift=float(drift),
        magnitude=float(np.linalg.norm(diff)),parent_min=float(margin(X@old,y).min()),
        realized_min=float(strength.min()),dense_min=float(direct.min()),cast_min=float(f32.min()),
        actual_drift=float(np.max(abs(H[:cut]@diff.T))),guarded=bool(min(strength.min(),direct.min(),f32.min())>=target
        and drift<=1e-5),requested_correct=int((top(X@new)==y).sum()))
    return child,info
def codes(H,W):
    f=H@W.astype(float).T
    q=np.rint(16*f)
    need(np.isfinite(q).all() and abs(q).max()<=32767,'Q4')
    return q.astype('<i2')
def develop(d,data,bank):
    lex=Extension();X,y=lex.queries()
    A=lex.batch([s for z in read(data,'dev','x')for s in z])
    T=np.array(read(data,'dev','y'))
    keep=read(data,'dev','keep')
    baseline=top(A@lex.M).reshape(-1,2)
    variants={}
    for key in ('table','0.1B','0.5B','1B'):
        H,W=source(bank,key,lex.M)
        before=codes(H,W)
        need(np.array_equal(before,16*lex.M),'origin')
        q={}
        for t in (4,12,24):
            child,rec=edit(H,W,X,y,lex.cut,t)
            C=codes(H,child)
            P=top(A@C).reshape(-1,2)
            q[t]=dict(info=rec,protected=bool(np.array_equal(before[:lex.cut],C[:lex.cut])),
                  code=digest(C),full=report(P,T,baseline),strict=report(P[keep],T[keep],baseline[keep]))
            print(key,t,rec['guarded'],q[t]['strict']['hits'],q[t]['strict']['loss'],rec['active_constraints'],flush=True)
        variants[key]=q
    save(d,'mass_reference.json',dict(rows=len(X),aliases=lex.stop-lex.cut,runs=variants))
