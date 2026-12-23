"""Bounded, immutable values for the new proposal interface; standard library only."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import PurePosixPath
import re

CONTEXTS = tuple(range(8, 16))
MODES = ('text', 'image', 'audio', 'video')
MARGIN = Fraction(1, 1 << 32)


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    require(type(raw) is bytes, 'Exact bytes required for SHA256')
    return hashlib.sha256(raw).hexdigest()


def sha(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value), 'Canonical SHA256 required')
    return value


def relative_name(value):
    require(type(value) is str and value.isascii() and 0 < len(value) <= 128,
            'Bounded ASCII artifact name required')
    path = PurePosixPath(value)
    require(not path.is_absolute() and str(path) == value and '\\' not in value
            and all(p not in ('', '.', '..') for p in path.parts), 'Safe canonical artifact name required')
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def strict_json(raw, cap=131072):
    require(type(raw) is bytes and len(raw) <= cap, 'Bounded JSON bytes required')
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    def floating(value):
        result = float(value)
        require(math.isfinite(result), 'Finite JSON number required')
        return result
    def constant(_value):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                      parse_float=floating, parse_constant=constant)


def rational(value):
    require(type(value) in (list, tuple) and len(value) == 2,
            'Rational numerator/denominator pair required')
    n, d = value
    require(type(n) is str and type(d) is str and len(n) <= 2048 and len(d) <= 2048,
            'Bounded decimal rational strings required')
    require(re.fullmatch('-?(0|[1-9][0-9]*)', n) and re.fullmatch('[1-9][0-9]*', d),
            'Canonical rational decimal syntax required')
    result = Fraction(int(n), int(d))
    require(pair(result) == [n, d], 'Reduced canonical rational required')
    return result


def endpoint(value):
    require(type(value) is dict and set(value) == {'numerator', 'denominator'},
            'Original interval endpoint object required')
    return rational([value['numerator'], value['denominator']])


def pair(value):
    require(type(value) is Fraction, 'Exact Fraction required')
    return [str(value.numerator), str(value.denominator)]


@dataclass(frozen=True)
class ArtifactRef:
    name: str
    bytes: int
    sha256: str

    def __post_init__(self):
        relative_name(self.name)
        require(type(self.bytes) is int and 0 <= self.bytes <= 4194304, 'Bounded artifact byte count')
        sha(self.sha256)

    @classmethod
    def from_dict(cls, value):
        require(type(value) is dict and set(value) == {'name', 'bytes', 'sha256'},
                'Original Store artifact-reference schema required')
        return cls(**value)

    def as_dict(self):
        return dict(name=self.name, bytes=self.bytes, sha256=self.sha256)


@dataclass(frozen=True)
class Milestone:
    stage: str
    step: int
    checkpoint: ArtifactRef
    layout_json: bytes

    def __post_init__(self):
        steps = {'supervised': (8, 32), 'joint': (1, 2)}
        require(self.stage in steps and type(self.step) is int and self.step in steps[self.stage],
                'Fixed milestone stage/step required')
        require(type(self.checkpoint) is ArtifactRef, 'Immutable checkpoint reference required')
        expected = 'checkpoints/%s_%02d.f32le' % (self.stage, self.step)
        require(self.checkpoint.name == expected, 'Fixed checkpoint namespace required')
        require(type(strict_json(self.layout_json, 16384)) is dict, 'Checkpoint layout object required')

    def as_dict(self):
        return dict(stage=self.stage, step=self.step, checkpoint=self.checkpoint.as_dict(),
                    layout=strict_json(self.layout_json, 16384),
                    layout_canonical_sha256=digest(self.layout_json))


@dataclass(frozen=True)
class ActualEvaluation:
    prefix: str
    checkpoint_sha256: str
    context_indices: tuple
    target_sha256: tuple
    tree_sha256: tuple
    interval_canonical_sha256: str
    interval_input_sha256: str
    failure_mass: Fraction
    modal_means: tuple
    joint_mean: Fraction
    fee_mean: Fraction
    reward_mean: Fraction
    depth_masses: tuple
    ce_lower: Fraction
    ce_upper: Fraction
    all_text_empty: bool
    all_text_quality_zero: bool
    node_words: tuple
    nontext_words: tuple

    def __post_init__(self):
        relative_name(self.prefix)
        for item in (self.checkpoint_sha256, self.interval_canonical_sha256, self.interval_input_sha256):
            sha(item)
        require(type(self.context_indices) is tuple and self.context_indices == CONTEXTS,
                'Fixed ordered training contexts required')
        require(type(self.tree_sha256) is tuple and len(self.tree_sha256) == 8, 'Eight tree hashes')
        for item in self.tree_sha256:
            sha(item)
        require(type(self.target_sha256) is tuple and len(self.target_sha256) == 8, 'Eight target tuples')
        for row in self.target_sha256:
            require(type(row) is tuple and len(row) == 4, 'Four immutable target identities')
            for item in row:
                sha(item)
        require(type(self.modal_means) is tuple and len(self.modal_means) == 4
                and type(self.depth_masses) is tuple and len(self.depth_masses) == 3,
                'Immutable four-modal/three-depth expectations required')
        values = (self.failure_mass, self.joint_mean, self.fee_mean, self.reward_mean,
                  self.ce_lower, self.ce_upper) + self.modal_means + self.depth_masses
        require(all(type(q) is Fraction for q in values), 'Exact rational evaluation values required')
        require(0 <= self.failure_mass <= 1 and all(0 <= q <= 1 for q in self.modal_means)
                and all(q >= 0 for q in self.depth_masses) and sum(self.depth_masses) == 1
                and self.ce_lower <= self.ce_upper, 'Valid expectation/interval bounds required')
        require(type(self.all_text_empty) is bool and type(self.all_text_quality_zero) is bool,
                'Exact admission booleans required')
        require(type(self.node_words) is tuple and len(self.node_words) == 8
                and all(type(raw) is bytes for raw in self.node_words), 'Immutable node words required')
        require(type(self.nontext_words) is tuple and len(self.nontext_words) == 8,
                'Immutable nontext byte tuples required')
        require(all(type(row) is tuple and len(row) == 57
                    and all(type(raw) is bytes for raw in row) for row in self.nontext_words),
                'All 57 nontext emissions per context required')

    def as_dict(self):
        return dict(schema='natural-proposal-actual-evaluation-v1', prefix=self.prefix,
            checkpoint_sha256=self.checkpoint_sha256, context_indices=list(self.context_indices),
            target_sha256=[list(row) for row in self.target_sha256], tree_sha256=list(self.tree_sha256),
            interval_canonical_sha256=self.interval_canonical_sha256,
            interval_input_sha256=self.interval_input_sha256, atoms=584, total_mass=8192,
            failure_mass=pair(self.failure_mass), exact_modal_quality=[pair(q) for q in self.modal_means],
            exact_joint_quality=pair(self.joint_mean), exact_fee=pair(self.fee_mean),
            exact_reward=pair(self.reward_mean), depth_masses=[pair(q) for q in self.depth_masses],
            explicit_stop_mass=pair(self.depth_masses[0]+self.depth_masses[1]),
            ce_interval=dict(lower=pair(self.ce_lower), upper=pair(self.ce_upper)),
            all_text_empty=self.all_text_empty, all_text_quality_zero=self.all_text_quality_zero,
            invariant_words=dict(node_sha256=[digest(raw) for raw in self.node_words],
                nontext_sha256=[[digest(raw) for raw in row] for row in self.nontext_words]),
            scope=dict(actual_byte_hashes_and_rational_ledger_recomputed=True,
                target_quality_and_nontext_decode_authentication='separate complete artifact auditor',
                interval_enclosure_authentication='separate original-core and independent interval auditor',
                completion_is_semantic_success=False, phase_compute_in_original_fee=False))


@dataclass(frozen=True)
class GateDecision:
    stage: str
    accepted: bool
    reasons: tuple
    quantized_gain_lower: Fraction
    modal_differences: tuple
    failure_mass: Fraction

    def __post_init__(self):
        require(self.stage in ('supervised', 'joint') and type(self.accepted) is bool
                and type(self.reasons) is tuple and all(type(x) is str for x in self.reasons),
                'Immutable known-stage gate decision required')
        require(self.accepted == (not self.reasons) and type(self.quantized_gain_lower) is Fraction
                and type(self.failure_mass) is Fraction and 0 <= self.failure_mass <= 1,
                'Gate boolean and rational fields must agree')
        require(type(self.modal_differences) is tuple and len(self.modal_differences) == 4
                and all(type(x) is Fraction for x in self.modal_differences),
                'Four immutable exact modal differences required')

    def as_dict(self):
        return dict(stage=self.stage, accepted=self.accepted, reasons=list(self.reasons),
            new_minus_anchor_quantized_ce_lower=pair(self.quantized_gain_lower),
            required_unquantized_margin=pair(MARGIN),
            unquantized_ce_gain_lower=pair(self.quantized_gain_lower-MARGIN),
            modal_mean_differences=[pair(q) for q in self.modal_differences],
            failure_mass=pair(self.failure_mass))


@dataclass(frozen=True)
class Selection:
    stage: str
    anchor_checkpoint_sha256: str
    candidates: tuple
    selected_step: object
    selected_checkpoint_sha256: str
    status: str

    def __post_init__(self):
        require(self.stage in ('supervised', 'joint') and type(self.candidates) is tuple
                and len(self.candidates) == 2 and (self.selected_step is None or type(self.selected_step) is int),
                'Two immutable fixed-order candidates and exact selected step required')
        sha(self.anchor_checkpoint_sha256)
        sha(self.selected_checkpoint_sha256)
        expected = (8, 32) if self.stage == 'supervised' else (1, 2)
        for row, step in zip(self.candidates, expected):
            require(type(row) is tuple and len(row) == 3 and type(row[0]) is int
                    and row[0] == step and type(row[2]) is GateDecision and row[2].stage == self.stage,
                    'Complete fixed-order candidate gate tuple required')
            sha(row[1])
        passed = [row for row in self.candidates if row[2].accepted]
        require((self.selected_step, self.selected_checkpoint_sha256) ==
                ((passed[0][0], passed[0][1]) if passed else (None, self.anchor_checkpoint_sha256)),
                'Selection must be exactly the first passing candidate or original anchor')
        expected_status = ('selected_first_passing' if passed else
                           'capability_not_restored' if self.stage == 'supervised' else 'warmup_retained')
        require(self.status == expected_status, 'Fixed selection status differs')

    def as_dict(self):
        return dict(schema='natural-proposal-fixed-first-pass-selection-v1', stage=self.stage,
            anchor_checkpoint_sha256=self.anchor_checkpoint_sha256,
            candidates=[dict(step=step, checkpoint_sha256=checkpoint, gate=gate.as_dict())
                        for step, checkpoint, gate in self.candidates],
            selected_step=self.selected_step, selected_checkpoint_sha256=self.selected_checkpoint_sha256,
            retained_anchor=self.selected_step is None, status=self.status,
            all_fixed_candidates_scored_before_selection=True, evaluation_data_used=False)
