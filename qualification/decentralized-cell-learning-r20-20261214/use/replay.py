"""Pinned original-ridge-v1 replay: public first utterance -> CellHeadV1 -> terminal row.

The original ridge and the later purged 2-bit edge experiment are distinct models.
This module never trains or compiles either.  The terminal rows are retained native
simulations; this invocation executes the exact local integer readout only.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import sys
from uuid import UUID
from account import digest, enc, sha, purpose_key, integer, PURPOSE_NAMESPACE

Q = 2**24
MODES = ('original', 'joint')
SCHEMA = dict(version=1, dimensions=512, input='normalized-first-pure-user-turn',
    normalization='lower then whitespace split/join',
    forms=['w+regex-[a-z]+-words', 'g+all-length-4-character-substrings'],
    hashing='blake2s-digest-size-2-little-endian-modulo-512',
    pooling='set-presence', wire='binary-q24', bias='separate')
DECODER = dict(version=1, goal_order=['service','data','mms'], region_order=[False,True],
    formula='2*argmax(logits[0:3])+argmax(logits[3:5])', tie='lowest-index',
    uncertainty='constant-zero-is-no-calibration-claim')


def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def simulations(path):
    """One simulation at a time; no full 37--51 MB JSON object materialization.

    The exact top-level layout is checked against the pinned four public files.
    raw_decode understands escaped quotes/braces; a fixture tests chunk boundaries.
    """
    decoder = json.JSONDecoder()
    with Path(path).open(encoding='utf-8') as f:
        for line in f:
            if re.fullmatch(r'    "simulations": \[\s*', line):
                break
        else:
            raise ValueError('pinned simulations array not found')
        buf = ''
        eof = False
        while True:
            buf = buf.lstrip()
            if buf.startswith(','):
                buf = buf[1:].lstrip()
            if buf.startswith(']'):
                return
            try:
                item, end = decoder.raw_decode(buf)
            except json.JSONDecodeError:
                if eof:
                    raise ValueError('truncated simulation array')
                more = f.read(65536)
                eof = not more
                buf += more
                if len(buf) > 8*1024*1024:
                    raise ValueError('single simulation exceeds local streaming limit')
                continue
            if not isinstance(item, dict):
                raise ValueError('simulation object required')
            yield item
            buf = buf[end:]


def first(messages):
    if len(messages) < 2 or messages[0]['role'] != 'assistant':
        return ''
    t = messages[1]
    if t['role'] != 'user' or t.get('tool_calls') or not isinstance(t.get('content'),str):
        return ''
    return ' '.join(t['content'].lower().split())


def encode(text):
    forms = ['w'+word for word in re.findall('[a-z]+',text)]
    forms += ['g'+text[i:i+4] for i in range(len(text)-3)]
    bits = 0
    for form in set(forms):
        bits |= 1 << (int.from_bytes(hashlib.blake2s(form.encode(),digest_size=2).digest(),'little')%512)
    return bits.to_bytes(64,'little').hex()


def vector(input_hex):
    raw = bytes.fromhex(input_hex)
    if len(raw) != 64:
        raise ValueError('exactly 512 binary input features required')
    i = int.from_bytes(raw,'little')
    return [(i>>j)&1 for j in range(512)]


def extract(tau, manifest):
    split_key = 'data/tau2/domains/telecom/split_tasks.json'
    task_key = 'data/tau2/domains/telecom/tasks.json'
    assert file_sha(tau/split_key) == manifest[split_key]
    assert file_sha(tau/task_key) == manifest[task_key]
    split = read(tau/split_key)
    test = {k:i for i,k in enumerate(split['test'])}
    assert len(test) == 40 and len(split['train']) == 74
    train_text, train_bits, rows, count, ids = set(), set(), [], Counter(), set()
    paths = sorted(k for k in manifest if '/results/' in k)
    assert len(paths) == 4
    for source, path in enumerate(paths):
        assert file_sha(tau/path) == manifest[path]
        for rec in simulations(tau/path):
            sid, task = rec['id'], rec['task_id']
            assert str(UUID(sid)) == sid and sid not in ids
            ids.add(sid); count[(task,source)] += 1
            text = first(rec['messages']); bits = encode(text)
            assert text
            if task in test:
                rows.append(dict(source=source, simulation_id=sid, task_index=test[task],
                    utterance_sha256=sha(text), input_hex=bits))
            else:
                assert task in split['train']
                train_text.add(sha(text)); train_bits.add(bits)
    assert count == Counter({(k,j):4 for k in split['train']+split['test'] for j in range(4)})
    assert len(rows) == 640 and len(ids) == 1824
    return dict(schema='r20-original-ridge-public-input-panel-v1', rows=rows,
        task_ids=split['test'], task_set_sha256=manifest[task_key],
        split_sha256=manifest[split_key], source_sha256=[manifest[p] for p in paths],
        overlap=dict(text=sum(r['utterance_sha256'] in train_text for r in rows),
                     encoding=sum(r['input_hex'] in train_bits for r in rows)), total_simulations=len(ids))


def registry(panel):
    rows = []
    for r in panel['rows']:
        task_id = panel['task_ids'][r['task_index']]
        cluster = digest(['tau-telecom-common-task-v1',panel['task_set_sha256'],task_id])
        for mode in MODES:
            descriptor = dict(namespace=PURPOSE_NAMESPACE,task_set_sha256=panel['task_set_sha256'],
                source_sha256=panel['source_sha256'][r['source']],simulation_id=r['simulation_id'],mode=mode)
            rows.append(dict(purpose=purpose_key(descriptor), descriptor=descriptor, task_key=cluster,
                task_index=r['task_index'], mode=mode, input_hex=r['input_hex'],
                utterance_sha256=r['utterance_sha256']))
    assert len({r['purpose'] for r in rows}) == 1280
    assert len({r['task_key'] for r in rows}) == 40
    return rows


def bundle(intent, telecom):
    paths = [intent/'intent.py', intent/'design.md', intent/'evidence/weights.json',
        intent/'evidence/results.json', intent/'evidence/table.json', telecom/'wire.py',
        telecom/'manifest.json', telecom/'world.py', telecom/'stage.py', telecom/'repair.py',
        telecom/'shift.py', telecom/'evidence/merged.json',telecom/'evidence/merged.hia']
    pins = {}
    for path in paths:
        base = intent if path.is_relative_to(intent) else telecom
        pins[('intent/' if base == intent else 'telecom/')+str(path.relative_to(base))] = file_sha(path)
    saved = read(intent/'evidence/results.json')
    w = read(intent/'evidence/weights.json')
    assert len(w) == 513 and all(len(row)==5 for row in w)
    for row in w:
        for n in row:integer(n,-8*Q,8*Q)
    raw = b''.join(struct.pack('<i',n) for row in w for n in row)
    assert sha(raw) == saved['fit_sha256']
    terminal=read(intent/'evidence/table.json')
    device=read(telecom/'evidence/merged.json')
    return dict(schema='r20-original-ridge-replay-bundle-v1', source_pins=pins,
        weights_q24=w, weight_i32le_sha256=sha(raw), native_machine_sha256=saved['machine'],
        device_profile=device, device_canonical_sha256=digest(device),
        terminal=terminal,terminal_canonical_sha256=digest(terminal),
        expected=saved['arms']['ridge'], expected_overlap=saved['overlap'])


class Engine:
    def __init__(self, bundle, wire_path):
        bundle = deepcopy(bundle)
        self._b = bundle
        assert digest(bundle['terminal']) == bundle['terminal_canonical_sha256']
        assert digest(bundle['device_profile']) == bundle['device_canonical_sha256']
        raw=b''.join(struct.pack('<i',integer(n,-8*Q,8*Q)) for row in bundle['weights_q24'] for n in row)
        assert sha(raw) == bundle['weight_i32le_sha256']
        assert file_sha(wire_path) == bundle['source_pins']['telecom/wire.py']
        spec = importlib.util.spec_from_file_location('r20_use_original_wire',wire_path)
        wire = importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
        self.wire = wire
        self.w = [[row[j] for row in bundle['weights_q24'][:-1]] for j in range(5)]
        self.bias = list(bundle['weights_q24'][-1])
        self.box = [[self.bias[j]+sum(min(0,v) for v in col),
                     self.bias[j]+sum(max(0,v) for v in col)] for j,col in enumerate(self.w)]
        assert all(-8*Q <= lo <= hi <= 8*Q for lo,hi in self.box)
        self.encoder = bytes.fromhex(digest(SCHEMA))
        self.weights = self.w+[[0]*512 for _ in range(2)]
        self.biases = self.bias+[0,0]
        d = bundle['device_profile']
        de = bytes.fromhex(digest(dict(features=d['features'],type='binary_q24',version=1)))
        self.device_head = wire.evaluate('r20-telecom-merged',1,de,[0]*21,
                                         d['weights_q24'],d['bias_q24'])['head_digest']

    def deployment(self, generation=1):
        integer(generation,1)
        h = self.wire.evaluate('r20-use-original-ridge',generation,self.encoder,[0]*512,
                               self.weights,self.biases)['head_digest']
        return deepcopy(dict(schema='r20-local-complete-deployment-v1', profile='original-ridge-v1',
            generation=generation, language_head=h, encoder=SCHEMA, decoder=DECODER,
            device_head=self.device_head, device_machine_sha256=self._b['native_machine_sha256'],
            weights_i32le_sha256=self._b['weight_i32le_sha256'], source_pins=self._b['source_pins'],
            terminal_kind='retained-native-simulator-table-not-live-user-outcome'))

    def expected(self, reg, snap):
        if enc(snap['deployment']) != enc(self.deployment(snap['deployment']['generation'])):
            raise ValueError('unsupported deployment descriptor')
        x = vector(reg['input_hex'])
        out = self.wire.evaluate('r20-use-original-ridge',snap['deployment']['generation'],
            self.encoder,[v*Q for v in x],self.weights,self.biases)
        if 'error' in out or out['abstain']:
            raise ValueError('invalid language head output')
        z = out['logits_q24']
        message = 2*max(range(3),key=lambda j:z[j])+max(range(2),key=lambda j:z[j+3])
        ti, mi = reg['task_index'], MODES.index(reg['mode'])
        metrics = list(self._b['terminal'][ti][mi][message])
        terminal = dict(table_sha256=self._b['source_pins']['intent/evidence/table.json'],
            entry=[ti,mi,message], metrics=metrics, device_head=self.device_head,
            device_machine_sha256=self._b['native_machine_sha256'])
        terminal['identity'] = digest(terminal)
        return dict(schema='r20-local-use-claim-v1', purpose=reg['purpose'], task_key=reg['task_key'],
            mode=reg['mode'], revision=snap['revision'], head=snap['head'], frontier=snap['frontier'],
            registry_root=snap['registry_root'], input_sha256=sha(bytes.fromhex(reg['input_hex'])),
            language_head=out['head_digest'], action_digest=out['action_digest'],logits_q24=z,
            message=message, terminal=terminal)

    def verifier(self, book):
        return lambda reg, claim:self.expected(reg,book.snapshot(claim['revision']))
