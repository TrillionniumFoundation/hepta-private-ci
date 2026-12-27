"""Prepare a separate 24-word routing extension; AST only, no candidate import."""
from pathlib import Path
import ast,hashlib,json,difflib
R=Path(__file__).resolve().parent;S=R/'source';S.mkdir(exist_ok=True)
P=R.parent/'repo_audit_adaptive_readout_v1/source'
def read(n):return (P/n).read_text()
def change(s,a,b,count=1):
 assert s.count(a)==count,(a,s.count(a))
 return s.replace(a,b)
def put(n,s):
 ast.parse(s,filename=n);compile(s,n,'exec');(S/n).write_text(s)
def pin(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
mapping={
 'natural400_walsh_readout_core.py':'natural400_adaptive_actor_core.py',
 'natural400_walsh_readout_adjoint.py':'natural400_adaptive_actor_adjoint.py',
 'natural400_objective_walsh_readout_native.py':'natural400_objective_adaptive_actor_native.py',
 'native_walsh_readout_entry.py':'native_adaptive_actor_entry.py',
 'walsh_readout_math.py':'adaptive_actor_math.py',
 'walsh_readout_parameters.py':'adaptive_actor_parameters.py'}
core=read('natural400_walsh_readout_core.py')
core=change(core,'Expanded initial law plus bounded learned mass readout in full400.','Expanded initial law and learned-mass observations for routing in full400.')
core=change(core,'hepta.natural400.walsh792.learned-readout3144.research.v1','hepta.natural400.walsh792.learned-readout3144.actor24.research.v1')
core=change(core,'"actor_w":(15,3),"actor_b":(3,)}','"actor_w":(15,3),"actor_b":(3,),"actor_mass":(8,3)}')
core=change(core,'    actor_b:np.ndarray\n    identity:str','    actor_b:np.ndarray\n    actor_mass:np.ndarray\n    identity:str')
core=change(core,'natural400.walsh-readout.core.owner.v1:','natural400.adaptive-actor.core.owner.v1:',2)
core=change(core,'def make_owner(input_weights,head_owner,initial_weights,readout_weights,body,adapter,driver_raw,actor_w,actor_b):','def make_owner(input_weights,head_owner,initial_weights,readout_weights,body,adapter,driver_raw,actor_w,actor_b,*,actor_mass):')
core=change(core,'raw=(body,adapter,driver_raw,actor_w,actor_b)','raw=(body,adapter,driver_raw,actor_w,actor_b,actor_mass)')
core=change(core,'Initial-field and learned-readout tariffs are uncalibrated; numerical research only','Initial-field, learned-readout and routing tariffs are uncalibrated; numerical research only')
core=change(core,'def actor(owner,boundary_features,encoded,depth,static):\n    n=len(encoded)','def actor(owner,boundary_features,mass_features,encoded,depth,static):\n    n=len(encoded)\n    mass_features=checked(mass_features,(n,8),"Current learned mass observations")')
core=change(core,'        logits=features@owner.actor_w+owner.actor_b\n        shifted=','        logits=features@owner.actor_w+owner.actor_b\n        # Preserve the old arithmetic path at the zero residual. The derivative\n        # with respect to actor_mass is still mass_features.T @ rawbar there.\n        if np.any(owner.actor_mass!=0):\n            logits=logits+mass_features@owner.actor_mass\n        shifted=')
core=change(core,'natural400.walsh-readout.tree.v1:','natural400.adaptive-actor.tree.v1:')
core=change(core,'    ledger["learned_readout_parameter_words"]=readout.PARAMETER_WORDS','    ledger["learned_readout_parameter_words"]=readout.PARAMETER_WORDS\n    ledger["actor_mass_parameter_words"]=24\n    ledger["actor_mass_matmul_rows"]=0\n    ledger["actor_mass_multiplications"]=0\n    ledger["actor_mass_additions"]=0')
core=change(core,'af,logits,soft,policy,logs=actor(owner,features[:,:8],x,depth,static)','af,logits,soft,policy,logs=actor(owner,features[:,:8],features[:,8:],x,depth,static)\n        if not static and depth<2 and np.any(owner.actor_mass!=0):\n            ledger["actor_mass_matmul_rows"]+=n\n            ledger["actor_mass_multiplications"]+=24*n\n            # Three 8-term products:21 reductions plus3 base-logit additions.\n            ledger["actor_mass_additions"]+=24*n')
put(mapping['natural400_walsh_readout_core.py'],core)

adj=read('natural400_walsh_readout_adjoint.py')
adj=change(adj,'import natural400_walsh_readout_core as core','import natural400_adaptive_actor_core as core')
adj=change(adj,'        result["actor_b"]+=rawbar.sum(axis=0)','        result["actor_b"]+=rawbar.sum(axis=0)\n        # This parameter derivative is retained even at actor_mass==0.\n        result["actor_mass"]+=node.readout_tape.output[:,8:].T@rawbar')
adj=change(adj,'        feature_bar[:,:8]+=visible_bar[:,:8]\n        xbar+=','        feature_bar[:,:8]+=visible_bar[:,:8]\n        # Kernel features remain15-dimensional. Only the routing residual\n        # contributes this extra learned-mass cotangent, exactly once.\n        if np.any(owner.actor_mass!=0):\n            feature_bar[:,8:]+=rawbar@owner.actor_mass.T\n        xbar+=')
adj=change(adj,'"learned_readout_parameter_blocks":2,','"learned_readout_parameter_blocks":2,\n        "actor_mass_parameter_blocks":1,\n        "actor_mass_cotangent_added_once":True,')
put(mapping['natural400_walsh_readout_adjoint.py'],adj)

obj=read('natural400_objective_walsh_readout_native.py')
obj=change(obj,'import natural400_walsh_readout_core as core','import natural400_adaptive_actor_core as core')
put(mapping['natural400_objective_walsh_readout_native.py'],obj)
entry=read('native_walsh_readout_entry.py')
entry=change(entry,'import natural400_objective_walsh_readout_native as objective','import natural400_objective_adaptive_actor_native as objective')
entry=change(entry,'class NativeWalshReadoutScope:','class NativeAdaptiveActorScope:')
entry=change(entry,'declared continuous Walsh/readout fixture','declared continuous adaptive-routing fixture')
put(mapping['native_walsh_readout_entry.py'],entry)

parameters=read('walsh_readout_parameters.py')
parameters=change(parameters,'Explicit twenty-two blocks: 826119 original/Walsh plus 3144 readout words.','Explicit23blocks:829263 original/readout plus24mass-routing words.')
parameters=change(parameters,'import natural400_walsh_readout_core as core','import natural400_adaptive_actor_core as core\nimport natural400_walsh_readout_core as prior_core')
parameters=change(parameters,'NAMES = base.NAMES + READOUT_NAMES\nPARAMETER_WORDS = 829263','NAMES = base.NAMES + READOUT_NAMES + ("actor_mass",)\nPARAMETER_WORDS = 829287')
parameters=change(parameters,'    return dict(base.shapes(), **{name: shape for name, shape in\n                                 zip(READOUT_NAMES, readout.SHAPES.values())})','    return dict(base.shapes(), actor_mass=(8,3),\n                **{name:shape for name,shape in zip(READOUT_NAMES,readout.SHAPES.values())})')
parameters=change(parameters,'All twenty-two Walsh/readout parameter blocks','All twenty-three Walsh/readout/routing parameter blocks')
parameters=change(parameters,'    if bounded:\n        if np.any(np.abs(values["readout_potentials"]) > 1):','    checked(values["actor_mass"],(8,3),"actor_mass")\n    if bounded:\n        if np.any(np.abs(values["actor_mass"])>16):\n            raise ValueError("Routing residual box [-16,16]")\n        if np.any(np.abs(values["readout_potentials"]) > 1):')
parameters=change(parameters,'Exactly 829263 real parameter coordinates','Exactly 829287 real parameter coordinates')
parameters=change(parameters,'natural400.walsh-readout3144.parameters.v1','natural400.adaptive-actor24.parameters.v1')
parameters=change(parameters,'    return admit(values)\n\n\ndef make_owner(values):','    values["actor_mass"]=owned(owner.actor_mass)\n    return admit(values)\n\n\ndef make_owner(values):')
parameters=change(parameters,'                           *(values[name] for name in old.CONTROL_NAMES))','                           *(values[name] for name in old.CONTROL_NAMES),\n                           actor_mass=values["actor_mass"])')
start=parameters.index('def extend_owner(');end=parameters.index('def flatten_gradient(',start)
parameters=parameters[:start]+'''def extend_readout_owner(original_owner,actor_mass):
    """Keep all22blocks and the original initial mode; add an explicit23rd block."""
    if type(original_owner) is not prior_core.Owner:
        raise TypeError("Exact previously qualified learned-readout core owner")
    original_owner.validate()
    return core.make_owner(original_owner.input_weights,original_owner.head_owner,
        original_owner.initial_weights,original_owner.readout_weights,
        *(getattr(original_owner,name) for name in old.CONTROL_NAMES),
        actor_mass=actor_mass)


'''+parameters[end:]
parameters=change(parameters,'"head_weights", "head_biases", "input_weights", "initial_weights", "readout_weights"}','"head_weights", "head_biases", "input_weights", "initial_weights", "readout_weights", "actor_mass"}')
parameters=change(parameters,'Complete twenty-two-block gradient','Complete twenty-three-block gradient')
parameters=change(parameters,'                                 if name != "readout_weights"})','                                 if name not in ("readout_weights","actor_mass")})')
parameters=change(parameters,'    return admit(out, bounded=False)','    out["actor_mass"]=owned(gradient["actor_mass"])\n    return admit(out, bounded=False)')
put(mapping['walsh_readout_parameters.py'],parameters)

math=read('walsh_readout_math.py')
math=change(math,'Joint twenty-two-block full-NDU direction','Joint twenty-three-block full-NDU direction')
math=change(math,'import walsh_readout_parameters as parameters','import adaptive_actor_parameters as parameters')
math=change(math,'hi=16. if name in old.CONTROL_NAMES else 4.','hi=16. if name in old.CONTROL_NAMES or name=="actor_mass" else 4.')
math=change(math,'"parameter_words":829263','"parameter_words":829287',2)
put(mapping['walsh_readout_math.py'],math)

changes=[]
for before,after in mapping.items():
 changes.append(''.join(difflib.unified_diff(read(before).splitlines(True),(S/after).read_text().splitlines(True),fromfile='published442/'+before,tofile='candidate/'+after)))
(R/'SOURCE_DIFFS.patch').write_text('\n'.join(changes))
pins={n:pin(P/n) for n in mapping};sources={n:pin(S/n) for n in mapping.values()}
def functions(s):
 tree=ast.parse(s);return {n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
assert functions(obj)==functions(read('natural400_objective_walsh_readout_native.py'))
assert functions(math)['fee_check']==functions(read('walsh_readout_math.py'))['fee_check']
manifest={'schema':'ndu.adaptive-actor.source-overlay.v1','parent_commit':'b8758836dab231abfa06e37bed7311afe63be901','parent_source_path':'experiments/multimodal_output_portfolio/adaptive_readout_20261226/source_v1','parent_files':pins,'files':sources,'source_members':6,'blocks':23,'parameter_words':829287,'new_actor_words':24,'candidate_imports':0,'numeric_calls':0,'AST_compile_only':6,'whole_objective_function_AST_unchanged':True,'fee_check_AST_unchanged':True,'execution_authorized':False,'complete_executable_closure':False,'hard_quality_passed':False,'next_gate':'Independent source/math review; retain current22block qualification unchanged; new separate23block qualification required.'}
(R/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'files':sources,'AST_compile_only':6,'candidate_imports':0,'parameter_words':829287,'blocks':23}))
