"""ROOT original identity, syntax and import closure only; never load candidates."""
from pathlib import Path
import ast, hashlib, json

W=Path('/workspace/scratch/ca8ebade3ce1')
B=W/'general_persistent/continuation_moment_residual_source_v1'
O=Path(__file__).parent
def identity(p):
    raw=p.read_bytes()
    return {'path':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(name,d):
    p=O/name;p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    return identity(p)
freeze=B/'SOURCE_FREEZE_V1.json'
assert identity(freeze)['sha256']=='054113192cb9f9181ce4ecb33851a230053d09ed92bde2e67f8caedc91e41f87'
rows=json.loads(freeze.read_text())['files'];before={}
trees={}
for row in rows:
    p=B/row['relative_path'];got=identity(p)
    assert (got['bytes'],got['sha256'])==(row['bytes'],row['sha256'])
    before[str(p)]=got
    if p.suffix=='.py': trees[row['relative_path']]=ast.parse(p.read_text(),filename=str(p))
assert len(rows)==35 and len(trees)==15
basis=json.loads((B/'BASIS_IDENTITIES_V1.json').read_text())['files']
for row in basis:
    original=Path(row['source_path']);copy=B/row['relative_path'];got=identity(original)
    assert (got['bytes'],got['sha256'])==(row['bytes'],row['sha256'])
    assert original.read_bytes()==copy.read_bytes()
    before[str(original)]=got
assert len(basis)==21
runtime={}
for rel,tree in trees.items():
    if rel.startswith('science_repo/'):
        name=rel[len('science_repo/'):].removesuffix('.py').replace('/','.')
        if name.endswith('.__init__'): name=name.removesuffix('.__init__')
        runtime[name]=(rel,tree)
assert len(runtime)==10
exports={}
for name,(rel,tree) in runtime.items():
    symbols=set()
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)): symbols.add(node.name)
        if isinstance(node,(ast.Assign,ast.AnnAssign)):
            targets=node.targets if isinstance(node,ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target,ast.Name): symbols.add(target.id)
        if isinstance(node,(ast.Import,ast.ImportFrom)):
            for alias in node.names: symbols.add(alias.asname or alias.name.split('.')[0])
    exports[name]=symbols
imports=[];graph={name:set() for name in runtime}
for name,(rel,tree) in runtime.items():
    package=name if rel.endswith('/__init__.py') else name.rsplit('.',1)[0]
    for node in ast.walk(tree):
        if not isinstance(node,ast.ImportFrom): continue
        if node.level:
            base=package.split('.')[:len(package.split('.'))-node.level+1]
            target='.'.join(base+([] if node.module is None else node.module.split('.')))
        else: target=node.module or ''
        if not target.startswith(('continuation_moment_ndu_v1','finite_census_interval_v2')): continue
        for alias in node.names:
            sub=target+'.'+alias.name
            if sub in runtime: dest=sub
            else:
                assert target in runtime and alias.name in exports[target],(name,target,alias.name)
                dest=target
            graph[name].add(dest)
            imports.append({'source':name,'target':dest,'symbol':alias.name,'line':node.lineno})
assert len(imports)==56
done=set();active=set()
def walk(name):
    assert name not in active,'runtime import cycle'
    if name in done:return
    active.add(name)
    for target in graph[name]:walk(target)
    active.remove(name);done.add(name)
for name in runtime:walk(name)
assert all(identity(Path(path))==row for path,row in before.items())
mechanical=save('ROOT_SOURCE_IDENTITY_READBACK_V1.json',{
    'schema':'hepta.root-moment-core-source-identity.v1','originals':list(before.values()),
    'frozen_files':35,'basis_pairs':21,'ast_files':list(trees),'runtime_modules':10,
    'import_symbols':imports,'acyclic_runtime_graph':True,'before_after_unchanged':True,
    'candidate_imports':0,'candidate_calls':0,'reference_calls':0,'author_helper_executed':False})
findings=[["scope","The implementation is reviewed against the already peer-reviewed bounded moment theorem; ROOT authored that theorem and does not claim a second independent review of its own paper."],["nominal_inputs","Exact dataclass types, exact Fraction endpoints and 256-bit numerator/denominator bounds reject floats, bools, unknown endpoints and proxies."],["support_intersection","Raw order is checked before intersection with the declared mean/second-moment support; this uses a stated true support assumption."],["feasibility","For B=min(b,-c2/4)<=0, exact nonemptiness is a<=B and B*B<=d2. No approximate square-root decision is used."],["extremal_moments","Fixed-mean lower/upper second moments and monotonicity along their boundaries match the peer-reviewed exact all-distribution envelope."],["irrational_lower","When a*a>d2, lower risk equals -sqrt(d2); no independently rounded irrational mean is squared and subtracted."],["rational_variance","Both rational variances are computed in Fraction before outward conversion, preserving true nonnegativity."],["outward_sqrt","P256 sqrt and interval negation enclose both radical endpoints; original arithmetic bytes and parameter words remain exact."],["fee","The known deterministic fee interval is subtracted once with opposite endpoints; unknown or incompatible fees reject."],["inverse_domain","Phi lies in [-4,0]; fixed fee<=1/32 and rho-lambda give a strict lower image margin. Original inverse still enforces its actual input and width limits."],["one_inverse","Each accepted action uses two external sqrt entries and one original interval inverse, with completed work separated from attempts."],["finite_support","The all-distribution moment envelope may conservatively cover a larger set than the declared finite child values; no exact finite-alphabet claim is made."],["tree","Whole-tree validation rejects cycles, shared or repeated children, unreachable components, root children and excessive depth before arithmetic."],["early_leaves","Different leaf depths use their actual terminal payoff intervals directly; no added discount or free backup stage."],["policy","A supplied policy covers every node. Automatic choice is the first maximum one-step critic lower endpoint and is labelled accordingly."],["critic_identity","One complete rational critic, task/profile, structure and action order determine the digest; each target binds its node/action context."],["identity_limit","Hashes check internal consistency only; they do not authenticate empirical moments, complete successor support or true cost."],["whole_admission","All action moments, fees, policy entries and target identities are validated before the first P256 backup."],["positive_residual","E+ uses every original action and the maximum child E+ with an outward upper product by C."],["negative_residual","E- follows the same complete selected policy and its own child E-; no cross-policy lower-bound splicing."],["rounding","Rational critic endpoints and positive contraction enclosure use directed differences/products. All residual caps remain valid in the common value box."],["regret","Regret uses the same exact critic's cancellation, so it is not incorrectly equated to the possibly wider printed value endpoints."],["attempts","Per-category and total attempts include rejected ticks; completed nodes/actions are counted only after success."],["arithmetic_caps","Per-call 64 inverse, 128 point inverse, 16384 iterations, 16448 h and 98944 isqrt caps follow the inherited bounded loops plus 128 external square roots."],["deadline","Shared expiry is persistent, capped at 120 seconds; primitive/recursion boundaries check it and original TimeoutError is propagated under the stated single-thread contract."],["failure","Ordinary failure records original phase/error and arithmetic delta, returns no partial root/policy/gap, and separates retention errors."],["no_authority","All returned values have DENY_ALL and unknown natural coverage/full host fee; no model, owner, provider or filesystem capability is added."],["qualification","The 16+16 document is an unexecuted design. Late failure, numerical cross-check, transport and actual terminal evidence still need a separately frozen qualification."]]
review=save('INDEPENDENT_IMPLEMENTATION_REVIEW_V1.json',{
    'schema':'hepta.root-moment-core-implementation-review.v1','status':'PASS_SOURCE_WITH_SCOPE',
    'author':'/root/general_ndu_solver','reviewer':'/root','source_freeze':identity(freeze),
    'source_candidate':identity(B/'SOURCE_CANDIDATE_V1.json'),'source_locations':identity(B/'SOURCE_LOCATIONS_V1.json'),
    'mechanical_readback':mechanical,'full_read_scope':'Seven new runtime modules, three inherited P256 runtime modules, current theory/API/qualification-design documents. Original mathematical peer and ROOT acceptance are reused explicitly; no new independent review of ROOT-authored theorem is claimed.',
    'checks':[{'id':k,'status':'PASS','finding':v} for k,v in findings],
    'blocking_findings':[],'publication_authorized':True,'qualification_source_preparation_authorized':True,
    'numerical_execution_authorized':False,'candidate_imports':0,'candidate_calls':0,
    'reference_roots':0,'model_calls':0,'native_calls':0,'provider_calls':0,
    'natural_population_coverage':None,'actual_full_host_fee':None,
    'limitations':['No confidence-radius or missing-observation dataflow implementation yet.',
        'The 16+16 fixture document has no execution entry, RUN or actual qualification.',
        'No full-HCSN, natural-quality, all-state calibration or global neural-optimality claim.']})
manifest=save('REVIEW_MANIFEST_V1.json',{'files':[identity(Path(__file__)),mechanical,review]})
print(json.dumps({'review':review,'mechanical':mechanical,'manifest':manifest,'checks':len(findings)}))

