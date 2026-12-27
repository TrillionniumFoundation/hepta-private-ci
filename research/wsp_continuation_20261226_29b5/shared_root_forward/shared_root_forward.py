"""Source-bound, single-query prefix sharing for the frozen E6 root graph.
No sampling, evaluation-law, endpoint, or persistent cross-query cache API.
"""
import ast,copy,hashlib,json,time
from collections import Counter

DEPLOY_PIN=(4445,'c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26')
LABELS=('b17','ball_direct','ball_adam','full_mlp_adam')

def need(value,message):
    if not value:raise ValueError(message)
def dump(node):return ast.dump(node,include_attributes=False)
def expression(text):return ast.parse(text,mode='eval').body
def wire(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def bind_helpers(policies):
    """Capture existing tanh without changing its order.

    Normalized transformed ASTs must equal the original AST. This establishes
    syntactic substitutions only, not arbitrary BLAS numerical behavior.
    """
    raw=policies.source['reference/joint_deploy.py']
    need((len(raw),hashlib.sha256(raw).hexdigest())==DEPLOY_PIN,'ORIGINAL_DEPLOY_SOURCE')
    tree=ast.parse(raw,filename='joint_deploy.py')
    classes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='NumpyPolicy']
    need(len(classes)==1,'ORIGINAL_POLICY_CLASS')
    methods=[n for n in classes[0].body if isinstance(n,ast.FunctionDef) and n.name=='predict']
    need(len(methods)==1,'ORIGINAL_PREDICT_METHOD')
    original=methods[0]
    need([a.arg for a in original.args.args]==['self','public','state'] and len(original.body)==5,'ORIGINAL_METHOD_SHAPE')
    template=ast.parse('''def predict(self, public, state):
    mass, bank, pub = self.represent(public, state)
    n = self.network
    out = n["w2"] @ np.tanh(n["w1"] @ np.r_[pub, mass, bank]+n["b1"])+n["b2"]
    p = float(self.sigmoid(out[3]))
    return dict(q=[0., *out[:3].tolist(), 1-2*p, 2*p-1], belief=p, mass=mass.tolist(), bank=bank.tolist(), logit=float(out[3]))
''').body[0]
    need(dump(original)==dump(template),'AUDITED_EXACT_ORIGINAL_AST')
    enc=copy.deepcopy(original.body[2].value.left.right)
    capture=copy.deepcopy(original);capture.name='captured_parent_predict'
    capture.body[2].value.left.right=ast.NamedExpr(target=ast.Name(id='_shared_hidden',ctx=ast.Store()),value=copy.deepcopy(enc))
    capture.body[-1].value=ast.Tuple(elts=[copy.deepcopy(original.body[-1].value),expression('(mass, bank, pub, _shared_hidden)')],ctx=ast.Load())
    normalize=copy.deepcopy(capture);normalize.name='predict'
    need(isinstance(normalize.body[2].value.left.right,ast.NamedExpr),'ONLY_NAMED_CAPTURE')
    normalize.body[2].value.left.right=normalize.body[2].value.left.right.value
    normalize.body[-1].value=normalize.body[-1].value.elts[0]
    need(dump(normalize)==dump(original),'PARENT_AST_RECONSTRUCTION')
    children=[];proof={}
    for name,share_hidden in (('shared_belief_predict',True),('shared_representation_predict',False)):
        node=copy.deepcopy(original);node.name=name;node.args.args.append(ast.arg(arg='_cached'))
        node.body[0].value=expression('_cached[:3]')
        if share_hidden:node.body[2].value.left.right=expression('_cached[3]')
        normalized=copy.deepcopy(node);normalized.name='predict';normalized.args.args.pop()
        normalized.body[0].value=copy.deepcopy(original.body[0].value)
        if share_hidden:normalized.body[2].value.left.right=copy.deepcopy(enc)
        need(dump(normalized)==dump(original),'CHILD_AST_RECONSTRUCTION')
        children.append(node);proof[name]={'normalized_original_AST_equal':True,'representation_substitution':True,'hidden_substitution':share_hidden}
    namespace=dict(policies.actors['e6'].predict.__func__.__globals__)
    compiled=ast.fix_missing_locations(ast.Module(body=[capture]+children,type_ignores=[]))
    exec(compile(compiled,'source-bound-shared-root-predict','exec'),namespace)
    proof.update(original_deploy={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
       original_predict_AST_sha256=hashlib.sha256(dump(original).encode()).hexdigest(),
       transformed_AST_sha256=hashlib.sha256(dump(compiled).encode()).hexdigest(),
       parent_capture_restores_original_AST=True,parent_uses_named_expression_in_original_expression=True,
       original_class_predict_and_represent_unmodified=True,head_matmul_shape=[4,48],
       no_scalar_dot_or_matmul_reassociation=True,no_universal_machine_float_proof=True)
    return (namespace['captured_parent_predict'],namespace['shared_belief_predict'],namespace['shared_representation_predict']),proof

class RootGraph:
    def __init__(self,policies,mode,helpers,scope_function):
        need(mode in ('unshared','shared'),'TWO_FIXED_IMPLEMENTATIONS')
        self.p=policies;self.mode=mode;self.helpers=helpers;self.scope=scope_function
        self.counts=Counter();self.method_ids={l:(a.predict.__func__,a.represent.__func__) for l,a in policies.actors.items()}
        parent=policies.actors['e6'];self.shared_identity={}
        for label in LABELS:
            actor=policies.actors[label]
            need(policies.before[label]['core_arrays']==policies.before['e6']['core_arrays'] and policies.before[label]['tables']==policies.before['e6']['tables'],'ACTUAL_PHYSICAL_ARRAY_WORDS')
            same=all(actor.network[k].tobytes(order='C')==parent.network[k].tobytes(order='C') for k in ('w1','b1'))
            need(same==(label!='full_mlp_adam'),'EXACT_DECLARED_SHARED_ENCODER')
            self.shared_identity[label]={'representation_identity_checked':True,'encoder_words_identical':same}
    def _call(self,label,public,state,cache=None):
        before_public,before_state=wire(public),wire(state)
        need(self.p.fenv.observe()['controls']==self.p.controls,'FENV_BEFORE_EVERY_PREDICTION')
        name=self.mode+'_'+label;self.counts[name+'_attempts']+=1
        cpu,wall=time.process_time_ns(),time.monotonic_ns()
        if self.mode=='unshared':result=self.p.actors[label].predict(public,state)
        elif label=='e6':result=self.helpers[0](self.p.actors[label],public,state)
        elif label=='full_mlp_adam':result=self.helpers[2](self.p.actors[label],public,state,cache)
        else:result=self.helpers[1](self.p.actors[label],public,state,cache)
        c,w=time.process_time_ns()-cpu,time.monotonic_ns()-wall
        self.counts[name+'_CPU_ns']+=c;self.counts[name+'_wall_ns']+=w;self.counts[name+'_returns']+=1
        self.counts['full_prediction_outputs']+=1;self.counts['original_4x48_head_invocations_source_bound']+=1
        if self.mode=='unshared' or label=='e6':self.counts['representation_invocations_source_bound']+=1
        if self.mode=='unshared' or label in ('e6','full_mlp_adam'):self.counts['encoder_invocations_source_bound']+=1
        need(self.p.fenv.observe()['controls']==self.p.controls,'FENV_AFTER_EVERY_PREDICTION')
        need(wire(public)==before_public and wire(state)==before_state,'EACH_PREDICTION_INPUT_UNCHANGED')
        return result
    def forward(self,public,requested=LABELS):
        need(type(requested) is tuple and len(set(requested))==len(requested) and all(x in LABELS for x in requested),'FROZEN_WORKLOAD')
        self.p.interfaces.ctx.validate_public(public);state=self.p.interfaces.ctx.initial(public)
        need(state['tick']==0 and state['charges']==0. and state['history']==[] and state['terminal'] is False,'ORIGINAL_INITIAL_STATE')
        mask=self.p.legal(public,state);cache=None
        if self.mode=='shared':parent,cache=self._call('e6',public,state)
        else:parent=self._call('e6',public,state)
        action=self.p.choose(parent,mask);scope=self.scope(public)
        predictions={'e6':parent};sides={l:action for l in requested}
        cache_before=None
        if cache is not None:
            need(type(cache) is tuple and len(cache)==4,'CACHE_EXTENT')
            for x,n in zip(cache,(33,9,43,48)):
                need(type(x) is self.p.np.ndarray and x.shape==(n,) and x.dtype.str=='<f8' and x.flags.c_contiguous,'CACHE_AXIS_AND_DTYPE')
            cache_before=tuple(x.tobytes(order='C') for x in cache)
        if scope and action in (4,5):
            for label in requested:
                value=self._call(label,public,state,cache);predictions[label]=value
                sides[label]=4 if value['q'][4]>value['q'][5] else 5 if value['q'][5]>value['q'][4] else action
        if cache is not None:
            need(cache_before==tuple(x.tobytes(order='C') for x in cache),'CACHE_WORDS_UNCHANGED_BY_CHILDREN')
        self.counts['graph_queries']+=1
        if action in (4,5):self.counts['parent_SUBMIT_queries']+=1
        else:self.counts['parent_non_SUBMIT_queries']+=1
        return {'scope':scope,'parent_action':action,'sides':sides,'predictions':predictions,'state':state,'legal':[i for i,x in enumerate(mask) if x],
          'cache_identity':None if cache is None else {'bytes':sum(map(len,cache_before)),'sha256':hashlib.sha256(b''.join(cache_before)).hexdigest()}}
    def verify_method_identity(self):
        need(all((a.predict.__func__,a.represent.__func__)==self.method_ids[l] for l,a in self.p.actors.items()),'ORIGINAL_METHODS_UNMODIFIED')
        return True
