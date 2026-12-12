#!/usr/bin/env python3
"""Verify portable fixed-B Q147 evidence using Python's standard library only.

The exact proof is conditional on the archived native state/hidden words and
reference-oracle intervals. Full graph provenance requires the private owner
inputs; this program does not rerun a model, optimizer or CTMC constructor.
"""
from fractions import Fraction as F
from pathlib import Path, PurePosixPath
import argparse
import ast
import copy
import gzip
import hashlib
import io
import json
import math
import struct
import sys
import tarfile

N = 147
EPSILON = F(1, 2**20)
TERMINAL = (0, 4, 5)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def match(raw, pin):
    require(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'byte identity mismatch')


def unpack_hex(value, count):
    values = struct.unpack('<'+'d'*count, bytes.fromhex(value))
    require(all(math.isfinite(x) for x in values), 'nonfinite native word')
    return [F.from_float(x) for x in values]


def archive(raw):
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:*') as source:
        for member in source:
            p = PurePosixPath(member.name)
            require(member.isfile() and not p.is_absolute() and '..' not in p.parts, 'unsafe archive member')
            require(member.name not in files and member.size <= 10_000_000, 'duplicate or oversized member')
            files[member.name] = source.extractfile(member).read()
    return files


def packages(root, names):
    files = {}
    for name in names:
        part = archive((root/name).read_bytes())
        require(not (set(files)&set(part)), 'duplicate cross-asset member')
        files.update(part)
    return files


def npy_f64(raw, count):
    require(raw[:8] in (b'\x93NUMPY\x01\x00', b'\x93NUMPY\x02\x00'), 'unsupported npy header')
    size = 2 if raw[6] == 1 else 4
    length = int.from_bytes(raw[8:8+size], 'little')
    require(length <= 65536, 'oversized npy metadata')
    offset = 8+size+length
    header = ast.literal_eval(raw[8+size:offset].decode('latin1'))
    require(header == {'descr':'<f8', 'fortran_order':False, 'shape':(count,)}, 'unexpected dual array layout')
    return unpack_hex(raw[offset:].hex(), count)


def action_rows(context, binding, anchor, case):
    target = context['target']
    hidden = unpack_hex(context['hidden_hex'], 49)
    require(context['hidden_hex'] == binding['hidden_hex'], 'hidden subset mismatch')
    require(hidden[-1] == 1 and all(abs(h) <= 1 for h in hidden), 'hidden range')
    native = binding['native_cases'][case]
    scores = unpack_hex(native['scores_hex'], 6)
    legal = native['legal']
    require(len(legal) == 6 and all(legal[a] for a in TERMINAL), 'terminal legal set')
    terminal = max(TERMINAL, key=lambda a:(scores[a], -a))
    require(target['terminal'] == terminal, 'fixed B winner mismatch')
    terminal_score = scores[terminal]
    require(F.from_float(target['terminal_score']) == terminal_score, 'terminal score mismatch')
    oracle = {int(a):(F(v['lo']),F(v['hi'])) for a,v in target['oracle_q'].items()}
    require(set(oracle) == {terminal}|{a for a in (1,2,3) if legal[a]}, 'restricted oracle action set')
    require(all(lo <= hi for lo,hi in oracle.values()), 'reversed oracle interval')
    chosen = target['target']
    require(chosen in oracle and len(oracle) > 1, 'missing target competitor')
    gap = oracle[chosen][0]-max(v[1] for a,v in oracle.items() if a != chosen)
    require(gap >= F(target['unique_gap_lower']) > EPSILON, 'target not strictly unique above epsilon')
    q, errors = {}, {}
    u, eta = F(1,2**53), F(1,2**1074)
    for a in (1,2,3):
        weights = anchor[(a-1)*49:a*49]
        absolute = sum(abs(h)*(abs(w)+16) for h,w in zip(hidden,weights))
        require(absolute < 2**100, 'overflow envelope invalid')
        q[a] = sum(h*w for h,w in zip(hidden,weights))
        errors[a] = (98*u*absolute+98*eta)/(1-98*u)
        require(F(context['errors_rederived'][str(a)]) == errors[a], 'wrong exact dot envelope')
        require(F(target['native_error_upper'][str(a)]) == errors[a], 'producer error envelope mismatch')
        require(abs(scores[a]-q[a]) <= errors[a], 'baseline native score outside dot envelope')
    if chosen in TERMINAL:
        triples = [(a,0,terminal_score-q[a]+errors[a]) for a in (1,2,3) if a in oracle]
    else:
        triples = [(0,chosen,q[chosen]-terminal_score+errors[chosen])]
        triples += [(a,chosen,q[chosen]-q[a]+errors[chosen]+errors[a])
                    for a in (1,2,3) if a in oracle and a != chosen]
    rows = []
    for plus,minus,rhs in triples:
        co = {}
        for a,sign in ((plus,1),(minus,-1)):
            if a:
                co.update({49*(a-1)+j:sign*h for j,h in enumerate(hidden) if h})
        rows.append((co,rhs))
    return rows


def norm_row(index):
    require(0 <= index < 883, 'invalid norm row')
    if index < 294:
        j, side = divmod(index,2)
        return {j:F(1 if side == 0 else -1), j+147:F(-1)}, F(0)
    if index == 294:
        return {j:F(1) for j in range(147,294)}, F(128)
    j, side = divmod(index-295,2)
    return {j:F(1 if side == 0 else -1)}, F(16 if side == 0 or j < 147 else 0)


def certificate_check(cert, inputs, supplement, dual, case):
    require(cert['case'] == case and cert['status'] == 'CERTIFIED_NECESSARY_RELAXATION_INFEASIBLE', 'case status')
    anchor = unpack_hex(inputs['q147_anchor_f64_le_hex'],147)
    require(sha(bytes.fromhex(inputs['q147_anchor_f64_le_hex'])) == inputs['q147_anchor_sha256'], 'anchor pin')
    count = supplement['matrices'][case]['action_constraints']
    require(len(dual) == count+883, 'dual length')
    selected = {i:y for i,y in enumerate(dual) if y > 0}
    rows = cert['witness_rows']
    require(len(rows) == len(selected) == cert['nonzero_multipliers'], 'nonzero multiplier count')
    require({r['row'] for r in rows} == set(selected), 'dual support mismatch')
    residual, weighted = [F(0)]*294, F(0)
    for witness in rows:
        index = witness['row']; weight = F(witness['weight'])
        require(weight == selected[index] and weight > 0, 'nonpositive or mismatched multiplier')
        co = {int(j):F(a) for j,a in witness['coefficients'].items()}
        rhs = F(witness['rhs']); context = witness['semantic_context']
        if index < count:
            require(context is not None, 'missing action semantics')
            target = context['target']
            require(target['hidden_id'] == context['hidden_id'], 'target hidden id mismatch')
            binding = inputs['hidden_subset'][str(context['hidden_id'])]
            candidate_rows = action_rows(context,binding,anchor,case)
            require(target['row_end']-target['row_start'] == len(candidate_rows), 'target row span')
            offset = index-target['row_start']
            require(0 <= offset < len(candidate_rows), 'target row index')
            expected = candidate_rows[offset]
        else:
            require(context is None, 'unexpected norm-row action context')
            expected = norm_row(index-count)
        require((co,rhs) == expected, 'row is not the declared necessary relaxation')
        for j,a in co.items():
            require(0 <= j < 294, 'coefficient dimension')
            residual[j] += weight*a
        weighted += weight*rhs
    minimum = -16*sum(abs(x) for x in residual[:147])+16*sum(min(F(0),x) for x in residual[147:])
    contradiction = minimum-weighted
    require(residual == [F(v) for v in cert['residual']], 'residual mismatch')
    require(weighted == F(cert['weighted_rhs']) and minimum == F(cert['minimum_box_linear_form']), 'weighted algebra mismatch')
    require(contradiction == F(cert['contradiction']) and contradiction > 0, 'no exact positive contradiction')
    return {'nonzero_multipliers':len(rows),'contradiction':str(contradiction),
            'contradiction_display':float(contradiction),'status':'PASS_EXACT_BOUNDED_CONTRADICTION'}


def terminal_check(data):
    counts, seen = {'iid':0,'ood':0}, set()
    for w in data['witnesses']:
        require(w['legal'] == [True,False,False,False,True,True] and w['state']['tick'] == 6, 'nonterminal witness')
        before = unpack_hex(w['original_scores_hex'],6)
        after = unpack_hex(w['compiled_b_scores_hex'],6)
        a = max(TERMINAL,key=lambda j:(before[j],-j))
        b = max(TERMINAL,key=lambda j:(after[j],-j))
        require((a,b) == (w['original_action'],w['compiled_b_action']), 'terminal selection mismatch')
        probabilities = unpack_hex(w['endpoint_band_hex'],2)
        require(0 <= probabilities[0] <= probabilities[1] <= 1, 'invalid endpoint band')
        signs = {0:0,4:-1,5:1}
        delta = sorted((signs[b]-signs[a])*(2*p-1) for p in probabilities)
        require(delta == [F(x) for x in w['delta_interval']] and delta[1] < 0, 'terminal loss not certified')
        key = (w['domain'],w['ordinal'],w['state_index'])
        require(key not in seen, 'duplicate terminal witness')
        seen.add(key); counts[w['domain']] += 1
    require(counts == data['counts'] == {'iid':333,'ood':189} and len(seen) == data['states'] == 522, 'terminal count')
    return counts


def rejection_controls(certs,inputs,supplement,duals,terminal):
    controls = []
    for label, mutate in [('negative_multiplier',lambda c:c['witness_rows'][0].update(weight='-1')),
                          ('forged_zero_residual',lambda c:c.update(residual=['0']*294)),
                          ('nonunique_target',lambda c:c['witness_rows'][0]['semantic_context']['target'].update(unique_gap_lower='0'))]:
        altered = copy.deepcopy(certs['trained_b']); mutate(altered)
        try:
            certificate_check(altered,inputs,supplement,duals['trained_b'],'trained_b')
        except ValueError:
            controls.append(label)
        else:
            raise ValueError('corrupted proof accepted: '+label)
    altered = copy.deepcopy(terminal); altered['witnesses'][0]['compiled_b_action']=0
    try:
        terminal_check(altered)
    except ValueError:
        controls.append('forged_terminal_action')
    else:
        raise ValueError('corrupted terminal witness accepted')
    return controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--self-test',action='store_true')
    args = parser.parse_args()
    manifest = json.loads((args.root/'MANIFEST.json').read_bytes())
    for name,pin in manifest['files'].items():
        require(pin['bytes'] <= 512000, 'repository blob limit')
        match((args.root/name).read_bytes(),pin)
    packaging = json.loads((args.root/'PACKAGING_V2.json').read_bytes())
    files = packages(args.root,packaging['packages']['q147'])
    members = json.loads(files['MEMBERS.json'])['files']
    require(set(files) == set(members)|{'MEMBERS.json'}, 'incomplete original proof members')
    for name,pin in members.items(): match(files[name],pin)
    attribution = packages(args.root,packaging['packages']['attribution'])
    require(set(attribution) == set(packaging['attribution_members']), 'incomplete attribution members')
    for name,pin in packaging['attribution_members'].items(): match(attribution[name],pin)
    original = json.loads(files['original/PROTOCOL.json'])
    supplement = json.loads(files['recovery/SUPPLEMENT_PROTOCOL.json'])
    inputs = json.loads(files['PROOF_INPUTS.json'])
    match(files['original/PROTOCOL.json'],supplement['original_protocol'])
    require(sha(files['original/PROTOCOL.json']) == '1b969f1c65247dc6742ca9182c71d56205809bc7997d169982233163cd5f2089', 'original seal changed')
    require(sha(files['recovery/SUPPLEMENT_PROTOCOL.json']) == '6c2fc58273e975b936ced2b2740e025a7180d979e0066a862856ded4d352ba0d', 'supplement seal changed')
    for prefix,protocol in (('original',original),('recovery',supplement)):
        for name,digest in protocol['source_sha256'].items():
            require(sha(files[prefix+'/source/'+name]) == digest, 'frozen source changed')
    match(files['original/build/BUILD.json'],original['build_receipt'])
    match(files['original/output_v1/RESULT.json'],supplement['original_failure'])
    require(original['rules']['epsilon'] == supplement['epsilon'] == '1/1048576', 'epsilon changed')
    require(original['rules']['necessary_margin'] == 0 and not supplement['mathematical_constraints_changed'], 'necessary system changed')
    for key,value in [('delta_l1_maximum',128),('delta_linf_maximum',16)]:
        require(original['rules'][key] == supplement[key] == value, 'budget changed')
    for key in ('baseline_checkpoint','compiled_b_checkpoint','environment_reference'):
        require(inputs[key] == original[key], 'input lineage mismatch')
    for case in ('trained_b','compiled_b'):
        expected = original['baseline_checkpoint' if case == 'trained_b' else 'compiled_b_checkpoint']['sha256']
        require(all(b['native_cases'][case]['candidate_sha256'] == expected for b in inputs['hidden_subset'].values()), 'native case identity')
    result,certs,duals = {},{},{}
    for case in ('trained_b','compiled_b'):
        prefix = 'recovery/'+case+'_worker/'
        certs[case] = json.loads(files[prefix+'EXACT_VERIFICATION.json'])
        require(certs[case]['protocol_sha256'] == sha(files['recovery/SUPPLEMENT_PROTOCOL.json']), 'certificate protocol identity')
        require(certs[case]['worker_result_sha256'] == sha(files[prefix+'RESULT.json']), 'worker receipt identity')
        match(files[prefix+'dual.npy'],inputs['dual_proposals'][case])
        duals[case] = npy_f64(files[prefix+'dual.npy'],supplement['matrices'][case]['shape'][0])
        result[case] = certificate_check(certs[case],inputs,supplement,duals[case],case)
    terminal_raw = files['recovery/TERMINAL_Q_ONLY_IMPOSSIBILITY.json.gz']
    match(terminal_raw,supplement['terminal_certificate'])
    terminal = json.loads(gzip.decompress(terminal_raw))
    result['terminal_states'] = terminal_check(terminal)
    result['conditional_on_reference_oracle_and_native_input_provenance'] = True
    result['new_draws'] = result['model_forwards'] = result['solver_calls'] = 0
    if args.self_test:
        result['rejected_corruptions'] = rejection_controls(certs,inputs,supplement,duals,terminal)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__ == '__main__':
    require(not sys.flags.optimize,'run the proof checker without -O')
    main()
