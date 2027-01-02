"""Paired conditional future law; no image point estimate or future reader."""
from dataclasses import dataclass, field
from fractions import Fraction

from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery
from shared_capture_conditional_selector_v1.return_contract import (
    canonical, digest, sha, unpack_loss, validate_features)
from .future_bank import (FEATURE_DIGEST, SCORE_DIGEST, MODES, TRAIN_CAPTURES,
    FutureRow, fresh_work, require, tick, validate_training_bank)

SCALE = 10_000_000_000
FEATURE_KEYS = ("last_rgb_sum", "temporal_abs_sum", "cell")


class UnsupportedCondition(ValueError):
    """The fixed past cell has no legal train capture after self-exclusion."""


@dataclass(frozen=True)
class FutureCellLaw:
    bank_sha256: str
    model_family_generation: str
    query_identity: str
    query_capture_id: str
    query_past_rgb_sha256: str
    features: tuple
    rows: tuple
    work: dict = field(compare=False, repr=False)
    _generation: str = field(init=False, compare=True, repr=False)

    def __post_init__(self):
        tick(self.work, "law_validations_attempted")
        for value in (self.bank_sha256, self.model_family_generation,
                      self.query_identity, self.query_past_rgb_sha256):
            sha(value, "paired law provenance")
        require(type(self.query_capture_id) is str and 1 <= len(self.query_capture_id) <= 96,
                "bounded query capture identity")
        require(type(self.features) is tuple and len(self.features) == 3, "exact feature tuple")
        validate_features(dict(zip(FEATURE_KEYS, self.features)))
        require(type(self.rows) is tuple and 1 <= len(self.rows) <= 21 and
                all(type(r) is FutureRow for r in self.rows), "typed nonempty paired support")
        require(len(set(self.capture_ids)) == len(self.rows) and
                self.query_capture_id not in self.capture_ids and
                all(r.cell == self.cell for r in self.rows), "same cell with capture exclusion")
        for row in self.rows:
            require(row.capture_id in TRAIN_CAPTURES and type(row.features) is tuple and
                    len(row.features) == 3, "train-only immutable support identity")
            validate_features(dict(zip(FEATURE_KEYS, row.features)))
            for value in (row.past_rgb_sha256, row.future_rgb_sha256, row.row_digest):
                sha(value, "immutable row provenance")
            require(type(row.losses) is tuple and type(row.loss_words) is tuple and
                    len(row.losses) == len(row.loss_words) == 2, "both mode vectors")
            for words, losses in zip(row.loss_words, row.losses):
                require(type(words) is tuple and type(losses) is tuple and
                        len(words) == len(losses) == 5, "image4 plus video4..7")
                for word, loss in zip(words, losses):
                    tick(self.work, "loss_words_attempted")
                    exact = Fraction.from_float(unpack_loss(word))
                    require(type(loss) is Fraction and loss == exact,
                            "decoded loss equals original F64 word")
                    tick(self.work, "loss_words_completed")
        value = dict(schema="hepta.paired-future-cell-law.v1", bank=self.bank_sha256,
            model=self.model_family_generation, query=self.query_identity,
            query_capture=self.query_capture_id, past=self.query_past_rgb_sha256,
            features=list(self.features), feature_rule=FEATURE_DIGEST, score_rule=SCORE_DIGEST,
            support=[dict(capture=r.capture_id, row=r.row_digest, words=r.loss_words)
                     for r in self.rows], counts=[1]*len(self.rows),
            rounding="floor utility times 1e10", reveal="terminal only")
        object.__setattr__(self, "_generation", digest(value))
        tick(self.work, "law_validations_completed")

    @property
    def cell(self):
        return self.features[2]

    @property
    def capture_ids(self):
        return tuple(r.capture_id for r in self.rows)

    @property
    def generation(self):
        return self._generation

    def terminal_ticks(self, image_mode, video_mode, count):
        tick(self.work, "terminal_calls_attempted")
        require(image_mode in ("absent", *MODES) and type(count) is int and
                ((video_mode == "absent" and count == 0) or
                 (video_mode in MODES and 1 <= count <= 4)),
                "one of the 27 declared image/video mode-prefix choices")
        result = []
        for row in self.rows:
            tick(self.work, "terminal_atoms_attempted")
            image = Fraction(1) if image_mode == "absent" else row.losses[MODES.index(image_mode)][0]
            video = () if video_mode == "absent" else row.losses[MODES.index(video_mode)][1:1+count]
            utility = -image/2-(sum(video, Fraction())+4-count)/8
            scaled = SCALE*utility
            value = scaled.numerator//scaled.denominator
            require(-SCALE <= value <= 0, "bounded downward terminal quantization")
            result.append(value)
            tick(self.work, "terminal_atoms_completed")
        tick(self.work, "terminal_calls_completed")
        return tuple(result)

    def report(self):
        return dict(schema="hepta.paired-future-cell-report.v1", law_generation=self.generation,
            bank_sha256=self.bank_sha256, model_family_generation=self.model_family_generation,
            query_capture_id=self.query_capture_id, query_past_rgb_sha256=self.query_past_rgb_sha256,
            feature_schema_digest=FEATURE_DIGEST, score_rule_digest=SCORE_DIGEST, cell=self.cell,
            support_captures=list(self.capture_ids), atom_count=len(self.rows), counts=[1]*len(self.rows),
            joint_loss_columns=["learned:image4", "learned:video4", "learned:video5",
                "learned:video6", "learned:video7", "persistence:image4",
                "persistence:video4", "persistence:video5", "persistence:video6", "persistence:video7"],
            image_point_estimate_used=False, persistence_future_zero_assumed=False,
            independent_member_marginals_resampled=False, report_contains_loss_atoms=False,
            singleton_empirical_law_is_not_true_deterministic_future=len(self.rows)==1,
            true_full_past_conditional_error_bound=None, independent_capture_calibration_bound=None,
            generated_prefix_reconditioning=False, authority="DENY_ALL")

    def private_witness(self):
        tick(self.work, "private_witness_calls")
        value = dict(schema="hepta.paired-future-private-witness.v1", report=self.report(),
            query_identity=self.query_identity, features=list(self.features),
            rows=[r.private_witness() for r in self.rows],
            full_training_bank_reauthentication_claimed=False, authority="DENY_ALL")
        require(len(canonical(value)) <= 65536, "bounded private continuation witness")
        return value


class FutureCellEstimator:
    """One validated training bank; conditioning never opens a future input."""
    def __init__(self, bank, model_family_generation, collector_sha256, scorer_sha256,
                 contract_source_sha256, work=None):
        self.work = fresh_work() if work is None else work
        self.model_family_generation = model_family_generation
        self.rows, self.bank_sha256 = validate_training_bank(bank, model_family_generation,
            collector_sha256, scorer_sha256, contract_source_sha256, self.work)
        self.collector_sha256 = collector_sha256
        self.scorer_sha256 = scorer_sha256
        self.contract_source_sha256 = contract_source_sha256

    def condition(self, query):
        tick(self.work, "condition_attempts")
        require(type(query) is PaidQuery, "original strict paid query with new objective")
        query.__post_init__()
        identity = query.identity()
        require(query.model_family_generation == self.model_family_generation,
                "future law model family binding")
        features = tuple(query.features[k] for k in FEATURE_KEYS)
        selected = []
        for row in self.rows:
            tick(self.work, "support_row_checks")
            if row.capture_id == query.capture_id:
                require(row.past_rgb_sha256 == query.past_rgb_sha256 and row.features == features,
                        "query capture has wrong past bytes or integer features")
            elif row.cell == features[2]:
                selected.append(row)
        if not selected:
            raise UnsupportedCondition("empty train cell after whole-capture self-exclusion")
        require(query.identity() == identity, "query changed while conditioning")
        law = FutureCellLaw(self.bank_sha256, self.model_family_generation, identity,
            query.capture_id, query.past_rgb_sha256, features, tuple(selected), self.work)
        tick(self.work, "condition_completed")
        return law
