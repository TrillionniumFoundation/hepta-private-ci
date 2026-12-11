"""Portable original-byte verification and optional frozen-math replay.

No Rust binary, model forward, optimizer, network access or deployment is used.
"""
from pathlib import Path, PurePosixPath
from fractions import Fraction as F
import argparse
import gzip
import hashlib
import importlib.util
import io
import json
import lzma
import re
import struct
import sys
import tarfile
import time

IMPL = '346d8eb601404f63404999690d14344ee69c7bd7c6f3f252eb51f88e3f963512'
ROOT = Path(__file__).resolve().parent


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(name):
    return json.loads((ROOT/name).read_bytes())


def pinned(name, expected):
    p = PurePosixPath(name)
    need(not p.is_absolute() and '..' not in p.parts, 'relative artifact path')
    raw = (ROOT/name).read_bytes()
    need(len(raw) == expected['bytes'] and sha(raw) == expected['sha256'], 'artifact SHA '+name)
    return raw


def module(name, identity):
    spec = importlib.util.spec_from_file_location(identity, ROOT/name)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def source_identity():
    name = 'qualification/fit53-cost-only-ndu-20261204/reader/src/source_identity.rs'
    path = ROOT/'native/source'/name
    pattern = r'\(\s*"([^"\n]+)"\s*,\s*include_bytes!\("([^"\n]+)"\)\s*,?\s*\)'
    pairs = re.findall(pattern, path.read_text())
    need(len(pairs) == 16, 'exact ordered native source population')
    digest = hashlib.sha256(b'hepta.fit53-cost-only-reader-source.v1\0')
    files = []
    for logical, included in pairs:
        p = ROOT/'native/source'/logical
        need(p.resolve() == (path.parent/included).resolve(), 'include_bytes path agrees')
        raw = p.read_bytes(); name_raw = logical.encode()
        digest.update(struct.pack('<Q', len(name_raw))); digest.update(name_raw)
        digest.update(struct.pack('<Q', len(raw))); digest.update(raw)
        files.append({'path':logical, 'bytes':len(raw), 'sha256':sha(raw)})
    need(digest.hexdigest() == IMPL, 'ordered native implementation SHA')
    return files


def native_cases(files, deep):
    index = read_json('native/INDEX.json')
    execution = read_json('native/evidence/EXECUTION.json')
    need(execution['schema'] == 'hepta.cost-only-native-matrix-execution.v1' and
         execution['status'] == 'PASS' and execution['source_and_inputs_unchanged'] and execution['new_optimizer_calls'] == 0 and
         execution['new_worlds'] == 0 and execution['effect_authorized'] is False, 'original native execution')
    need(len(index['cases']) == len(execution['cases']) == 10, 'ten original native cases')
    for key in ('source_files','evidence_files','extra_evidence_files'):
        for entry in index[key]:
            pinned(entry['path'], entry)
    exact = module('native/verify_cost_only.py','frozen_native_fraction_auditor') if deep else None
    responses, report = {}, []
    for entry in index['cases']:
        name = entry['name']; packed = pinned(entry['archive']['path'], entry['archive'])
        expected = {x['name']:x for x in entry['members']}
        need(len(expected) == 3, 'one whole request/response/stderr case')
        with tarfile.open(fileobj=io.BytesIO(packed), mode='r:xz') as archive:
            members = archive.getmembers()
            need(len(members) == 3 and {m.name for m in members} == set(expected) and
                 all(m.isfile() for m in members), 'exact regular case members')
            raw = {m.name:archive.extractfile(m).read() for m in members}
        for member, data in raw.items():
            pin = expected[member]
            need(len(data) == pin['bytes'] and sha(data) == pin['sha256'], 'original case bytes '+member)
        request_raw = raw[name+'.request.json']; response_raw = raw[name+'.response.json']
        request, response = map(json.loads, (request_raw, response_raw))
        old = next(x for x in execution['cases'] if x['name'] == name)
        need(sha(request_raw) == old['request_sha256'] and sha(response_raw) == old['response_sha256'], 'execution bytes binding')
        need(response['request_sha256'] == sha(request_raw), 'native request digest')
        for stem in ('original','candidate'):
            value = sha(request[stem+'_json'].encode())
            need(value == request['expected_'+stem+'_sha256'] == response[stem+'_sha256'], 'exact checkpoint '+stem)
        reference = sha(request['environment_reference_json'].encode())
        need(reference == request['expected_environment_reference_sha256'] == response['environment_reference_sha256'], 'exact reference bytes')
        need(request['expected_implementation_sha256'] == IMPL and
             response['source_identity']['implementation_sha256'] == IMPL and
             response['source_identity']['files'] == files, 'response native source identity')
        need(response['profile'] == request['profile'] and response['optimizer_calls'] == 0 and
             response['new_worlds_drawn'] == 0 and response['effect_authorized'] is False and
             response['incumbent_adoption'] is False and response['artifacts_published'] is False and
             response['production_eligible'] is False, 'read-only disclosed reader scope')
        q = response['quality']
        need(q['environment_law'] == request['environment_law'] == entry['law'] == old['law'], 'separate environment laws')
        need(q['complete_requested_cohort_evaluated'] and q['worlds_requested'] == q['worlds_checked'] ==
             len(q['worlds']) == 2 and q['native_states'] == 792 and q['augmented_contexts'] == 5219, 'full original cohort')
        need(q['accepted'] == old['accepted'] and q['all_context_noninferiority'] == old['all_context_noninferiority'], 'original verdict binding')
        need(request['declared_edit_cost'] == request['minimum_net_gain'] ==
             q['declared_edit_cost'] == q['minimum_net_gain'] == 0, 'unpriced scientific gate')
        for world, inputs in zip(q['worlds'], request['worlds'], strict=True):
            need(world['public_sha256'] == sha(inputs['public_json'].encode()), 'public bytes binding')
            need(world['native_states'] == len(world['rows']), 'native state count')
        detail = {'name':name, 'accepted':q['accepted'], 'all_context_noninferiority':q['all_context_noninferiority'],
                  'strict_negative_contexts':[w['all_contexts']['strict_negative'] for w in q['worlds']]}
        if deep:
            detail['replayed_exact_worlds'] = [exact.audit_world(w) for w in q['worlds']]
        responses[name] = (response_raw, response)
        report.append(detail)
    return responses, report


def continuous(responses, deep):
    original = read_json('continuous/original/RESULT.json')
    seal_raw = (ROOT/'continuous/original/SEAL.json').read_bytes(); seal = json.loads(seal_raw)
    need(original['seal_sha256'] == sha(seal_raw), 'continuous original seal')
    need(seal['execution_sha256'] == sha((ROOT/'native/evidence/EXECUTION.json').read_bytes()), 'continuous native execution lineage')
    for name, expected in seal['source'].items():
        need(sha((ROOT/'continuous/original'/name).read_bytes()) == expected, 'continuous original source')
    replay = module('continuous/original/certify.py','frozen_continuous_certificate') if deep else None
    report = []
    for case in original['cases']:
        name = case['name']; response_raw, response = responses[name]
        need(sha(response_raw) == case['native_response_sha256'] == seal['responses'][name+'.response.json'], 'continuous response lineage')
        entry = case['complete_knots']
        raw = gzip.decompress(pinned('continuous/streams/'+entry['path'], entry))
        lines = raw.splitlines(keepends=True)
        need(all(line.endswith(b'\n') for line in lines), 'complete knot records')
        parsed = [(line,json.loads(line)) for line in lines]
        need(all(row['world'] in ('0','1') for _,row in parsed), 'two knot worlds')
        for ordinal, prior in enumerate(case['worlds']):
            rows = [(line,row) for line,row in parsed if row['world'] == str(ordinal)]
            need(sha(b''.join(line for line,_ in rows)) == prior['all_knots_sha256'], 'world raw knot hash')
            counts = {k:0 for k in prior['counts']}; counts['knots'] = len(rows)
            negative, uncertain, seen = set(), set(), set()
            lows, highs, worst = [], [], None
            graph = response['quality']['worlds'][ordinal]['rows']
            root = None
            for _,row in rows:
                i,c = row['native_state_index'],row['cost_q32_units']; key=(i,c)
                need(key not in seen and 0 <= i < len(graph) and c >= 0, 'unique knot state/cost')
                seen.add(key)
                need(row['state_sha256'] == graph[i]['state_sha256'] and F(row['initial_cost']) == F(c,1<<32), 'knot state/cost identity')
                lo,hi = map(F,row['delta']); need(lo <= hi, 'ordered knot interval')
                lows.append(lo);highs.append(hi)
                if hi < 0: counts['strict_negative'] += 1;negative.add(i)
                elif lo < 0: counts['unresolved'] += 1;uncertain.add(i)
                elif lo == hi == 0: counts['exact_zero'] += 1
                elif lo > 0: counts['strict_positive'] += 1
                else: counts['nonnegative_zero_lower'] += 1
                if worst is None or hi < F(worst['delta'][1]):worst=row
                if key == (0,0):root=row['delta']
            need(counts == prior['counts'] and len(negative) == prior['strict_negative_states'] and
                 len(uncertain) == prior['unresolved_states'], 'knot exhaustive counts')
            need(str(min(lows)) == prior['minimum_lower_endpoint'] and str(min(highs)) == prior['minimum_upper_endpoint'] and
                 root == prior['root_delta'] and worst == prior['worst_upper_bound_witness'], 'knot extrema and root')
            if deep:
                stream=io.BytesIO(); computed=replay.certify_world(response['quality']['worlds'][ordinal],stream,str(ordinal))
                need(computed == prior and stream.getvalue() == b''.join(line for line,_ in rows), 'full continuous mathematical replay')
            report.append({'name':name,'world':ordinal,'knots':len(rows),'status':prior['status'],'raw_hash_matched':True})
    need(len(report) == 20, 'twenty original continuous world streams')
    return report


def objective(deep):
    original = read_json('objective/original/RESULT.json')
    old_seal_raw=(ROOT/'objective/original/SEAL.json').read_bytes();old_seal=json.loads(old_seal_raw)
    need(original['seal_sha256'] == sha(old_seal_raw), 'objective original seal')
    recovery=read_json('objective/recovery/RESULT.json')
    need(recovery['status'] == 'PASS' and recovery['new_native_calls'] == recovery['new_optimizer_calls'] == 0,
         'explicit table record recovery')
    inputs={}
    for item in old_seal['inputs']:
        packed=(ROOT/'objective/inputs'/Path(item['path']).name).read_bytes()
        need(sha(packed)==item['compressed_sha256'],'objective original compressed input')
        raw=gzip.decompress(packed);need(sha(raw)==item['response_sha256'],'objective original raw input')
        value=json.loads(raw);need(value['quality']['environment_law']==item['law'],'objective law')
        inputs[item['law']]=value
    checker=module('objective/independent/verify_all_actions.py','frozen_independent_greedy_checker') if deep else None
    report=[]
    for entry in recovery['tables']:
        payload=lzma.decompress(pinned(entry['path'],entry))
        summary=next(w for w in original['worlds'] if w['table']['path']==
                     entry['law']+'.world'+str(entry['world_ordinal'])+'.all_actions.json.gz')
        need(sha(payload)==entry['raw_sha256']==summary['table']['sha256'] and len(payload)==entry['raw_bytes'], 'whole original objective table')
        need(entry['original_gzip_sha256']==summary['table']['compressed_sha256'], 'original gzip identity retained')
        table=json.loads(payload);need(len(table)==entry['contexts']==summary['table']['contexts'], 'complete objective table population')
        detail={'law':entry['law'],'world':entry['world_ordinal'],'contexts':len(table),'original_raw_hash_matched':True,
                'objective_mismatch_counts':summary['objective_mismatch_counts'],'cost_alias_counts':summary['cost_alias_counts']}
        if deep:
            world=inputs[entry['law']]['quality']['worlds'][entry['world_ordinal']]
            detail['independent_greedy_replay']=checker.check_world(world,summary,table)
        report.append(detail)
    need(len(report)==4,'four complete objective tables')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--deep',action='store_true',help='Replay the frozen Fraction and independent greedy mathematical checkers')
    args=parser.parse_args();need(not sys.flags.optimize,'Python -O is unsupported')
    sys.dont_write_bytecode=True
    started=time.monotonic();cpu=time.process_time()
    manifest_raw=(ROOT/'MANIFEST.json').read_bytes();need(sha(manifest_raw)==args.manifest_sha256,'external manifest pin')
    manifest=json.loads(manifest_raw)
    files=manifest['files'];need(len(files)==len({x['path'] for x in files}),'unique manifest population')
    for entry in files:
        need(entry['bytes']<=512000,'per-blob limit');pinned(entry['path'],entry)
    expected={x['path'] for x in files}|{'MANIFEST.json'}
    actual={str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    need(actual==expected,'no missing or unmanifested bundle file')
    source=source_identity();responses,native=native_cases(source,args.deep)
    cont=continuous(responses,args.deep);obj=objective(args.deep)
    need((ROOT/'MANIFEST.json').read_bytes()==manifest_raw,'manifest unchanged')
    for entry in files:pinned(entry['path'],entry)
    print(json.dumps({'schema':'hepta.ndu-math-research-portable-verification.v1','status':'PASS',
        'manifest_sha256':args.manifest_sha256,'manifest_files':len(files),'native_implementation_sha256':IMPL,
        'native_cases':native,'continuous_worlds':cont,'objective_worlds':obj,
        'deep_frozen_math_replay':args.deep,'new_native_calls':0,'new_optimizer_calls':0,'new_worlds':0,
        'wall_seconds':time.monotonic()-started,'cpu_seconds':time.process_time()-cpu},sort_keys=True,indent=2))


if __name__=='__main__':
    main()
