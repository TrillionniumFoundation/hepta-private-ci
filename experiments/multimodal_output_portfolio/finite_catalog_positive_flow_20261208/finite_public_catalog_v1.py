"""Draft actual-input catalog for the immutable qualification data constructor.

Each declared complete case keeps its uniform prior mass, including repeated
targets. Public equivalence uses the complete typed CPU tensor bytes. Hashes
index candidates; distinct bytes are never merged. No provider or model is
constructed here. Calling freeze_catalog is a new, separately registered data
qualification operation, not a result inherited from another study.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import traceback

import numpy as np
import torch

import paired_global_objective_v1 as q
from experiments.multimodal_output_portfolio.joint_hepta_20261029 import conditional_mechanism_v4
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model_v3 import PUBLIC_FIELDS


PROFILE = 'hepta.finite-catalog.actual-typed-public-posterior.v1'
OBJECTIVE_SHA = '4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9'


def typed_bytes(values):
    """Injective length-delimited encoding; sign bits, dtype and order survive."""
    q.require(type(values) is dict and all(type(key) is str for key in values), 'A named numeric map is required')
    chunks = [b'HEPTA-CATALOG-TYPED-v1\x00', struct.pack('>Q', len(values))]
    for name in sorted(values):
        value = values[name]
        if torch.is_tensor(value):
            q.require(value.device.type == 'cpu' and not value.requires_grad, 'Only detached actual CPU public values')
            value = value.detach().numpy()
        array = np.asarray(value)
        q.require(not array.dtype.hasobject and array.dtype.kind in 'biuf'
                  and bool(np.isfinite(array).all()), 'Invalid numeric public/target value')
        metadata = json.dumps([name, array.dtype.str, list(array.shape)], separators=(',', ':'),
                              ensure_ascii=True, allow_nan=False).encode()
        payload = np.ascontiguousarray(array).tobytes(order='C')
        chunks.extend((struct.pack('>Q', len(metadata)), metadata, struct.pack('>Q', len(payload)), payload))
    return b''.join(chunks)


def bytes_sha(value):
    return hashlib.sha256(value).hexdigest()


def rational(value):
    return {'numerator': value.numerator, 'denominator': value.denominator}


@dataclass(frozen=True)
class Member:
    case_index: int
    source_id: int
    subset: int
    target: dict
    target_bytes: bytes
    target_sha256: str


@dataclass(frozen=True)
class PublicClass:
    public_id: str
    public: dict
    public_bytes: bytes
    members: tuple[Member, ...]

    def verify(self):
        q.require(set(self.public) == set(PUBLIC_FIELDS) and typed_bytes(self.public) == self.public_bytes
                  and bytes_sha(self.public_bytes) == self.public_id, 'Actual public bytes changed')
        for member in self.members:
            q.require(typed_bytes(member.target) == member.target_bytes
                      and bytes_sha(member.target_bytes) == member.target_sha256, 'Private catalog target bytes changed')


@dataclass(frozen=True)
class Catalog:
    law: dict
    classes: tuple[PublicClass, ...]
    root: Path
    result_sha256: str

    def public_class(self, public_id):
        matches = [group for group in self.classes if group.public_id == public_id]
        q.require(len(matches) == 1, 'Unknown or ambiguous actual public class')
        return matches[0]

    def verify(self):
        q.require(self.law == q.data_law('QUALIFICATION', self.law['cases'])
                  and q.sha(self.root / 'CATALOG.json') == self.result_sha256,
                  'Frozen qualification catalog identity changed')
        members = [member for group in self.classes for member in group.members]
        q.require(sorted(member.case_index for member in members) == list(range(len(self.law['cases']))),
                  'A complete case prior mass was lost or duplicated')
        for group in self.classes:
            group.verify()
            for member in group.members:
                q.require([member.source_id, member.subset] == self.law['cases'][member.case_index],
                          'Original case membership changed')


def freeze_catalog(law, *, source_manifest, output):
    q.require(q.sha(q.__file__) == OBJECTIVE_SHA and law == q.data_law('QUALIFICATION', law['cases']),
              'Only the immutable finite qualification law is allowed')
    q.verify_source(source_manifest, q.BASE_SOURCE_SHA256)
    q.require(Path(conditional_mechanism_v4.__file__).resolve().is_relative_to(Path(source_manifest).resolve().parent),
              'The actual data constructor is outside its declared source snapshot')
    root = Path(output).resolve()
    q.require(all(not root.is_relative_to(Path(path).resolve().parent)
                  for path in (source_manifest, q.__file__, __file__)), 'Catalog output must not modify immutable source')
    root.mkdir(parents=True, exist_ok=False)
    q.write_json(root / 'CLAIM.json', {'profile': PROFILE, 'law': law,
        'base_source_sha256': q.BASE_SOURCE_SHA256, 'objective_source_sha256': OBJECTIVE_SHA,
        'preprocessing_source_sha256': q.sha(conditional_mechanism_v4.__file__),
        'prior': 'one_equal_mass_per_complete_case; duplicate_targets_keep_their_mass',
        'grouping': 'full_actual_typed_public_bytes; hash_only_indexes_candidates',
        'TRAIN_DEV_TEST_opened': False, 'model_constructor_calls': 0, 'optimizer_updates': 0})
    global_rng = torch.get_rng_state().clone()
    buckets, groups, cases = {}, [], []
    try:
        for index, (source_id, subset) in enumerate(law['cases']):
            case_root = root / f'CASE-{index:04d}'; case_root.mkdir()
            q.write_json(case_root / 'STARTED.json', {'case_index': index, 'source_id': source_id, 'subset': subset})
            target, source_receipt = q.source(source_id, law['namespace'])
            public, _ = q.tensor_task(target, subset)
            q.require(set(public) == set(PUBLIC_FIELDS), 'Actual model public field set changed')
            public_data, target_data = typed_bytes(public), typed_bytes(target)
            public_id, target_id = bytes_sha(public_data), bytes_sha(target_data)
            with (case_root / 'PUBLIC.typed.bin').open('xb') as stream:
                stream.write(public_data)
            with (case_root / 'TARGET.typed.bin').open('xb') as stream:
                stream.write(target_data)
            public_packet = q.save_packet(case_root / 'PUBLIC.pt', public)
            with (case_root / 'TARGET.npz').open('xb') as stream:
                np.savez_compressed(stream, **target)
            q.write_json(case_root / 'SOURCE.json', source_receipt)
            candidate_groups = buckets.get(public_id, [])
            equal = [group for group in candidate_groups if group['bytes'] == public_data]
            q.require(len(equal) <= 1 and (not candidate_groups or equal),
                      'A distinct actual public byte string shares a hash; refuse ambiguous identity')
            if not equal:
                group = {'public_id': public_id, 'public': public, 'bytes': public_data, 'members': []}
                groups.append(group); buckets.setdefault(public_id, []).append(group)
            else:
                group = equal[0]
            member = Member(index, source_id, subset, target, target_data, target_id)
            group['members'].append(member)
            cases.append({'case_index': index, 'source_id': source_id, 'subset': subset,
                'public_id': public_id, 'target_typed_sha256': target_id, 'prior': rational(Fraction(1, len(law['cases']))),
                'source_receipt_sha256': q.sha(case_root / 'SOURCE.json'), 'public_packet': public_packet,
                'target_file_sha256': q.sha(case_root / 'TARGET.npz'),
                'public_typed_bytes': len(public_data), 'target_typed_bytes': len(target_data)})
        classes = tuple(PublicClass(row['public_id'], row['public'], row['bytes'], tuple(row['members']))
                        for row in sorted(groups, key=lambda row: row['bytes']))
        class_rows = []
        for group in classes:
            group.verify()
            distinct_targets = {}
            for member in group.members:
                distinct_targets.setdefault(member.target_bytes, []).append(member.case_index)
            count = len(group.members)
            class_rows.append({'public_id': group.public_id, 'public_typed_bytes': len(group.public_bytes),
                'case_indices': [member.case_index for member in group.members],
                'prior_mass': rational(Fraction(count, len(cases))),
                'posterior_per_case': rational(Fraction(1, count)),
                'distinct_target_law': [{'target_typed_sha256': bytes_sha(value), 'case_indices': indices,
                    'posterior_mass': rational(Fraction(len(indices), count))}
                    for value, indices in sorted(distinct_targets.items())],
                'full_public_byte_comparison_performed': True})
        q.require(sum(Fraction(row['prior_mass']['numerator'], row['prior_mass']['denominator'])
                      for row in class_rows) == 1 and torch.equal(global_rng, torch.get_rng_state()),
                  'Catalog mass or process-global Torch RNG changed')
        files = {p.relative_to(root).as_posix(): {'bytes': p.stat().st_size, 'sha256': q.sha(p)}
                 for p in sorted(root.rglob('*')) if p.is_file()}
        receipt = {'profile': PROFILE, 'status': 'complete_actual_public_catalog', 'law': law,
            'base_source_sha256': q.BASE_SOURCE_SHA256, 'cases': cases, 'classes': class_rows,
            'counts': {'complete_cases': len(cases), 'source_constructor_calls': len(cases),
                'actual_public_tensor_constructions': len(cases), 'public_classes': len(classes),
                'classes_with_multiple_cases': sum(len(group.members) > 1 for group in classes),
                'classes_with_multiple_distinct_targets': sum(len(row['distinct_target_law']) > 1 for row in class_rows),
                'repeated_target_case_mass_preserved': sum(len(group.members)-len(row['distinct_target_law'])
                    for group, row in zip(classes, class_rows, strict=True)),
                'model_constructor_calls': 0, 'neural_forward_calls': 0, 'optimizer_updates': 0},
            'all_case_prior_masses_preserved': True, 'target_member_not_part_of_generated_public_state': True,
            'catalog_source_namespace_and_private_target_hash_not_generation_seed_inputs': True,
            'global_torch_rng_before_sha256': q.tensor_digest(global_rng),
            'global_torch_rng_after_sha256': q.tensor_digest(torch.get_rng_state()), 'files': files,
            'natural_language_or_real_world_semantic_posterior_claimed': False,
            'native_actor_or_recursive_estimator_qualification_claimed': False}
        q.write_json(root / 'CATALOG.json', receipt)
        catalog = Catalog(json.loads(json.dumps(law)), classes, root, q.sha(root / 'CATALOG.json'))
        catalog.verify()
        return catalog
    except BaseException as error:
        q.write_json(root / 'FAILED.json', {'profile': PROFILE, 'exception': type(error).__name__,
            'message': str(error), 'traceback': traceback.format_exc(), 'complete_cases_before_failure': len(cases),
            'all_existing_prefix_bytes_retained': True, 'partial_catalog_admissible': False,
            'automatic_retry_or_case_substitution': False, 'optimizer_updates': 0})
        raise
