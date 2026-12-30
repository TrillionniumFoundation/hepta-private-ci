"""Discharge the archived HIA refinement queries by a conservative product abstraction."""
from pathlib import Path
from hashlib import sha256,sha1
from ctypes import CDLL,c_char_p,c_void_p
import sys,json,re,subprocess
HERE=Path(__file__).resolve().parent
META=[
 [
  "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/qualification/queries/00-caller_contract_nonvacuous.smt2",
  "b27984202c051f131d7e7c6c5daa6cf2482f24b5",
  "088dbc8f1c236bb887dccc6f0ce750250570e9b8aee9c29ead77080eeb59fb6f",
  "sat"
 ],
 [
  "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/qualification/queries/01-machine_memory_access_bounds.smt2",
  "83e25fb40f03df3a56642c393f1aa71362e0ee39",
  "6bd7adeec0b1bcdc7f8ac2641aa29cf8a0eb17f54f6e6b110cf88f2e2a200e83",
  "unsat"
 ],
 [
  "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/qualification/queries/02-sysv_stack_alignment_and_preservation.smt2",
  "ffee01f6b0436bc0c5a3f087628d7faeea3d5eda",
  "fb6ab197c9a1119d1ca4d7237185fa09c2a27d930bfa9ee044c4728d42eef243",
  "unsat"
 ],
 [
  "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/qualification/queries/03-all_inputs_reach_a_terminal_model_outcome.smt2",
  "57388a970afea7e4a08a982de0663413f7e8011c",
  "a1300e6b82acc3e7ee1fbb61aa1a9080beb73cecd3012e64cce86da0b9499f80",
  "unsat"
 ],
 [
  "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/qualification/queries/04-core_to_final_image_return_abort_and_caller_bytes.smt2",
  "69ec5d02116bcc22622f604ab48495f830eb69b4",
  "c94e24bbe4dfe5f17bebb93be6a4a4b930a88451caf14210b7d022a2cb02243a",
  "unsat"
 ]
]

def check(ok,what):
    if not ok:raise ValueError(what)

def parse(s):
    stack=[[]]
    for tok in re.findall(r'\(|\)|[^()\s]+',s):
        if tok=='(':stack.append([])
        elif tok==')':
            check(len(stack)>1,'scope')
            t=tuple(stack.pop())
            stack[-1].append(t)
        else:stack[-1].append(tok)
    check(len(stack)==1,'balance')
    return stack[0]

def fmt(t):
    if isinstance(t,str):return t
    return '('+' '.join(map(fmt,t))+')'

def width(t):
    # Products used as cut points must be ground over global 64-bit input words.
    if isinstance(t,str):
        if re.fullmatch('abi_word_[0-4]',t):return 64
        if re.fullmatch('#x[0-9a-f]+',t):return 4*(len(t)-2)
        if re.fullmatch('#b[01]+',t):return len(t)-2
        raise ValueError('free or local symbol '+t)
    check(len(t)>=3,'arity')
    ws=list(map(width,t[1:]))
    if t[0]=='concat':return sum(ws)
    check(t[0] in ('bvmul','bvadd') and len(set(ws))==1,'type')
    return ws[0]

def abstract(s):
    forms=parse(s)
    check(forms[-1]==('check-sat',) and all(x[0] in ('declare-fun','assert') for x in forms[:-1]),'script')
    check('prod_cut_' not in s,'freshness')
    cuts={}
    names={}
    def visit(t):
        if isinstance(t,str):return t
        if t and t[0]=='bvmul':
            k=names.setdefault(t,'prod_cut_'+str(len(names)))
            if k not in cuts:cuts[k]=[width(t),0,t]
            cuts[k][1]+=1
            return k
        return tuple(map(visit,t))
    body=list(map(visit,forms))
    def subst(t):
        if isinstance(t,str):return cuts[t][2] if t in cuts else t
        return tuple(map(subst,t))
    decl=['(declare-fun '+k+' () (_ BitVec '+str(w)+'))' for k,(w,count,t) in cuts.items()]
    text='\n'.join(decl+list(map(fmt,body)))+'\n'
    check(list(map(subst,parse(text)[len(decl):]))==forms,'lossless substitution')
    check('bvmul' not in text,'remaining product')
    return text,[(k,w,count,fmt(t)) for k,(w,count,t) in cuts.items()]

def library():
    lib=CDLL('libz3.so.4')
    def bind(n,res,args):
        f=getattr(lib,'Z3_'+n)
        f.restype=res
        f.argtypes=args
        return f
    bind('mk_config',c_void_p,[])
    bind('mk_context',c_void_p,[c_void_p])
    bind('set_param_value',None,[c_void_p,c_char_p,c_char_p])
    bind('del_config',None,[c_void_p])
    bind('del_context',None,[c_void_p])
    bind('eval_smtlib2_string',c_char_p,[c_void_p,c_char_p])
    bind('get_full_version',c_char_p,[])
    return lib

def solve(q):
    z=library()
    cfg=z.Z3_mk_config()
    z.Z3_set_param_value(cfg,b'timeout',b'15000')
    ctx=z.Z3_mk_context(cfg)
    z.Z3_del_config(cfg)
    try:
        return z.Z3_eval_smtlib2_string(ctx,q.encode()).decode().strip()
    finally:z.Z3_del_context(ctx)

def source(folder,i):
    n,o,w,e=META[i]
    b=(folder/n).read_bytes()
    check(sha1(b'blob %d\0'%len(b)+b).hexdigest()==o and sha256(b).hexdigest()==w,'pinned query')
    return b.decode()

def run(folder):
    rows=[]
    for i,(name,oid,h,expect) in enumerate(META):
        s=source(folder,i)
        q,cuts=abstract(s)
        if expect=='sat':
            check(not cuts,'sat requires original')
        actual=solve(q if cuts else s)
        check(actual==expect,'obligation '+str(i)+' '+actual)
        rows.append(dict(index=i,expected=expect,observed=actual,cut_terms=cuts,
                         solver_input_sha256=sha256((q if cuts else s).encode()).hexdigest()))
    return dict(rows=rows,solver=library().Z3_get_full_version().decode(),
                rederived_from_binary=False,original_runner_overwritten=False)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
