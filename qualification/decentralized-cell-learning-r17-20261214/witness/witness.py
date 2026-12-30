"""Conditional fixed-commitment residual checks; no owner or adoption authority."""
import argparse
from collections import Counter
import copy
import hashlib
import itertools
import json
from pathlib import Path
import secrets
import struct
import sys

P, BOUND, D = 2**61-1, 2**55, 2**24
FAST_SHA = 'aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145'
HANDOFF_SHA = '5914f4f4d11c019ca14b2c063eed4b3274371bfd0e13b57e97f346ffe9a3dbac'
NORM_SHA = '131ac544156fa2b639e9d4117bc3a57409617582c2e7d99af4e7b6e12c129f82'
PROTOCOL_SHA = 'e1a8eafbd89cba7813649fc3fd39b0bf1e374b0784af79f8c9c5cb0529a33514'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_checked(path, digest):
    raw = Path(path).read_bytes()
    require(sha(raw) == digest, 'source identity: ' + str(path))
    return json.loads(raw)


def matrix(value, rows, columns, label, limit):
    require(type(value) is list and len(value) == rows, label + ': rows')
    for row in value:
        require(type(row) is list and len(row) == columns, label + ': columns')
        require(all(type(x) is int for x in row), label + ': integer type')
        require(all(abs(x) < limit for x in row), label + ': integer bound')


def i64(value):
    return b''.join(struct.pack('<q', x) for row in value for x in row)


def norms(residual):
    return [sum(row[j]*row[j] for row in residual) for j in range(len(residual[0]))]


def prepare(trusted, claim):
    """Freeze bytes before challenges; equality of owner tags is not authentication."""
    require(set(claim) == {'Q','R','u','binding','owner_state'}, 'claim fields')
    require(claim['binding'] == trusted['binding'], 'state binding mismatch')
    require(claim['owner_state'] == trusted['owner_state'], 'owner state binding mismatch')
    g, t, q, r = trusted['G'], trusted['T'], claim['Q'], claim['R']
    d, k = trusted['binding']['shape']
    require(type(d) is int and type(k) is int and 1 <= d <= 128 and 1 <= k <= 64, 'profile shape')
    require(type(trusted['binding']['denominator']) is int and trusted['binding']['denominator'] == D,
            'denominator profile')
    matrix(g,d,d,'G',2**63); matrix(t,d,k,'T',2**63); matrix(q,d,k,'Q',2**27+1)
    binding = trusted['binding']
    for values, name in ((g,'gram'),(t,'rhs'),(q,'q')):
        require(sha(i64(values)) == binding[name+'_i64le_sha256'], name + ': state hash')
    qmax = [max(abs(x) for x in row) for row in q]
    bounds = [sum(abs(g[i][ell])*qmax[ell] for ell in range(d))
              + D*max(abs(x) for x in t[i]) for i in range(d)]
    require(max(bounds) < BOUND, 'independent true residual bound')
    matrix(r,d,k,'R',BOUND)
    u = claim['u']
    require(type(u) is list and len(u) == k and all(type(x) is int and 0 <= x < 2**128 for x in u),
            'norm type/shape/bound')
    require(norms(r) == u, 'exact column norm mismatch')
    sealed = canonical(dict(schema='r17-sealed-residual-claim-v1', prime=P, bound=BOUND,
                            trusted=trusted, claim=claim))
    return sealed, dict(commitment_sha256=sha(sealed), true_row_bounds=bounds,
        max_true_row_bound=max(bounds), claimed_max_abs=max(abs(x) for row in r for x in row),
        residual_i64le_sha256=sha(i64(r)), norm_u128le_sha256=sha(b''.join(x.to_bytes(16,'little') for x in u)))


def mv(a, v, prime=P):
    return [sum(x*y for x,y in zip(row,v)) % prime for row in a]


def check_sealed(sealed, commitment, challenges):
    """Replay primitive: caller-supplied old vectors create no new confidence."""
    require(sha(sealed) == commitment, 'sealed commitment changed')
    item = json.loads(sealed)
    require(item['schema'] == 'r17-sealed-residual-claim-v1' and item['prime'] == P
            and item['bound'] == BOUND, 'sealed numerical profile')
    trusted, claim = item['trusted'], item['claim']
    k = trusted['binding']['shape'][1]
    require(type(challenges) is list and len(challenges) == 2, 'two challenges required')
    checks = []
    for v in challenges:
        require(type(v) is list and len(v) == k and all(type(x) is int and 0 <= x < P for x in v),
                'uniform-field-vector domain')
        left_g = mv(trusted['G'], mv(claim['Q'],v))
        left_t, right = mv(trusted['T'],v), mv(claim['R'],v)
        left = [(a-D*b) % P for a,b in zip(left_g,left_t)]
        checks.append(dict(passed=left == right, left_sha256=sha(canonical(left)),
                           right_sha256=sha(canonical(right)), differing_rows=[i for i,(a,b) in enumerate(zip(left,right)) if a != b]))
    return dict(passed=all(row['passed'] for row in checks), checks=checks)


def finite_field_check():
    distribution, checks = Counter(), 0
    vectors = list(itertools.product(range(5), repeat=2))
    for entries in itertools.product(range(5), repeat=4):
        error = [entries[:2],entries[2:]]
        count = sum(mv(error,v,5) == [0,0] for v in vectors)
        checks += len(vectors)
        require(not any(entries) or count <= 5, 'nonzero F5 kernel exceeded 5')
        distribution[count] += 1
    require(dict(distribution) == {25:1,5:144,1:480}, 'F5 rank/kernel distribution')
    residue = 4
    for _ in range(59):
        residue = (residue*residue-2) % P
    require(residue == 0 and all(61 % a for a in range(2,8)), 'fixed Mersenne prime test')
    return dict(matrices=625, vectors_per_matrix=25, checks=checks, kernel_counts=dict(distribution),
                nonzero_two_vector_max='1/25', independence_required=True,
                mersenne_exponent=61, lucas_lehmer_steps=59, lucas_lehmer_residue=residue)


def reconstruct(fast, norm_path):
    manifest = read_checked(fast/'FROZEN_IMPLEMENTATION.json', FAST_SHA)
    for name,digest in manifest['files'].items():
        require(sha((fast/name).read_bytes()) == digest, 'frozen fast file: '+name)
    handoff = read_checked(fast/'native_handoff.json', HANDOFF_SHA)
    prior = read_checked(norm_path, NORM_SHA)
    sys.path.insert(0,str(fast))
    from references import import_checked, load_references
    runner = import_checked('r17_witness_frozen_runner',fast/'run.py')
    data, inherited, canonical_source, _ = runner.defaults()
    guard, _, xi, labels, _, restoration = load_references(inherited,data,canonical_source)
    state = guard.IntegerRidgeState(62,27,16)
    state.add(range(len(xi)),xi,labels)
    gram, rhs = state.moments()
    g,t,q = gram.tolist(),rhs.tolist(),handoff['weights_q24']
    matrix(g,62,62,'loaded G',2**63); matrix(t,62,27,'loaded T',2**63); matrix(q,62,27,'loaded Q',2**27+1)
    residual = [[sum(g[i][ell]*q[ell][j] for ell in range(62))-D*t[i][j]
                 for j in range(27)] for i in range(62)]
    u = norms(residual)
    require(sha(i64(residual)) == prior['residual_i64le_sha256'], 'original residual identity')
    require(u == [int(x) for x in prior['norms_decimal']], 'original norms identity')
    require(sha(b''.join(x.to_bytes(16,'little') for x in u)) == prior['norm_payload_sha256'], 'norm payload identity')
    ids = b''.join(struct.pack('<Q',i) for i in range(len(xi)))
    binding = prior['snapshot_binding']
    require(sha(ids) == binding['training_sample_ids_sha256'] == handoff['training']['sample_ids_sha256'], 'sample IDs')
    require(sha(canonical(binding)) == prior['snapshot_sha256'], 'snapshot digest')
    require(len(xi) == handoff['training']['count'] == 15607 and binding['ridge'] == 16, 'fixed training profile')
    owner = dict(schema='offline-historical-owner-placeholder-v1', owner_id=None,
                 generation=None, withdrawal_frontier=None, authenticity_verified=False)
    trusted = dict(G=g,T=t,binding=binding,owner_state=owner)
    claim = dict(Q=q,R=residual,u=u,binding=copy.deepcopy(binding),owner_state=copy.deepcopy(owner))
    return trusted,claim,dict(snapshot_sha256=prior['snapshot_sha256'], source_restoration=restoration,
        handoff_sha256=HANDOFF_SHA,norm_results_sha256=NORM_SHA,fast_manifest_sha256=FAST_SHA)


def save(path, value):
    with path.open('xb') as stream:
        stream.write(canonical(value)+b'\n')


def main():
    if not __debug__:
        raise RuntimeError('witness checks must not run under Python -O')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fast',type=Path,required=True)
    parser.add_argument('--norms',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'create-only output directory')
    here = Path(__file__).resolve().parent
    require(sha((here/'PROTOCOL.md').read_bytes()) == PROTOCOL_SHA, 'frozen protocol')
    small = finite_field_check()
    trusted,claim,source = reconstruct(args.fast.resolve(),args.norms)
    sealed,prepared = prepare(trusted,claim)
    args.output.mkdir()
    save(args.output/'trusted_state.json',trusted); save(args.output/'honest_claim.json',claim)
    save(args.output/'commitment_before_sampling.json',prepared)
    challenges = [[secrets.randbelow(P) for _ in range(27)] for _ in range(2)]
    save(args.output/'challenges.json',dict(vectors=challenges,commitment_sha256=prepared['commitment_sha256'],
        generator='secrets.randbelow(p)',fresh_vectors_requested_after_seal=True,independence_is_an_RNG_assumption=True))
    honest = check_sealed(sealed,prepared['commitment_sha256'],challenges)
    controls = []
    for name in ('shape','integer_type','claimed_residual_bound','norm','owner_binding','true_bound','residual_discrepancy'):
        altered,anchor = copy.deepcopy(claim),copy.deepcopy(trusted)
        if name == 'shape': altered['R'].pop()
        elif name == 'integer_type': altered['R'][0][0] = float(altered['R'][0][0])
        elif name == 'claimed_residual_bound': altered['R'][0][0] = BOUND
        elif name == 'norm': altered['u'][0] += 1
        elif name == 'owner_binding': altered['owner_state']['generation'] = 1
        elif name == 'true_bound':
            anchor['G'][0][0] = 2**54
            anchor['binding']['gram_i64le_sha256'] = sha(i64(anchor['G']))
            altered['binding'] = copy.deepcopy(anchor['binding'])
        else:
            altered['R'][0][0] += 1
            altered['u'] = norms(altered['R'])
        try:
            frozen,meta = prepare(anchor,altered)
            check = check_sealed(frozen,meta['commitment_sha256'],challenges)
            controls.append(dict(name=name,rejected=not check['passed'],stage='retained-challenge fixture',
                                 commitment_sha256=meta['commitment_sha256'],result=check,fresh_evidence=False))
        except ValueError as error:
            controls.append(dict(name=name,rejected=True,stage='deterministic precheck',error=str(error),fresh_evidence=False))
    d,k = 62,27
    report = dict(schema='r17-conditional-residual-witness-v1',passed=honest['passed'] and all(c['rejected'] for c in controls),
        protocol_sha256=PROTOCOL_SHA,source_sha256=sha(Path(__file__).read_bytes()),sources=source,
        small_field=small,prime=P,prepared=prepared,honest=honest,controls=controls,
        freshness=dict(fresh_two_vector_claims=1,retained_vector_control_attempts=len(controls),
            rejected_controls_are_not_new_independent_evidence=True,global_attempt_ledger_implemented=False),
        probability=dict(per_fixed_wrong_claim_numerator=1,per_fixed_wrong_claim_denominator=P*P,
            all_attempts_union_bound='min(1,N/p^2); include failures, retries and unpublished attempts',
            conditional_not_deterministic=True),
        payload_bytes=dict(residual=8*d*k,norms=16*k,q=8*d*k,trusted_g=8*d*d,trusted_t=8*d*k,
            two_challenges_uint64=16*k,initial_q_r_norms=16*d*k+16*k,
            metadata_and_owner_costs_excluded=True,raw_residual_to_norm_ratio=31),
        algebraic_scalar_products=dict(true_bound=d*d+d,norm_squares=d*k,
            per_challenge=d*d+3*d*k+d,two_challenges=2*(d*d+3*d*k+d),
            direct_residual_rebuild=d*d*k+d*k,not_a_wall_time_prediction=True),
        owner_authenticity_verified=False,current_owner_state_verified=False,
        adoption_authorized=False,untrusted_cross_cell_protocol_closed=False,new_model_or_user_samples=0)
    save(args.output/'results.json',report)
    print(json.dumps(dict(passed=report['passed'],small_field=small,max_true_row_bound=prepared['max_true_row_bound'],
                         honest_passed=honest['passed'],control_outcomes=[(c['name'],c['rejected']) for c in controls])))
    require(report['passed'], 'local witness control failed; all results retained')


if __name__ == '__main__':
    main()
