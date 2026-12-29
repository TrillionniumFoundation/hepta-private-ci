"""Offline GOV-01 audit. Run only the hash-locked Python metadata comparator."""
from pathlib import Path, PurePosixPath
from collections import Counter
from hashlib import sha256
from tempfile import TemporaryDirectory
from fnmatch import fnmatchcase
import argparse
import csv
import gzip
import io
import importlib.util
import json
import posixpath
import re
import subprocess
import sys
import tomllib

HERE = Path(__file__).resolve().parent
HEAD = '4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5'
TREE = '8890f272e70429b82ab6e2a2f36e367bb250f655'
GOV2 = {'trees.py': 'f2778438e05f9c0ab4582f6cd8a7b7cba53e540b9d77762f37034d6850797184',
        'delta.json': '9f0e9054a10f24f375cd1c35dcaf9b7e378804f2d44c53392bd1fa27c365eef4'}
PINS = 'ef8c40f995d5fc22b7f973032299796e81b3bb1f667b71da12585f2de572d448'
TARGET = 'codex-rs/hepta-compiled-use'
PKG = 'codex-hepta-compiled-use'
TYPES = 'codex-hepta-types'
REG = 'scripts/hepta_module_registry.py'
MOD = 'docs/modules/MODULES.json'
CAR = 'docs/modules/CARGO_BINDINGS.json'
LOGS = 'research/cell_system_review_20261229/validation/'
ID = 'platform.types'
WORD = (r'compiled[-_ ]use|compiled computer|SandboxActionPort|CompiledUseProposal'
        r'|ActionFrameV1|ActionVerifierV1|SharedMemoryQueueV1|VerifiedActionV1')
CARGO = re.compile(r'codex-rs/(?:.*/)?Cargo\.toml')
GUIDE = re.compile(r'docs/modules/[^/]+/TECHNICAL\.md')
MAP = re.compile(r'docs/modules/[^/]+/IMPLEMENTATION_MAP\.json')


def digest(b):
    return sha256(b).hexdigest()


def pinned(root, gov2):
    for f, s in GOV2.items():
        assert digest((gov2/f).read_bytes()) == s
    spec = importlib.util.spec_from_file_location('gov2_trees', gov2/'trees.py')
    trees = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trees)
    tree = trees.update(trees.history(root), json.loads((gov2/'delta.json').read_bytes()))
    assert trees.HEAD == HEAD and trees.END == TREE and len(tree) == 22843
    pins = (HERE/'inputs.tsv').read_bytes()
    assert digest(pins) == PINS
    content = {}
    for row in csv.DictReader(io.StringIO(pins.decode()), delimiter='\t'):
        p = trees.relative(row['path'])
        mode, blob = tree[p]
        assert mode in ('100644', '100755') and p not in content
        data = (root/p).read_bytes()
        assert int(row['bytes']) == len(data) and digest(data) == row['sha256'], p
        assert trees.oid('blob',data) == row['git_blob'] == blob, p
        content[p] = data
    assert len(content) == 336
    for test, n in ((CARGO.fullmatch, 220), (GUIDE.fullmatch, 40), (MAP.fullmatch, 40),
                    (lambda p: p.startswith(TARGET+'/'), 7)):
        paths = {p for p in tree if test(p)}
        assert len(paths) == n and paths.issubset(content)
    return tree, content


def unique(rows, key):
    by_id = {item[key]: item for item in rows}
    assert len(by_id) == len(rows)
    return by_id


def inside(path, root):
    return PurePosixPath(path).is_relative_to(root)


def dependency_rows(manifests):
    ws = manifests['codex-rs']['workspace'].get('dependencies', {})
    for folder, m in manifests.items():
        for scope in [m, *m.get('target', {}).values(), m.get('workspace', {})]:
            for section in ('dependencies', 'dev-dependencies', 'build-dependencies'):
                for alias, value in scope.get(section, {}).items():
                    source = folder
                    if isinstance(value,dict) and value.get('workspace'):
                        value, source = ws[alias], 'codex-rs'
                    dep = value if isinstance(value,dict) else {}
                    name = dep.get('package', alias)
                    path = posixpath.normpath(posixpath.join(source, dep['path'])) if 'path' in dep else None
                    yield folder, section, name, path


def cargo(files):
    tomls = {posixpath.dirname(p): tomllib.loads(b.decode()) for p,b in files.items() if CARGO.fullmatch(p)}
    lock = tomllib.loads(files['codex-rs/Cargo.lock'].decode())['package']
    names = {p:m['package']['name'] for p,m in tomls.items() if 'package' in m}
    hepta = {p for p,name in names.items() if name.startswith('codex-hepta-')}
    assert len(names) == 219 and len(hepta) == 53
    assert names[TARGET] == PKG and tomls[TARGET]['package']['publish'] is False
    assert names['codex-rs/hepta-types'] == TYPES
    assert tomls[TARGET]['lib']['name'] == PKG.replace('-','_')
    assert tomls['codex-rs']['workspace']['members'].count('hepta-compiled-use') == 1
    rows = list(dependency_rows(tomls))
    reverse = sorted(set(p for p,_,n,t in rows if n == PKG or t == TARGET))
    assert not reverse
    assert [(s,n,t) for p,s,n,t in rows if p == TARGET] == [('dependencies',TYPES,'codex-rs/hepta-types')]
    assert [x['dependencies'] for x in lock if x['name'] == PKG] == [[TYPES]]
    assert [x['name'] for x in lock if any(v.split()[0] == PKG for v in x.get('dependencies',[]))] == []
    # An independent lexical check for path/name aliases outside normal dependency tables.
    assert sorted(p for p,b in files.items() if CARGO.fullmatch(p) and re.search(WORD,b.decode(),re.I)) == [
        'codex-rs/Cargo.toml',TARGET+'/Cargo.toml']
    config = [p for p in files if p.startswith('codex-rs/') and 'computer_use' in p]
    assert len(config) == 4 and all(not re.search(WORD,files[p].decode(),re.I) for p in config)
    lib, action = (files[TARGET+'/src/'+p+'.rs'].decode() for p in ('lib','action'))
    static = {}
    for token, source, expected in [('MAX_QUEUE_CAPACITY',lib,1024), ('MAX_PROPOSAL_ACTIONS',lib,64),
                                    ('ACTION_FRAME_BYTES_V1',action,256), ('ACTION_ABI_VERSION_V1',action,1)]:
        actual = re.findall(r'const '+token+r': \w+ = (\d+);',source)
        assert actual == [str(expected)]
        static[token] = expected
    assert 'frames: VecDeque' in lib and 'authority: AuthorityPosture::DENY_ALL' in lib
    assert re.findall(r'impl SandboxActionPortV1 for (\w+)',lib) == ['DenyByDefaultSandboxV1']
    assert 'Err(SandboxErrorV1::NotConfigured)' in lib and 'Proposal-only' in files[TARGET+'/README.md'].decode()
    assert 'name = "hepta-compiled-use"' in files[TARGET+'/BUILD.bazel'].decode()
    return hepta, {'tomls':len(tomls),'packages':len(names),'hepta':len(hepta),'lock_packages':len(lock),
                   'uses':[TYPES],'reverse_cargo':reverse,'reverse_lock':[], 'other_config_files':len(config),
                   'static_constants':static,'runtime_executed':False,'product_caller_established':False}


def metadata(tree, files, hepta):
    read = lambda p: json.loads(files['docs/'+p+'.json'])
    registry = read('modules/MODULES')
    mods = unique(registry['modules'], 'id')
    bindings = unique(read('modules/CARGO_BINDINGS')['bindings'], 'packagePath')
    guides = unique(read('modules/MODULE_DOCS')['modules'], 'module')
    src = read('modules/SOURCE_BINDINGS')
    source = unique(src['bindings'], 'module')
    ownership = read('delivery/PATH_OWNERSHIP')
    paths = unique(ownership['moduleNamespaces'], 'module')
    assert mods.keys() == guides.keys() == source.keys() == paths.keys() and len(mods)==40
    assert registry['rules']['primaryAndDeputyRequired'] and registry['rules']['oneModulePerPrimarySourceRoot']
    assert not src['rules']['evidenceRootsTransferOwnership'] and ownership['rules']['onePrimaryOwnerPerPath']
    assert hepta - bindings.keys() == {TARGET} and bindings.keys() < hepta
    assert bindings['codex-rs/hepta-types']['module'] == ID
    contracts = read('contracts/CONTRACTS')
    cs = unique(contracts['contracts'],'id')
    ps = unique(read('contracts/PROTOCOL_SCHEMAS')['protocols'],'id')
    ds = unique(read('data/DATA_AUTHORITY')['domains'],'id')
    ws = unique(read('delivery/WORK_PACKAGES')['packages'],'id')
    assert [len(t) for t in (cs,ps,ds,ws)] == [205,58,67,91]
    assert contracts['rules']['directModuleDependenciesRequirePort']
    assert all(c['bounded'] and c['authorityDelta']=='none' for c in cs.values())
    assert all(p['contractId'] in cs for p in ps.values())
    ports = {c for c,row in cs.items() if row['kind']=='module_port'}
    edges = {(p,mid) for mid,v in mods.items() for p in v['uses']}
    assert ports == {f'ModulePort::{p}::{t}' for p,t in edges} and len(ports)==94
    for provider, user in edges:
        c = cs[f'ModulePort::{provider}::{user}']
        assert c['producer']==provider and c['consumers']==[user]
    legal = cs['LegalActionCandidateSetV1']
    assert legal['producer']=='intelligence.control' and legal['consumers']==['intuition.policy','learning.ledger']
    docs = [p for p in files if p.startswith('docs/')]
    assert len(docs)==95
    assert not [p for p in docs if re.search(WORD+r'|computer[-_ ]use',files[p].decode(),re.I)]
    assert not [x for row in ws.values() for x in row['allowedWritePaths']
                if any(fnmatchcase(name,x) for name in files if name.startswith(TARGET+'/'))]
    alias = json.loads(files['codex-rs/codex-app-server/BINDING.json'])
    assert alias['implementation_root']=='codex-rs/app-server'
    assert not inside(TARGET,alias['implementation_root'])
    matrix = {}
    seen_roots = []
    metrics_drift = {}
    production_drift = {}
    off_root = {}
    outside_delivery = {}
    extra_delivery = {}
    fields = ('sourceStatus','source_root_present','production_implementation','bootstrapWorkPackage')
    for mid,v in sorted(mods.items()):
        g, s = guides[mid], source[mid]
        im = read('modules/'+mid+'/IMPLEMENTATION_MAP')
        assert mid==im['module'] and v['owner']==im['owner'] and v['deputy']==im['deputy']
        assert v['technicalDocument']==im['technicalGuide']==s['technicalDocument']==g['path']
        assert v['source_root_present']==im['sourceRootPresent']
        assert all(g[k]==v[k]==s[k] for k in fields)
        if v['production_implementation']!=im['productionImplementation']:
            production_drift[mid]=[v['production_implementation'],im['productionImplementation']]
        delivery=paths[mid]['rootBindings']
        assert all(k in delivery for k in v['rootBindings'])
        assert all(not inside(TARGET,q['path']) and not inside(q['path'],TARGET) for q in delivery)
        extras=[q['path'] for q in delivery if q not in v['rootBindings']]
        if extras:
            extra_delivery[mid]=extras
            assert all(any(inside(p,r) for p in tree) for r in extras)
        roots=[t['path'] for t in v['rootBindings']]
        seen_roots.extend(roots)
        assert roots==s['declaredRoots']==im['declaredRoots']
        assert s['sourceEvidenceRoots']==v['sourceEvidenceRoots']
        assert not any(inside(TARGET,r) or inside(r,TARGET) for r in roots)
        assert not any(inside(TARGET,r) for r in s['sourceEvidenceRoots'])
        assert not any(inside(TARGET,r) for r in im['resolvedRoots'])
        owned = sorted(p for p,row in bindings.items() if row['module']==mid)
        outside_delivery.update({p:mid for p in owned if not any(inside(p,q['path']) for q in delivery)})
        off_root.update({p:mid for p in owned if not any(inside(p,r) for r in roots)})
        produced=sorted(k for k,c in cs.items() if c['producer']==mid)
        consumed=sorted(k for k,c in cs.items() if mid in c['consumers'])
        checks = dict(producedContracts=produced, consumedContracts=consumed,
                      protocols=sorted(k for k,p in ps.items() if p['contractId'] in produced+consumed),
                      ownedDomains=sorted(k for k,d in ds.items() if d['authoritativeWriter']==mid),
                      readDomains=sorted(k for k,d in ds.items() if mid in d.get('readers',[])),
                      workPackages=sorted(k for k,w in ws.items() if w['module']==mid or mid in w.get('coOwnerModules',[])))
        assert all(g[k]==x for k,x in checks.items()), mid
        body=files[g['path']].decode().replace('\r\n','\n').replace('\r','\n')
        measures=dict(sha256=digest(body.encode()),bytes=len(body.encode()),words=len(re.findall(r'\b[\w.-]+\b',body)))
        mismatches={k:[g[k],x] for k,x in measures.items() if g[k]!=x}
        if mismatches:
            metrics_drift[mid]=mismatches
        matrix[mid]=dict(roots=roots,packages=len(owned),role=v['architectureRole'],state=v['state'],
                         writes=len(v['writes']),types_port=(ID,mid) in edges,
                         consumers_field='productCallers' in im,
                         exact_types_only=v['uses']==[ID], docs_current=not mismatches)
    assert len(set(seen_roots)) == len(seen_roots) == 46
    assert len(off_root)==12 and sum(x['packages'] for x in matrix.values())==52
    assert sum(x['consumers_field'] for x in matrix.values())==23
    assert sorted(production_drift)==['cognitive.store','objective.compiler']
    assert sorted(metrics_drift)==['channel.matrix','inference.control','learning.artifacts','learning.plasticity']
    assert sum(len(q) for q in extra_delivery.values())==12 and len(outside_delivery)==10
    assert sum(v['types_port'] for v in matrix.values())==15
    assert sum(v['exact_types_only'] for v in matrix.values())==5
    shape=[k for k,v in matrix.items() if v['exact_types_only'] and v['writes']==0 and
           v['state']=='stateless' and v['role']=='contract']
    assert shape==['cognitive.types','platform.wire']
    return matrix, dict(modules=len(mods),roots=len(seen_roots),document_files=len(docs),
                        lexical_matches_in_sampled_docs=0,source_root_owners=[],cargo_binding=None,
                        stateless_contract_types_only=shape,
                        known_off_root_bindings=off_root, outside_delivery_roots=outside_delivery,
                        extra_delivery_paths=extra_delivery, indexed_guide_metrics_drift=metrics_drift,
                        registry_vs_map_production_flags=production_drift,
                        docs_projection_checks=len(matrix)*len(checks),contracts=len(cs),
                        primary_protocols=len(ps),domains=len(ds),work_packages=len(ws),
                        module_ports=len(ports),types_consumers=sum(v['types_port'] for v in matrix.values()),
                        static_lexical_pattern=WORD+r'|computer[-_ ]use')


def independent_design(files, hepta):
    """Test consistency of an anonymous extra vertex. This is not a registration."""
    read=lambda p: json.loads(files['docs/'+p+'.json'])
    ms=read('modules/MODULES')['modules']
    index={m['id']:i for i,m in enumerate(ms)}
    new=len(index)
    roots=[(index[v['id']],x['path']) for v in ms for x in v['rootBindings']]
    cargo=[(index[v['module']],v['packagePath']) for v in read('modules/CARGO_BINDINGS')['bindings']]
    delivery=[(index[v['module']],x['path']) for v in read('delivery/PATH_OWNERSHIP')['moduleNamespaces']
              for x in v['rootBindings']]
    source=[(index[v['module']],x) for v in read('modules/SOURCE_BINDINGS')['bindings'] for x in v['declaredRoots']]
    im=[(index[m],x) for m in index for x in read('modules/'+m+'/IMPLEMENTATION_MAP')['declaredRoots']]
    uses=[(index[p],index[v['id']]) for v in ms for p in v['uses']]
    contracts=read('contracts/CONTRACTS')['contracts']
    ports=[(index[c['producer']],index[c['consumers'][0]]) for c in contracts if c['kind']=='module_port']
    assert Counter(uses)==Counter(ports)
    addition=(new,TARGET)
    edge=(index[ID],new)
    base=dict(roots=roots,source=source,implementation=im,delivery=delivery,cargo=cargo,
              uses=uses,ports=ports)
    candidate={k:rows+[edge if k in ('uses','ports') else addition] for k,rows in base.items()}

    def shape(case):
        # Preserve all old facts and derive the cross-module edge again from Cargo metadata.
        for key,old in base.items():
            if len(case[key])!=len(old)+1 or not Counter(old)<=Counter(case[key]):
                return False
        if Counter(x for _,x in case['cargo'])!=Counter(sorted(hepta)):
            return False
        providers={x:i for i,x in case['cargo']}
        if providers[TARGET]!=new:
            return False
        toml=tomllib.loads(files[TARGET+'/Cargo.toml'].decode())
        expected=Counter()
        for ref in toml['dependencies'].values():
            path=posixpath.normpath(posixpath.join(TARGET,ref['path']))
            if providers[path]!=providers[TARGET]:
                expected[(providers[path],providers[TARGET])]+=1
        if Counter(case['uses'])!=Counter(case['ports']) or Counter(case['uses'])-Counter(uses)!=expected:
            return False
        if Counter(case['roots'])!=Counter(case['implementation']) or Counter(case['roots'])!=Counter(case['source']):
            return False
        if not Counter(case['roots'])<=Counter(case['delivery']):
            return False
        for k in ('source','implementation','delivery','roots'):
            if [(i,r) for i,r in case[k] if inside(TARGET,r) or inside(r,TARGET)]!=[(providers[TARGET],TARGET)]:
                return False
        return True

    assert not shape(base) and shape(candidate)
    negative={}
    for k in base:
        negative['omit_'+k]=shape({**candidate,k:base[k]})
    negative['existing_module_claims_root']=shape({**candidate,'roots':candidate['roots']+[(index['platform.wire'],TARGET)]})
    negative['port_reversed']=shape({**candidate,'ports':ports+[edge[::-1]]})
    negative['types_ownership_lost']=shape({**candidate,'cargo':[x for x in candidate['cargo'] if x[1]!='codex-rs/hepta-types']})
    negative['duplicate_cargo_row']=shape({**candidate,'cargo':candidate['cargo']+[addition]})
    negative['binding_only']=shape({**base,'cargo':candidate['cargo']})
    assert not any(negative.values()) and len(negative)==12
    return dict(anonymous_graph_only=True,structural_delta_consistent=True,
                projected_nodes=new+1,projected_cargo=len(candidate['cargo']),projected_roots=len(candidate['roots']),
                projected_ports=len(candidate['ports']),minimum_contracts=len(contracts)+1,
                accepted_negative_controls=negative,adopted=False,
                missing_decisions=['module_identity','primary_and_deputy','charter','guide_and_source_evidence',
                                   'work_package','approval_and_review_receipt'],
                grants_product_status=False,modifies_registry=False)


def registry_cases(files, matrix):
    original = json.loads(files[CAR])
    receipt = json.loads(files[LOGS+'MODULE_REGISTRY_AFTER_BINDING.json'])
    compressed = files[LOGS+receipt['log']]
    assert receipt['log_sha256']==digest(compressed)
    assert receipt['cargo_bindings_sha256']==digest(files[CAR])
    log = gzip.decompress(compressed)
    assert len(log)==receipt['output_bytes']
    selected = {p:b for p,b in files.items() if CARGO.fullmatch(p) or p in (MOD,CAR,REG)}
    assert len(selected)==223
    with TemporaryDirectory(dir=HERE,prefix='_gov1_') as name:
        tmp=Path(name)
        for p,b in selected.items():
            (tmp/p).parent.mkdir(parents=True,exist_ok=True)
            (tmp/p).write_bytes(b)

        def compare(expected, *add, mods=None):
            (tmp/MOD).write_bytes(files[MOD] if mods is None else json.dumps(mods).encode())
            amended = {**original,'bindings':original['bindings']+list(add)}
            (tmp/CAR).write_bytes(json.dumps(amended).encode() if add else files[CAR])
            proc = subprocess.run([sys.executable,'-I','-B',REG,'--root','.','--strict'],
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=tmp,timeout=30)
            assert not proc.stderr and proc.returncode==expected
            data=json.loads(proc.stdout)
            assert data['status']==('aligned' if expected==0 else 'drift')
            if not add and mods is None:
                assert receipt['exit_code']==expected==1 and proc.stdout==log
            return data

        initial=compare(1)
        assert initial['boundCrateCount']==52 and initial['cargoHeptaCrateCount']==53
        assert initial['unclaimedCargoCrates']==[dict(package=PKG,path=TARGET)]
        assert initial['canonicalModuleCount']==40
        assert not any(initial[k] for k in ('ambiguousRootBindings','unknownModules','unregisteredBindings'))
        cases=Counter()
        binding=lambda mid: dict(module=mid,packagePath=TARGET)
        for mid, v in matrix.items():
            data=compare(0,binding(mid))
            assert data['boundCrateCount']==data['cargoHeptaCrateCount']==53
            assert data['canonicalModuleCount']==40 and not data['unclaimedCargoCrates']
            cases[digest(json.dumps(data,sort_keys=True).encode())]+=1
            v['hypothetical_binding_only_strict_exit']=0
        one,two=binding('platform.wire'),binding('cognitive.types')
        assert compare(1,one,one)['ambiguousRootBindings']==[dict(path=TARGET,modules=[one['module']]*2)]
        assert compare(1,one,two)['ambiguousRootBindings']==[dict(path=TARGET,modules=sorted([one['module'],two['module']]))]
        invalid='__NO_REGISTERED_MODULE__'
        assert compare(1,binding(invalid))['unknownModules']==[invalid]
        missing=TARGET+'/__NO_SUCH_CRATE__'
        assert compare(1,one,{**one,'packagePath':missing})['unregisteredBindings']==[missing]
        changed=json.loads(files[MOD])
        row=next(m for m in changed['modules'] if m['id']==one['module'])
        row['rootBindings'].append({'path':TARGET,'mode':'exclusive'})
        assert compare(1,mods=changed)['unclaimedCargoCrates']==initial['unclaimedCargoCrates']
        # Contradictory module roots are not caught when the explicit Cargo registry is present.
        other=next(m for m in changed['modules'] if m['id']==two['module'])
        other['rootBindings'].append({'path':TARGET,'mode':'exclusive'})
        assert compare(0,one,mods=changed)['boundCrateCount']==53
        assert compare(1)==initial
        assert all((tmp/p).read_bytes()==b for p,b in selected.items())
    return dict(historical_stdout_sha256=digest(log),stdout_identical=True,
                baseline=initial,baseline_exit=1,original_restored_exit=1,restored_files=len(selected),
                alternate_single_row_cases=sum(cases.values()),aligned_in_all_cases=True,
                normalized_report_multiplicities=sorted(cases.values(),reverse=True),
                synthetic_controls_exit={'same_package_twice':1,'two_modules_one_package':1,
                    'unregistered_module':1,'extra_missing_package':1,'root_without_cargo_row':1,
                    'two_new_conflicting_canonical_roots_one_cargo_row':0})


if __name__=='__main__':
    if not __debug__:
        sys.exit('Run without -O')
    parser=argparse.ArgumentParser()
    parser.add_argument('checkout',type=Path)
    parser.add_argument('--gov02',type=Path,default=HERE.parent/'hcsn_gov02_20261229')
    parser.add_argument('--emit',action='store_true')
    args=parser.parse_args()
    tree, files = pinned(args.checkout,args.gov02)
    hepta, package = cargo(files)
    matrix, projections = metadata(tree,files,hepta)
    design = independent_design(files,hepta)
    registry = registry_cases(files,matrix)
    result=dict(head=HEAD,tree=TREE,entries=len(tree),inputs=len(files),inputs_sha256=PINS,
                package=package,projections=projections,registry=registry,independent_design=design,
                status='OPEN',adopted=False,module=None,owner=None,deputy=None,authority_delta='none',
                matrix=matrix)
    encoded=(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    dest=HERE/'evidence.json'
    if args.emit:
        dest.write_bytes(encoded)
    else:
        assert dest.read_bytes()==encoded
    print('GOV-01 OPEN | 52/53 | 40/40 mutually exclusive hypothetical single bindings accepted |',digest(encoded))
