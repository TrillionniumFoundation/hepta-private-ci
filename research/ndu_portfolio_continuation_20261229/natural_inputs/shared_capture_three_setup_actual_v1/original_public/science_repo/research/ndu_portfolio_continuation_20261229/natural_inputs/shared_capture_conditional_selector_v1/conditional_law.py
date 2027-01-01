"""Frozen, train-only cell estimator; this is not a learned true-state critic."""
from dataclasses import dataclass
from fractions import Fraction

from .return_contract import (
    digest, sha, unpack_loss, validate_features, validate_training_bank,
)

SCALE = 10_000_000_000
TRAIN_CAPTURES = (
    "bear", "bmx-bumps", "breakdance-flare", "bus", "car-turn", "elephant",
    "flamingo", "hike", "kite-walk", "lucia", "mallard-fly", "motorbike",
    "paragliding", "rhino", "rollerblade", "scooter-gray", "soccerball",
    "surf", "swing", "tennis", "train",
)
DATASET_SHA = "c2e6505fd848d7282475fd367aa534843ff576d5e7d197dcf3defb1f332bc16d"


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


@dataclass(frozen=True)
class CellLaw:
    generation: str
    query_capture_id: str
    cell: int
    capture_ids: tuple
    image_point: Fraction
    video_losses: tuple
    sample_image_losses: tuple

    def terminal_ticks(self, image_present, video_count):
        if type(image_present) is not bool or type(video_count) is not int or not 0 <= video_count <= 4:
            raise ValueError("declared terminal output prefix")
        image = self.image_point if image_present else Fraction(1)
        values = []
        for video in self.video_losses:
            utility = -image / 2 - (sum(video[:video_count], Fraction(0)) + 4 - video_count) / 8
            ticks = (SCALE * utility).numerator // (SCALE * utility).denominator
            if not -SCALE <= ticks <= 0:
                raise ValueError("bounded downward terminal quantization")
            values.append(ticks)
        return tuple(values)

    def report(self):
        n = len(self.capture_ids)
        means = tuple(sum(row[j] for row in self.video_losses) / n for j in range(4))
        covariance = tuple(tuple(sum((row[j] - means[j]) * (row[k] - means[k])
                                     for row in self.video_losses) / n
                                 for k in range(4)) for j in range(4))
        return {
            "schema": "hepta.shared-capture-cell-estimate.v1",
            "law_generation": self.generation, "cell": self.cell,
            "query_capture_id": self.query_capture_id, "support_captures": list(self.capture_ids),
            "atom_count": n, "counts": [1] * n,
            "image_point_mse": rational(self.image_point),
            "estimated_image_risk_variance": 0,
            "sample_image_mse_range": [rational(min(self.sample_image_losses)),
                                       rational(max(self.sample_image_losses))],
            "joint_video_mse_means": [rational(x) for x in means],
            "joint_video_mse_covariance": [[rational(x) for x in row] for row in covariance],
            "true_full_past_conditional_error_bound": None,
            "independent_capture_calibration_bound": None,
            "single_atom_empirical_zero_is_not_deterministic_future": n == 1,
            "risk_scope": "joint video errors within a fixed past-feature cell",
            "image_variation_across_captures_used_as_future_risk": False,
        }


class EmpiricalCellEstimator:
    def __init__(self, bank, model_family_generation, collector_sha, scorer_sha, contract_sha):
        for value in (model_family_generation, collector_sha, scorer_sha, contract_sha):
            sha(value, "pinned bank provenance")
        self.rows = validate_training_bank(bank, DATASET_SHA, model_family_generation, TRAIN_CAPTURES)
        expected = {
            "collector_source_freeze_sha256": collector_sha,
            "scorer_source_freeze_sha256": scorer_sha, "contract_source_sha256": contract_sha,
        }
        if any(bank[key] != value for key, value in expected.items()):
            raise ValueError("bank collector/scorer/contract generation changed")
        self.model_family_generation = model_family_generation
        self.bank_sha256 = digest(bank)

    def condition(self, query_capture_id, features):
        validate_features(features)
        if type(query_capture_id) is not str or not query_capture_id or len(query_capture_id) > 64:
            raise ValueError("declared request capture")
        rows = tuple(row for row in self.rows if row["features"]["cell"] == features["cell"]
                     and row["capture_id"] != query_capture_id)
        if not rows:
            raise ValueError("unsupported condition: no train capture after self-exclusion")
        image = tuple(Fraction.from_float(unpack_loss(row["loss_bits"]["image_mse"])) for row in rows)
        videos = tuple(tuple(Fraction.from_float(unpack_loss(word))
                       for word in row["loss_bits"]["video_frame_mse"]) for row in rows)
        lineage = {
            "schema": "hepta.structural-cell-return-law.v1", "bank_sha256": self.bank_sha256,
            "features": features, "query_capture_id": query_capture_id,
            "support_captures": [row["capture_id"] for row in rows],
            "image_model": "cell mean point estimate, zero conditional risk",
            "video_model": "uniform paired four-frame empirical error vectors",
            "terminal_rounding": "floor utility to 1e-10",
        }
        return CellLaw(digest(lineage), query_capture_id, features["cell"],
                       tuple(row["capture_id"] for row in rows), sum(image) / len(image),
                       videos, image)
