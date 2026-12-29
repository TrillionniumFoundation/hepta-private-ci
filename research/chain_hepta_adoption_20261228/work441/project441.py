"""Re-extract after obtaining the pinned public files and archived CI inputs.
Run from any directory. Two selected Python scripts run in isolated read-only mode.
Nothing is extracted to disk. Output is canonical JSON on stdout.
"""
import ast
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent.parent
S = ROOT / 'src441'
L = ROOT / 'local382'
P = S / 'formal/pon-nakamoto-v1'
COMMIT = '660e56ddb933c9a30740599d86ea932d07dc6f5e'
TREE = '2cf04cbc100c84c59eb8c834532816dcbf116673'
INDEX = ['33610e357f979060fa07c0365f3b22309aa12ed590a45cf1453bf382fdfcb0fe',
         '1c29e467516934fbecfba9d2dbcb2a37f99b032e1910c6406a7fe43bff91daa0',
         'bbefb4f613f90704459a6fe923c71e49223cbc342f6a96800e741cdfcb4df6a3']
NODE = 'trillionnium/crates/trnm-pon-node/src/'
TEST = 'test_model_evolution_oracle.ModelEvolutionOracleTests.test_committed_context_wire_model_and_successor_vectors'
FRAMING = 'scripts/cell_complete_version_vector.py'
digest = lambda b: hashlib.sha256(b).hexdigest()
load = lambda p: json.loads(p.read_bytes())

def check(value):
    if not value:
        raise ValueError('P441 consistency check')

def source():
    table = {}
    def add(base, row):
        rel = row['path']
        data = (base / rel).read_bytes()
        sha = hashlib.sha1(('blob %d\0' % len(data)).encode() + data).hexdigest()
        check(len(data) == row['size'] and sha == row['sha'] and rel not in table)
        table[rel] = dict(blob=sha, size=len(data), sha256=digest(data))
    for name, pin in zip(('index.json','index2.json','index3.json'), INDEX):
        raw = (S / name).read_bytes()
        check(pin == digest(raw))
        for it in json.loads(raw):
            add(S, it)
    check(len(table) == 27)
    wanted = {'PROJECT_BOUNDARY.json','config/consensus-mainline.json','config/pon-nakamoto-v1.json',
              NODE+'store.rs', NODE+'consensus.rs', NODE+'store/growth/confirmation.rs'}
    check(load(ROOT/'work382/heads.json')['observed'][0]['sha'] == COMMIT)
    for it in load(ROOT/'work382/source_check.json'):
        if it['path'] in wanted:
            add(L, it)
            check(it['matches'] and table[it['path']]['sha256'] == it['at_current'])
    check(wanted.issubset(table))
    return table

def run():
    def call(cwd, *args):
        out = subprocess.run([sys.executable, '-ISB', *args], env={}, cwd=cwd, timeout=20,
                             check=True, capture_output=True, text=True)
        return out.stdout.strip(), out.stderr.strip()
    ok, err = call(S, FRAMING, '--check')
    check(ok == 'complete version independent framing: PASS' and not err)
    out, err = call(P, '-c', 'import sys, unittest; sys.path.insert(0, "."); unittest.main(module=None)', '-v', TEST)
    check(not out and ' ... ok' in err and TEST in err and 'Ran 1 test in ' in err and err.endswith('OK'))
    return [{'selector': FRAMING+' --check','exit':0,'observed':ok},
            {'selector':TEST, 'exit':0, 'tests':1,'observed':'OK'}]

def ci(n):
    with zipfile.ZipFile(ROOT / ('p6/work/confirm/%s.zip' % n)) as z:
        identity = json.loads(z.read('source.json'))
        check(identity['tested_commit'] == COMMIT and identity['tested_tree'] == TREE
              and identity['tracked_worktree_verified'] and not identity['tests_executed_by_identity_check'])
        raw = z.read('from-zero-native/confirmation/report.json')
    report = json.loads(raw)
    rows = []
    for phase in report['phases']:
        stage = phase['independent_final_confirmation_stage']
        rows.append(dict(final_stage_present=stage is not None,
                         ended=phase['confirmation_ended_ns'] is not None,
                         confirmed=phase['client_confirmed_transactions'],
                         target=phase['finite_business_target_met']))
    return dict(artifact=n, report_sha256=digest(raw), phases=rows, finite_target=report['finite_target_met'])

def evidence():
    tree = ast.parse((P/'four_propositions_v1.py').read_text())
    entries = {x.targets[0].id: x.value for x in tree.body if isinstance(x, ast.Assign)}
    return dict(reference=ast.literal_eval(entries['REFERENCE_SOURCE']),
                pinned_inputs=len(ast.literal_eval(entries['SOURCE_BLOBS'])),
                authority={a.arg:ast.literal_eval(a.value) for a in entries['AUTHORITY'].keywords},
                lines={f.name:f.lineno for f in tree.body if isinstance(f, ast.FunctionDef)
                       and f.name in ('dependencies','_project','_demand','_utility','_upgrade','main')})

def tagged(label, *parts):
    header = b'TRNM-PON1\0' + len(label).to_bytes(2, 'little') + label.encode('ascii')
    return hashlib.sha256(header + b''.join(len(x).to_bytes(4,'little')+x for x in parts)).digest()

def models():
    # Decode the binary update directly, without importing the upstream oracle.
    fixture = load(P/'vectors/model-evolution-v5.json')
    empirical = load(S/'config/pon/model-evidence-v3.json')
    ctx = fixture['context']
    x = bytes.fromhex
    family = x(ctx['family'])
    network, params, author = (x(ctx['network']), x(ctx['parameters']), x(fixture['author']))
    examples = empirical['tasks']
    check(len(examples)==25 and all(len(t['features'])==257 and t['features'][-1]==8 for t in examples))
    def classify(q, mask):
        hit = 0
        votes = [0,0,0]
        preds = []
        for j, t in enumerate(examples):
            logits = [sum(q[i+k]*v for k,v in enumerate(t['features'])) for i in range(0,3855,257)]
            slot = max((s for s in range(3) if (mask>>s)&1),key=lambda s:logits[3+s])
            cls = max(range(3),key=lambda c:logits[c]+logits[6+3*slot+c])
            preds.append(cls)
            hit |= int(cls==t['label']) << j
            votes[slot] += 1
        return dict(hits=hit, routed=votes, predictions_sha256=digest(bytes(preds)))
    def model_bytes(weights, mask):
        return struct.pack('<4sH32s4HBB3855h',b'ILM3',3,family,1024,3,257,3,mask,0,*weights)
    weights = [0]*3855
    initial = classify(weights,7)
    controls = [classify(struct.unpack('<3855h',x(r['coefficients_le_i16_hex'])),7) for r in empirical['controls']]
    previous = tagged('integer-linear-model-artifact-v3', model_bytes(weights,7))
    check(previous.hex() == ctx['params']['factor_genesis_artifact'])
    parent = previous
    stages = []
    for number, name in enumerate(('first','second','neutral')):
        row = fixture[name]
        payload = x(row['payload'])
        mask, count = payload[6:8]
        check(payload[:6] == b'ILF3\x03\0' and payload[8:10] == b'\x00\x04' and mask==row['mask'])
        fields = [payload[i:i+32] for i in range(10,234,32)]
        check(fields[:3]==[family,parent,previous])
        rnd = number.to_bytes(8,'little')
        check(payload[234:242]==rnd)
        pos = 242
        ops = []
        for _ in range(count):
            target, rank = payload[pos:pos+2]
            pos += 2
            check(0<=target<5 and rank in (1,2) and (not ops or ops[-1][0]<target))
            f = struct.unpack_from('<%dh'%(260*rank),payload,pos)
            pos += 520*rank
            ops.append([target,rank])
            for j in range(771):
                r, c = divmod(j,257)
                delta = sum(f[r*rank+i]*f[3*rank+i*257+c] for i in range(rank))
                weights[771*target+j] += delta
                check(abs(delta)<=32767 and abs(weights[771*target+j])<=32767)
        check(pos==len(payload) and sum(o[1] for o in ops)<=3)
        encoded = model_bytes(weights,mask)
        check(encoded==x(row['model']))
        observed = classify(weights,mask)
        correct = observed['hits'].bit_count()
        baseline = max(z['hits'].bit_count() for z in controls+[stages[-1] if stages else initial])
        score = max(0,correct-baseline)*1_000_000//len(examples)
        check((correct,score)==(row['correct'],row['score']))
        artifact = tagged('integer-linear-model-artifact-v3',encoded)
        update = tagged('integer-linear-model-update-v3',network,params,family,parent,previous,rnd,encoded)
        contribution = tagged('integer-evolution-contribution-v3',network,params,author,family,parent,previous,artifact,update,rnd)
        score_bytes = score.to_bytes(8,'little')
        leaf = tagged('allocation-leaf',contribution,author,score_bytes)
        candidate = tagged('release',parent,contribution,(1000).to_bytes(8,'little'),leaf,score_bytes)
        check(fields[3:]==[artifact,update,contribution,leaf])
        check([row[k] for k in ('artifact','update','contribution','release')]==[v.hex() for v in (artifact,update,contribution,candidate)])
        stages.append(dict(observed, stage=name, enabled=mask, operations=ops,
                           payload_bytes=pos, model_bytes=len(encoded), matrix_sha256=digest(encoded[48:]),
                           declared_correct=row['correct'],declared_score=row['score'],
                           identity_tuple_sha256=digest(artifact+update+contribution+leaf+candidate)))
        previous,parent = artifact,candidate
    cfg = ctx['params']
    return dict(genesis=initial, controls=controls, candidates=stages, rows=len(examples),
                fresh=fixture['fresh_dataset_activation'],
                profile={k:cfg[k] for k in ('evaluation_profile','evaluation_threshold','model_profile',
                                             'minimum_adoption_score','max_evidence_score','not_mainnet','production_activation')})

def linked(files):
    """Retain line anchors and span identities rather than copying doc/source text."""
    prefix = 'docs/development/specs/pon/'
    py = 'formal/pon-nakamoto-v1/'
    g = 'NATIVE_GROWTH_CONFIRMATION_V1.md'
    v = 'MODEL_EVOLUTION_V5.md'
    c = 'CELL_COMPLETE_VERSION_V1.md'
    e = 'FOUR_PROPOSITIONS_EVIDENCE_VIEW_V1.md'
    mappings = [
        ('snapshot',g,18,46,NODE+'store/growth/confirmation.rs','pub fn growth_confirmations_with_progress(',False),
        ('reopen',g,70,82,NODE+'store/growth/tests/confirmation.rs','fn growth_confirmation_reaches_independent_native_receiver_and_cold_reopen(',False),
        ('depth_work',g,33,39,NODE+'store/growth/tests/confirmation.rs','fn growth_confirmation_uses_required_work_after_legal_difficulty_decrease(',False),
        ('successor',v,182,206,py+'test_model_evolution_oracle.py','def test_committed_context_wire_model_and_successor_vectors(',True),
        ('score_input',v,144,155,py+'model_evolution_oracle.py','def witness(',True),
        ('framing',c,32,50,FRAMING,'def vector(',True),
        ('four_replay',e,107,119,py+'four_propositions_v1.py','def main(',False)]
    out={}
    for key,spec,first,last,src,needle,called in mappings:
        doc=prefix+spec
        lines=(S/doc).read_bytes().splitlines(keepends=True)
        check(last<=len(lines) and doc in files and src in files)
        found=[i for i,l in enumerate(((S/src) if (S/src).exists() else (L/src)).read_text().splitlines(),1)
               if needle in l]
        check(len(found)==1)
        out[key]=dict(spec=doc,lines=[first,last],span_sha256=digest(b''.join(lines[first-1:last])),
                      entry=src,symbol=needle.split('(')[0].split()[-1],line=found[0],invoked_by_selected_python=called)
    return out

def main():
    files = source()
    plan = load(ROOT/'recap344/chain.json')
    check(plan['pin']==COMMIT)
    cfg = load(S/'config/pon/devnet-v1.json')
    policy = load(L/'config/pon-nakamoto-v1.json')
    state = load(L/'config/consensus-mainline.json')
    tcv = load(P/'vectors/cell-complete-version-v1.json')
    wire = bytes.fromhex(tcv.pop('wire_hex'))
    tcv.pop('scope')
    # Compact binary reproducible by the frozen public fixture, no raw model payload.
    import zlib,base64
    tcv['wire_zlib_b64'] = base64.b64encode(zlib.compress(wire,9)).decode()
    tcv['wire_sha256'] = digest(wire)
    tests = run()
    data = dict(commit=COMMIT, tree=TREE, files=files, links=linked(files), plan_prior_metadata=plan['files'][0], checks=tests,
                evidence=evidence(), cells=tcv, v5=models(), historical_native=[ci(a) for a in (17919531726,17922745514)],
                devnet={k:cfg[k] for k in ('initial_target_hex','pow_limit_hex','confirmation_depth',
                         'confirmation_work_multiplier','retarget_interval','retarget_factor','target_spacing_seconds')},
                policy={k:policy[k] for k in ('fork_choice','confirmation','quality_weighted_chainwork','validator_voting')},
                flags={k:state[k] for k in ('runtime_implemented','work_profile_qualified','production_candidate',
                       'production_consensus_activation','public_testnet_ready','release_ready')})
    check(source()==files)
    print(json.dumps(data,sort_keys=True,indent=2))

if __name__ == '__main__':
    main()
