"""Verify a fixed-native-graph, all-real-extra-cost policy improvement witness.

This is conditional on the retained native/source provenance. It performs no
network forward and authenticates no market law. Costs vary utility arguments
only; policy State inputs and action maps remain fixed.
"""
import argparse
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

ARMS = ('original_direct','original_gradient','wire_only_direct','wire_only_gradient')
LAWS = ('stored_normalized','fixed_reference')
CANDIDATES = (
 '3fc1990c042244f893013e9e5f6ab212af5ea511c51dc96153f26cdb8c487317',
 '26b7fb606208b9b14088d47b321463f85a27d77aac16af3dabc75b94e32ea6e0',
 '821e60dfa3383d5b504883ae8e563c17d36a4b5f8b71ae0451b7d0de7148ace5',
 'eb201a3945aad35a768b9c46997ccd35e5fcc7c177127ce00a0e918589a133e7')
GRAPHS = (
 ('06c210652080b6b47a9ade3d1e32901acd5e1c168e0b88d8136c8934df527941',
  '5d1e5c9e3140c3d6cb960c4e313981faa19df9ef9d8445217fc11b6ed7ecf05f'),
 ('6d27e7b18b9a7a17968b5ee3ca55b2e0251e467263499c1ae88a409c4d7d4d20',
  'c1fc3e0f0f5e9d399e9354a1e77665a9d439b6897e3419b70a6d903847742fba'))


def need(condition, label):
    if not condition:
        raise ValueError(label)


def words(hexadecimal, n):
    raw = bytes.fromhex(hexadecimal)
    need(len(raw) == 8*n, 'F64 dimensions')
    values = struct.unpack('<'+'d'*n, raw)
    need(all(math.isfinite(x) for x in values), 'finite F64')
    return tuple(F(x) for x in values)


def action(row, model):
    scores = words(row['scores'][model], 6)
    return max((i for i in range(6) if row['legal'][i]), key=lambda i:(scores[i],-i))


def q32(fee):
    n, r = divmod(fee.numerator*(1 << 32), fee.denominator)
    return n+int(2*r > fee.denominator or (2*r == fee.denominator and n % 2))


def verify(certificate):
    need(certificate['schema'] == 'hepta-belief-fixed-graph-all-real-cost-v1', 'schema')
    need(certificate['endpoint_result_sha256'] ==
         'c7a24c9f046c5712e534872193616da912e51505992bf52026a7ae7f839c3899', 'endpoint provenance')
    need(tuple(certificate['candidates'][a] for a in ARMS) == CANDIDATES, 'four fixed model identities')
    need(certificate['baseline_sha256'] ==
         '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937', 'actual trained baseline')
    need(len(certificate['native_sources']) == 8 and len(certificate['worlds']) == 2, 'complete source cohort')
    summaries = []
    for ordinal, world in enumerate(certificate['worlds']):
        rows = world['rows']; n = (442,350)[ordinal]
        need(len(rows) == n, 'full world state count')
        changes = {a:0 for a in ARMS}; unchanged = {a:0 for a in ARMS}
        terminal_sign_gaps = {a:{law:[] for law in LAWS} for a in ARMS}
        for i, row in enumerate(rows):
            key = bytes.fromhex(row['state_key_hex'])
            need(hashlib.sha256(key).hexdigest() == row['state_sha256'], 'state SHA')
            state = json.loads(key)
            need(row['native_state_index'] == i and 0 <= state['tick'] <= 6, 'state order/tick')
            need(len(row['legal']) == 6 and all(type(x) is bool for x in row['legal']), 'legal mask')
            old = action(row, 'baseline')
            for arm in ARMS:
                new = action(row, arm)
                if new == old:
                    unchanged[arm] += 1
                    continue
                need(old in (4,5) and new in (4,5), 'preserve STOP, continuation and stopping partition')
                changes[arm] += 1
                for law in LAWS:
                    lo, hi = words(row['laws'][law]['endpoint_f64_le_hex'], 2)
                    need(0 <= lo <= hi <= 1, 'terminal posterior band')
                    lower = 2*lo-1 if new == 5 else 1-2*hi
                    need(lower > 0, 'strict correct direction for each claimed law')
                    terminal_sign_gaps[arm][law].append(lower)
        for ell, law in enumerate(LAWS):
            h = hashlib.sha256(b'hepta.fit53.reference-law-full-state-graph.v1\0')
            for i, row in enumerate(rows):
                key = bytes.fromhex(row['state_key_hex']); state = json.loads(key)
                data = row['laws'][law]; posterior = words(data['endpoint_f64_le_hex'], 2)
                need(0 <= posterior[0] <= posterior[1] <= 1, 'every endpoint band')
                groups = {a:[] for a in (1,2,3)}
                for edge in data['branches']:
                    a, j = edge['action'], edge['next_native_state_index']
                    need(a in groups and row['legal'][a] and 0 <= j < n, 'legal edge')
                    need(json.loads(bytes.fromhex(rows[j]['state_key_hex']))['tick'] > state['tick'], 'strict finite DAG')
                    fee, = words(edge['fee_f64_le_hex'], 1); p = words(edge['probability_f64_le_hex'], 2)
                    need(0 <= fee <= 1 and q32(fee) == edge['fee_q32'], 'common nonnegative fee')
                    need(0 <= p[0] <= p[1] <= 1, 'branch probability band')
                    groups[a].append((j,p,edge))
                h.update(struct.pack('<QQ',i,len(key)));h.update(key)
                h.update(bytes.fromhex(data['endpoint_f64_le_hex']))
                for a in (1,2,3):
                    group = groups[a]
                    need(bool(group) == row['legal'][a], 'all legal continuation branches')
                    if group:
                        need(sum(x[1][0] for x in group) <= 1 <= sum(x[1][1] for x in group), 'nonempty normalized simplex box')
                    h.update(struct.pack('<QQ',a,len(group)))
                    for j, _, edge in group:
                        h.update(struct.pack('<Q',j));h.update(bytes.fromhex(edge['probability_f64_le_hex']))
                        h.update(bytes.fromhex(edge['fee_f64_le_hex']))
            need(h.hexdigest() == GRAPHS[ordinal][ell] == world['graph_sha256'][law], 'frozen complete graph digest')
        need(all(changes[a] == (2,88)[ordinal] for a in ARMS), 'fixed 90 terminal changes')
        summaries.append({'states':n,'terminal_changes':changes,'unchanged_actions':unchanged,
            'minimum_terminal_direction_margin':{a:{law:str(min(terminal_sign_gaps[a][law])) for law in LAWS} for a in ARMS}})
    return {'status':'PASS','worlds':summaries,'states_per_candidate':792,'laws':2,'candidates':4,
            'theorem':'For every admitted fixed state and every real extra utility cost c >= 0, each candidate weakly improves expected max(-1,reward-cost) and linear reward-minus-cost under each fixed law.',
            'proof':'At changed terminals delta=(2p-1)*(U(+1,c)-U(-1,c)), with the appropriate sign. Both factors are nonnegative. All other terminals are equal; at every shared continuation, delta is a nonnegative weighted sum at the common increased cost. Strict tick advance closes backward induction.',
            'conditions':['Retained native F64 score witnesses and fixed-law graph provenance are assumed authentic.','State inputs and action maps stay fixed as utility cost varies.','No new forward on changed State.charges, new state, market law, priced compute cost, or population quality is certified.'],
            'model_forwards':0,'optimizer_calls':0,'new_worlds':0}


def corruption_controls(value):
    cases = []
    v = copy.deepcopy(value);row = v['worlds'][0]['rows'][0]
    old = action(row,'baseline');other = next(a for a in (1,2,3) if row['legal'][a] and a != old)
    scores = list(struct.unpack('<6d',bytes.fromhex(row['scores']['original_direct'])));scores[other]=100
    row['scores']['original_direct']=struct.pack('<6d',*scores).hex();cases.append(v)
    v=copy.deepcopy(value)
    row=next(r for w in v['worlds'] for r in w['rows'] if action(r,'baseline') != action(r,'original_direct'))
    wrong=0.25 if action(row,'original_direct') == 5 else 0.75
    row['laws']['fixed_reference']['endpoint_f64_le_hex']=struct.pack('<2d',wrong,wrong).hex();cases.append(v)
    v=copy.deepcopy(value);v['worlds'][0]['rows'][0]['laws']['stored_normalized']['branches'][0]['next_native_state_index']=0;cases.append(v)
    v=copy.deepcopy(value);v['worlds'][0]['rows'][0]['laws']['stored_normalized']['branches'][0]['probability_f64_le_hex']=struct.pack('<2d',0.25,0.25).hex();cases.append(v)
    for i, changed in enumerate(cases):
        try:
            verify(changed)
        except ValueError:
            continue
        raise ValueError('corruption was accepted: '+str(i))
    return 4


def main():
    need(not sys.flags.optimize, 'normal interpreter required')
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--certificate',type=Path,required=True)
    parser.add_argument('--sha256',required=True);parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
    raw=args.certificate.read_bytes();need(hashlib.sha256(raw).hexdigest()==args.sha256,'certificate bytes')
    value=json.loads(gzip.decompress(raw));result=verify(value)
    if args.self_test:result['corruption_controls']=corruption_controls(value)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
