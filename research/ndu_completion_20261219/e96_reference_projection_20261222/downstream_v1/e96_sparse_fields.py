"""Map admitted E96 saved rows to the unchanged sparse solver wire schema.
No file access, Fraction construction, solver, rank, model, or parameter edits.
External source/H admission and full strict-proof verification remain required.
"""
from math import gcd
import time

SOURCE_BITS, SPARSE_BITS, RECORD_CAP = 16384, 4096, 736
LABELS = ("root_net_CE", "mean_quality", "minus_mean_pixel_error", "minus_mean_MAC")
ORDER = ("theta.image_refiner__2__bias[64]", "theta.image_refiner__0__bias[32]")


def need(condition, label):
    if not condition:
        raise ValueError(label)


class Records:
    def __init__(self):
        self.attempted = self.returned = self.maximum_bits = 0

    def read(self, value):
        need(self.attempted < RECORD_CAP, "exact_record_parse_cap")
        self.attempted += 1
        need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
             "exact_hex_record_fields")
        n, d = value["numerator_hex"], value["denominator_hex"]
        need(type(n) is type(d) is str and len(n) <= 4100 and len(d) <= 4100,
             "bounded_hex_before_integer_parse")
        n, d = int(n, 16), int(d, 16)
        bits = max(abs(n).bit_length(), abs(d).bit_length())
        self.maximum_bits = max(self.maximum_bits, bits)
        need(bits <= SOURCE_BITS and d > 0, "source_record_bit_cap_and_denominator")
        need(gcd(abs(n), d) == 1 and hex(n) == value["numerator_hex"]
             and hex(d) == value["denominator_hex"], "canonical_reduced_hex_record")
        self.returned += 1
        return [n, d]

    def vector(self, values, width):
        need(type(values) is list and len(values) == width, "exact_vector_shape")
        return [self.read(x) for x in values]

    def matrix(self, values, height, width):
        need(type(values) is list and len(values) == height, "exact_matrix_shape")
        return [self.vector(row, width) for row in values]

    def report(self):
        return dict(record_attempts=self.attempted, record_returns=self.returned,
            record_cap=RECORD_CAP, maximum_input_bits=self.maximum_bits,
            source_bit_cap=SOURCE_BITS, sparse_input_bit_cap=SPARSE_BITS,
            new_Fraction_operations=0, new_rank_or_solver_calls=0,
            scope="Canonical integer parsing/GCD/sign comparisons; not every Python or GCD bit operation.")


def negative(values):
    return [[-n, d] for n, d in values]


def extract(projection, cost, strict, observation):
    """Caller passes full, separately pinned JSON objects and a fresh observation.
    Return exactly {schema,B,b0}; metadata stays outside the solver input.
    """
    need(type(observation) is dict and not observation, "fresh_extraction_observation")
    started, cpu, records = time.perf_counter_ns(), time.process_time_ns(), Records()
    try:
        need(all(type(v) is dict for v in (projection, cost, strict)), "saved_objects")
        seed = projection["seed"]
        need(type(seed) is int and seed in (7103, 8207, 9301)
             and all(type(v["seed"]) is int and v["seed"] == seed for v in (cost, strict)),
             "same_fixed_seed")
        need(projection["schema"] == "hepta.e96.new-block-reference-projection.v1"
             and projection["complete"] is True and projection["old_64_exact"] is True
             and projection["old_MAC_slice_exact"] is True
             and projection["baseline"] == "original_STEP600"
             and type(projection["rows"]) is int and projection["rows"] == 512
             and type(projection["coordinate_order"]) is list
             and projection["coordinate_order"] == list(ORDER), "fixed_E96_projection_scope")
        need(cost["schema"] == "hepta.e96.anchored-cost-extension.v1"
             and cost["completed"] is True and cost["old_slice_exact"] is True
             and type(cost["rows"]) is type(cost["prefixes"]) is int
             and cost["rows"] == 512 and cost["prefixes"] == 5120
             and cost["physical_qplus_derivative_claimed"] is False,
             "completed_anchored_cost_not_physical_derivative")
        need(strict["schema"] == "hepta.strict-margin.direction-certificate.v1",
             "original_strict_certificate_schema")
        old = records.matrix(projection["old_rows"], 4, 64)
        new = records.matrix(projection["new_rows"], 4, 32)
        old_strict = records.matrix(strict["gradients"], 3, 64)
        old_cost = records.vector(strict["cost_gradient"], 64)
        saved_old_cost = records.vector(cost["old_cost_gradient"], 64)
        saved_new_cost = records.vector(cost["new_cost_gradient"], 32)
        need(old[:3] == old_strict and old[3] == negative(old_cost)
             and old_cost == saved_old_cost, "same_raw_signed_old_64_rows")
        need(new[3] == negative(saved_new_cost), "exact_new_negative_MAC_sign")
        need(records.returned == RECORD_CAP, "complete_736_record_mapping")
        need(all(max(abs(n).bit_length(), d.bit_length()) <= SPARSE_BITS
                 for row in new for n, d in row), "existing_sparse_input_bit_cap_4096")
        document = dict(schema="hepta.sparse-nullspace.input.v1", B=new[1:], b0=new[0])
        observation.update(complete=True, status="mapped_only", seed=seed,
            row_labels=list(LABELS), raw_units_preserved=True, rows_normalized=False,
            original_STEP600_required=True, same_old_64_rows=True,
            new_MAC_sign_crosscheck=True, source_or_H_admission_performed_here=False,
            full_strict_proof_reverified_here=False, sparse_solver_executed=False,
            candidate_formed=False, actual_endpoint_evaluated=False)
        return document
    except BaseException as error:
        observation.update(complete=False, status="mapping_rejected_or_incomplete",
            failure=dict(type=type(error).__name__, message=str(error)))
        raise
    finally:
        observation.update(cost=records.report(), wall_ns=time.perf_counter_ns()-started,
                           cpu_ns=time.process_time_ns()-cpu)
