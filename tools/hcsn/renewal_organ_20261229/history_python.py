"""Pinned, offline, AST-only review of historical HCSN Python blobs.

python3 -I -B history_python.py pending_hcsn_python.json hcsn_scan review.json --limit 1200
Use --limit 8702 for the full queue, or --start 1201 --limit 1200 for another slice.
No candidate source is imported, evaluated, executed or provided to subprocesses.
Rows use one-based queue positions and lines. The queue binds paths and selected tips.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import sys
import warnings

QUEUE = '8366cfa2f89796c76138de663987989c722b312e29c2adf6e52a6d06860af1e1'
TOTAL = 8702
OBJECT = re.compile(r'[0-9a-f]{40}')
HIA = re.compile(r'(?:^|[_.])(?:hia[0-9]*|hiaasm|rolehia|qhia|hiamain|hiaagentservice)(?:$|[_.])', re.I)
HIA_CALL = {'assemble_program', 'emit_program_machine', 'hia_main', 'query_hia'}
DIRECT = {'direct_weights','literal_weights','manual_weights','handwritten_weights',
          'handcrafted_weights','write_direct_weights','make_direct_weights','direct_weight_edit'}
PROPOSE = {'propose','propose_edit','propose_from_saved_errors','stage_edit','propose_update','propose_weights'}
ADMIT = {'accept','adopt','accept_edit','accept_candidate','adopt_candidate','commit_edit'}
EDIT = {'edit','hard_edit','local_edit','protected_edit','ridge_edit','strict_preservation_edit',
        'exact_edit','protected_head_edit','solve_protected_edit','minimum_norm_edit','edit_weights',
        'self_edit','self_update','write_weights','apply_edit'}
UNDO = {'rollback','undo','revert','restore'}
KEEP = re.compile(r'(?:^|_)(?:retain(?:ed|ing)?|preserv(?:e|ed|ation)|protect(?:ed)?|replay|retention)(?:_|$)')
PARAM = re.compile(r'^(?:self\.|cls\.)?_*(?:w|W|weights?|theta|coefficients|parameters?|params?|bias|kernel|delta|matrix|tensors?)$')
API = {'pyautogui','pynput','uiautomator','uiautomator2','appium','adbutils','playwright',
       'selenium','pywinauto','pygetwindow','pyautogui','win32api','win32gui','xdotool','pyadb','airtest'}
OS_COMMANDS = {'adb','adb.exe','xdotool','ydotool','xte','osascript','screencapture','sendevent','input'}
PROCESS = {'subprocess.run','subprocess.call','subprocess.Popen','subprocess.check_output',
           'subprocess.check_call','os.system','os.popen','asyncio.create_subprocess_exec',
           'asyncio.create_subprocess_shell'}
OPTIM = {'sgd','adam','adamw','adamax','adagrad','rmsprop','lbfgs','adadelta','sparseadam'}
VISIT_DEF = (ast.FunctionDef,ast.AsyncFunctionDef)
QUAL = re.compile(r'(?:^|/)(?:test[^/]*|qualify[^/]*|verify[^/]*|.*(?:_test|_tests))\.py$|/tests?/',re.I)


def sha(b):
    return sha256(b).hexdigest()


def require(ok,why):
    if not ok:
        raise ValueError(why)


def pack(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()


def verified(cache,b,j):
    path=cache/b
    require(path.is_file() and not path.is_symlink(),f'row {j} missing or not a regular blob')
    raw=path.read_bytes()
    git=sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    require(git==b,f'row {j} Git ID mismatch')
    return raw


def dotted(node):
    # Give up on dynamic receivers. Method suffixes on dynamic receivers are
    # usable as loose evidence only, never as resolved identifiers.
    parts=[]
    while isinstance(node,ast.Attribute):
        parts.append(node.attr)
        node=node.value
    if isinstance(node,ast.Name):
        parts.append(node.id)
    elif parts:
        parts.append('?')
    return '.'.join(reversed(parts))


def lhs(node):
    if isinstance(node,(ast.Tuple,ast.List)):
        for sub in node.elts:
            yield from lhs(sub)
    else:
        indexed=isinstance(node,ast.Subscript)
        while isinstance(node,ast.Subscript):
            node=node.value
        yield dotted(node),indexed


def command_name(node):
    if isinstance(node,(ast.Tuple,ast.List)) and node.elts:
        node=node.elts[0]
    if isinstance(node,ast.Constant) and isinstance(node.value,str):
        word=node.value.split(maxsplit=1)
        if word:
            return word[0].replace('\\','/').rsplit('/',1)[-1].lower()
    return None


class Scope:
    def __init__(self,kind,name,line,owner):
        self.kind=kind
        self.name=name
        self.line=line
        self.owner=owner
        self.defs=defaultdict(list)
        self.calls=[]
        self.local={}
        self.tags={}

    def mark(self,tag,line):
        if tag not in self.tags or line<self.tags[tag]:
            self.tags[tag]=line


class Review(ast.NodeVisitor):
    def __init__(self,tree):
        self.root=Scope('module','',0,None)
        self.here=self.root
        self.scopes=[self.root]
        self.aliases=defaultdict(set)
        self.totals=Counter()
        self.visit(tree)
        self.resolve()

    def mark(self,tag,node):
        self.here.mark(tag,node.lineno)

    def ident(self,name,node):
        low=name.lower()
        if 'hia' in low and HIA.search(low):
            self.mark('hia_id',node)
        if 'theta' in low or 'θ' in low:
            self.mark('theta_id',node)
        if 'pft' in low or 'parameter_field' in low or 'parameterfield' in low:
            self.mark('pft_id',node)
        if KEEP.search(low):
            self.mark('preservation_id',node)
        if low in {'self_edit','self_editing','self_update','self_improvement','self_repair','self_modify'}:
            self.mark('self_edit_id',node)

    def visit_Name(self,node):
        self.ident(node.id,node)

    def visit_Attribute(self,node):
        self.ident(node.attr,node)
        self.visit(node.value)

    def visit_Import(self,node):
        for a in node.names:
            if a.asname:
                self.aliases[a.asname].add(a.name)
            self.imported(a.name,node)

    def visit_ImportFrom(self,node):
        for a in node.names:
            name=(node.module+'.' if node.module else '')+a.name
            if a.name!='*':
                self.aliases[a.asname or a.name].add(name)
            self.imported(name,node)

    def imported(self,name,node):
        if HIA.search(name):
            self.mark('hia_import',node)
        if name.split('.')[0] in API:
            self.mark('device_api_import',node)
        self.ident(name,node)

    def enter(self,kind,node):
        parent=self.here
        name=node.name if kind!='lambda' else ''
        self.ident(name,node)
        child=Scope(kind,name,node.lineno,parent)
        self.scopes.append(child)
        self.here=child
        self.totals[kind+'_defs']+=1
        if name:
            parent.defs[name].append(child)
        low=name.lower()
        for tag,items in (('direct_factory_def',DIRECT),('proposal_def',PROPOSE),('admission_def',ADMIT),
                          ('edit_def',EDIT),('undo_def',UNDO),('split_def',{'split','divide'}),
                          ('differentiate_def',{'differentiate','differentiate_cell'}),
                          ('feedback_def',{'evolve','feedback','propose_from_saved_errors'})):
            if kind=='function' and low in items:
                self.mark(tag,node)
        # Count body expressions only, not decorators, parameter defaults or annotations.
        if kind=='lambda':
            self.visit(node.body)
        else:
            for stmt in node.body:
                self.visit(stmt)
        self.here=parent

    def visit_FunctionDef(self,node):
        self.enter('function',node)

    visit_AsyncFunctionDef=visit_FunctionDef

    def visit_ClassDef(self,node):
        self.enter('class',node)

    def visit_Lambda(self,node):
        self.enter('lambda',node)

    def visit_Constant(self,node):
        if type(node.value) in (int,float,complex):
            self.mark('numeric_literal',node)

    def assignment(self,node,targets):
        for target in targets:
            for name,indexed in lhs(target):
                if name.startswith(('self.','cls.')):
                    self.mark('instance_write',node)
                if PARAM.fullmatch(name):
                    self.mark('parameter_name_write',node)
                    if indexed:
                        self.mark('parameter_index_write',node)
        self.generic_visit(node)

    def visit_Assign(self,node):
        self.assignment(node,node.targets)

    def visit_AnnAssign(self,node):
        if node.value is not None:
            self.assignment(node,[node.target])

    def visit_AugAssign(self,node):
        self.assignment(node,[node.target])

    def visit_Call(self,node):
        name=dotted(node.func)
        self.here.calls.append((name,node))
        self.totals['call_sites']+=1
        self.generic_visit(node)

    def classify_call(self,s,name,node):
        root,sep,tail=name.partition('.')
        mods=self.aliases.get(root,())
        full=next(iter(mods))+sep+tail if len(mods)==1 else name
        low=full.lower()
        key=low.rsplit('.',1)[-1]
        def mark(tag):
            s.mark(tag,node.lineno)
        if HIA.search(full):
            mark('hia_named_call')
        if key in HIA_CALL:
            mark('assembly_call')
        if full in {'ctypes.CDLL','ctypes.PyDLL','ctypes.cdll.LoadLibrary','ctypes.WinDLL'}:
            mark('native_load_call')
        if '.linalg.' in low and key in {'lstsq','solve','pinv','svd','qr','cholesky','eigh'}:
            mark('linear_solver_call')
        if key in PROPOSE:
            mark('proposal_call')
        if key in ADMIT:
            mark('admission_call')
        if key in EDIT:
            mark('edit_call')
        if key in UNDO:
            mark('undo_call')
        if key=='backward' or low.endswith('.autograd.grad'):
            mark('backward_call')
        if key in OPTIM and ('.optim.' in low or '.optimizers.' in low):
            mark('optimizer_ctor')
        if key=='step' and re.search(r'(^|\.)(?:opt|optim|optimizer|[a-z]+_optimizer)\.step$',low):
            mark('optimizer_step_call')
        if key in {'fit','fit_transform','partial_fit','train','train_step'}:
            mark('fit_train_call')
        if key in {'cuda','is_available','get_device_name','device_count','synchronize'} and ('cuda' in low or key=='cuda'):
            mark('cuda_call')
        if full.split('.')[0] in API:
            mark('device_api_call')
        if full in PROCESS:
            mark('process_call')
            if node.args and command_name(node.args[0]) in OS_COMMANDS:
                mark('literal_device_command_call')

    def resolve(self):
        # Name matches, never proof of binding under monkey-patching, imports,
        # inheritance, shadowing, conditional definitions or dynamic dispatch.
        for s in self.scopes:
            for name,node in s.calls:
                self.classify_call(s,name,node)
                candidates=[]
                if name and '.' not in name:
                    candidates=self.root.defs.get(name,[])
                elif (s.kind=='function' and s.owner.kind=='class' and
                      name.startswith(('self.','cls.')) and name.count('.')==1):
                    candidates=s.owner.defs.get(name.split('.')[1],[])
                if len(candidates)!=1 or candidates[0].kind!='function':
                    continue
                callee=candidates[0]
                s.local.setdefault(callee,node.lineno)
                self.totals['local_matched_call_sites']+=1
            self.totals['local_distinct_edges']+=len(s.local)
            if s.kind=='class':
                methods=set(s.defs)
                if methods&PROPOSE and methods&ADMIT:
                    s.mark('class_proposal_admission',s.line)
                if methods&{'split','divide'} and methods&{'differentiate','differentiate_cell'}:
                    s.mark('class_split_differentiate',s.line)
        self.edges=[]
        for s in self.scopes:
            if s.kind!='function':
                continue
            t=s.tags
            if 'direct_factory_def' in t and 'parameter_name_write' in t and 'numeric_literal' in t:
                s.mark('factory_numbers_parameter_write',s.line)
            if 'backward_call' in t and 'optimizer_step_call' in t:
                s.mark('backward_optimizer_body',s.line)
            if 'proposal_call' in t and 'admission_call' in t:
                s.mark('proposal_admission_body',s.line)
            if 'admission_def' in t and 'instance_write' in t:
                s.mark('admission_instance_write',s.line)
            if 'proposal_def' in t and 'linear_solver_call' in t and 'preservation_id' in t:
                s.mark('proposal_solver_preservation_body',s.line)
            p=[n for n in s.local if n.name in PROPOSE]
            a=[n for n in s.local if n.name in ADMIT]
            if p and a:
                s.mark('local_proposal_admission',s.line)
            if p and 'admission_def' in t:
                s.mark('local_reproposal_in_admission',s.line)
            if (p and a) or (p and 'admission_def' in t):
                self.edges.extend([s.line,s.local[n],n.line] for n in p+a)
            if 'feedback_def' in t:
                if any(n.name=='gate' for n in s.local) and 'undo_call' in t:
                    s.mark('feedback_local_gate_undo_body',s.line)
                    self.edges.extend([s.line,s.local[n],n.line] for n in s.local if n.name=='gate')
        self.tags={}
        for s in self.scopes:
            for tag,ln in s.tags.items():
                if tag not in {'numeric_literal','instance_write'}:
                    self.tags[tag]=min(ln,self.tags.get(tag,ln))
        self.edges.sort()


def controls():
    cases=[
        ("# loss.backward()\ntext='adb'; text.split(); print('self.propose()');\n",
         set(),{'backward_call','proposal_call','literal_device_command_call','split_def'}),
        ("def split(data): return data[:1]\n",{'split_def'},{'class_split_differentiate'}),
        ("def f():\n    ext.propose(); ext.accept()\n",
         {'proposal_admission_body'},{'local_proposal_admission'}),
        ("class E:\n def propose(self): pass\n def accept(self): self.x=2\n"
         " def go(self): self.propose(); self.accept()\n",
         {'class_proposal_admission','local_proposal_admission','admission_instance_write'},set()),
        ("import subprocess as sp\nsp.run(['adb','devices'])\n",
         {'literal_device_command_call','process_call'},{'device_api_call'}),
        ("def f():\n    if False: loss.backward(); opt.step()\n",
         {'backward_optimizer_body'},set()),
        ("import torch as T\nT.cuda.is_available()\n",
         {'cuda_call'},{'device_api_call','backward_call'}),
    ]
    for i,(fixture,must,must_not) in enumerate(cases):
        got=set(Review(ast.parse(fixture)).tags)
        require(must<=got and not got&must_not,f'AST control {i}')
    return len(cases)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('queue',type=Path)
    ap.add_argument('cache',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--start',type=int,default=1)
    ap.add_argument('--limit',type=int,default=1200)
    args=ap.parse_args()
    raw=args.queue.read_bytes()
    require(sha(raw)==QUEUE,'unrecognized priority queue')
    rows=json.loads(raw)
    require(len(rows)==TOTAL==len({r[1] for r in rows}),'unique blobs')
    require(all(p.endswith('.py') and OBJECT.fullmatch(b) and z==0 and OBJECT.fullmatch(t)
                for p,b,z,t in rows),'queue schema')
    require(1<=args.start<=TOTAL and 1<=args.limit<=TOTAL-args.start+1,'out-of-range slice')
    selected=rows[args.start-1:args.start-1+args.limit]
    ctrl=controls()
    counts=Counter()
    totals=Counter()
    aux_counts=Counter()
    pairs=Counter()
    errors=[]
    examples=[]
    index=[]
    records=sha256()
    for j,(path,blob,_,tip) in enumerate(selected,args.start):
        data=verified(args.cache,blob,j)
        records.update(bytes.fromhex(blob)+sha256(data).digest())
        totals['git_verified']+=1
        totals['bytes']+=len(data)
        try:
            text=data.decode('utf-8-sig')
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter('always')
                tree=ast.parse(text,filename='<history>',mode='exec')
                totals['parser_warnings']+=len(notices)
            review=Review(tree)
        except (SyntaxError,ValueError,UnicodeError,RecursionError) as exc:
            errors.append([j,type(exc).__name__,getattr(exc,'lineno',None)])
            continue
        totals['ast_reviewed']+=1
        totals.update(review.totals)
        tags=review.tags
        counts.update(tags.keys())
        is_aux=bool(QUAL.search(path))
        if is_aux:
            totals['test_qualification_path']+=1
            aux_counts.update(tags.keys())
        for a,b in [('assembly_call','native_load_call'),('edit_def','linear_solver_call'),
                    ('edit_def','backward_call'),('edit_def','preservation_id'),
                    ('proposal_def','admission_def'),('proposal_def','linear_solver_call'),
                    ('backward_call','optimizer_step_call'),('proposal_def','backward_call'),
                    ('device_api_call','edit_def'),('class_split_differentiate','direct_factory_def')]:
            pairs[a+' & '+b]+=int(a in tags and b in tags)
        if review.edges:
            examples.append([j,review.edges])
        index.append((j,tags))
    vocabulary=sorted(counts)
    tag_id={name:i for i,name in enumerate(vocabulary)}
    per_blob=[[j,sorted([tag_id[k],v] for k,v in tags.items())] for j,tags in index]
    out=dict(schema=1,queue_sha256=QUEUE,queue_size=TOTAL,first_row=args.start,
             last_row=args.start+args.limit-1,rows=args.limit,
             script_sha256=sha(Path(__file__).read_bytes()),python=sys.version.split()[0],
             slice_canonical_sha256=sha(pack(selected)),
             raw_binding_sha256=records.hexdigest(),
             raw_binding_format='sha256(concat(binary_git_sha1 || binary_sha256(content)) in queue order)',
             representative_tips=len({r[-1] for r in selected}),controls=ctrl,totals=totals,
             objects_by_tag=counts,aux_path_objects_by_tag=aux_counts,
             cooccurring_in_same_blob=pairs,
             ast_errors_rank_class_line=errors,
             local_edges_rank_caller_call_callee=examples,
             tag_names_zero_based=vocabulary,first_witness_rank_tag_line=per_blob,
             status='static syntax only; no execution, runtime coverage, causal or authority claims')
    args.output.write_bytes(pack(out)+b'\n')
    print(json.dumps({k:out[k] for k in ['script_sha256','totals','objects_by_tag',
                       'cooccurring_in_same_blob','local_edges_rank_caller_call_callee',
                       'ast_errors_rank_class_line']},indent=2,sort_keys=True))


if __name__=='__main__':
    main()
