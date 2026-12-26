"""A frozen original six-choice proposal after a saved entropy tape.

No entropy is acquired at module import or by proposals_from_tape. Only the
separately reviewed runner may acquire the one tape, after binding the candidate.
"""
import hashlib
from domain import PAIRS, need

NAMESPACE = 'hepta-wsp-3b67/e6-three-bias-fresh-holdout-v1'
TAPE_BYTES = 2 * PAIRS * 16


class CountedRng:
    def __init__(self, rng):
        self.rng, self.calls = rng, 0

    def choice(self, *args, **kwargs):
        self.calls += 1
        return self.rng.choice(*args, **kwargs)


def proposals_from_tape(np, interfaces, tape, put_record, counts):
    need(type(tape) is bytes and len(tape) == TAPE_BYTES and callable(put_record),
         'SAVED_COMPLETE_ENTROPY_TAPE')
    seen, records = set(), []
    for index in range(PAIRS):
        for offset, split in enumerate(('iid', 'ood')):
            position = 2*index + offset
            seed = int.from_bytes(tape[position*16:(position+1)*16], 'big')
            counts['PCG64_constructor_attempts'] += 1
            generator = np.random.default_rng(seed)
            counts['PCG64_constructor_returns'] += 1
            need(type(generator.bit_generator) is np.random.PCG64, 'FIXED_PCG64')
            rng = CountedRng(generator)
            domain = interfaces.ctx.protocol['train_domain' if split == 'iid' else 'ood_domain']
            counts['original_single_proposal_attempts'] += 1
            try:
                public = interfaces.draw(
                    {'namespace': NAMESPACE, 'prior_distances': interfaces.ctx.protocol['prior_distances']},
                    interfaces.ctx, domain, rng, split, index)
            finally:
                counts['original_rng_choice_calls'] += rng.calls
            counts['original_single_proposal_returns'] += 1
            need(rng.calls == 6 and public['id'] == NAMESPACE+'/'+split+'/'+str(index),
                 'UNCHANGED_SIX_CHOICES_AND_DECLARED_ID')
            digest = hashlib.sha256(interfaces.signature(public).encode()).hexdigest()
            record = {'split': split, 'index': index, 'pair_id': index, 'tape_block': position,
                      'public': public, 'signature_sha256': digest,
                      'duplicate_earlier_in_this_new_sample': digest in seen,
                      'historical_uniqueness_checked': False}
            put_record(record)
            records.append(record)
            seen.add(digest)
    need(len(records) == 2048 and counts['original_rng_choice_calls'] == 12288,
         'NO_REJECTION_OR_RESAMPLING')
    return records, {'pairs': PAIRS, 'worlds': len(records), 'entropy_tape_bytes': TAPE_BYTES,
                     'PCG64_seed_blocks': len(records), 'choice_calls': 12288,
                     'duplicates_retained': len(records)-len(seen),
                     'entropy_randomness_is_an_external_assumption_not_proved_by_hashes': True,
                     'independent_unit': 'Index-paired IID/OOD world block; no environment atoms as samples.',
                     'old_TRAIN_TEST_observation_reads': 0, 'seed_or_world_redraws': 0}
