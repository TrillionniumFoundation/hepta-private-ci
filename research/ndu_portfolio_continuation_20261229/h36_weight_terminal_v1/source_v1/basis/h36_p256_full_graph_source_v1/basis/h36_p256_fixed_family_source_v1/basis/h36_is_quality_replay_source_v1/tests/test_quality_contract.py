"""Ordinary exact-codec tests; no Torch, owner, model, native or capture mock."""
from fractions import Fraction
import unittest

from four_modal_joint_v1 import four_contract as old
from h36_is_quality_replay_v1 import (
    PURPOSE, QualityEvidence, read_evidence, score_pair, terminal_debit_ticks,
)
from h36_is_quality_replay_v1.quality_contract import canonical


class Stop(Exception):
    pass


class Work:
    def __init__(self, limit=None, check_at=None):
        self.count, self.limit, self.check_at = 0, limit, check_at
        self.error = Stop("ordinary-test caller cancellation")

    def take(self, label):
        if type(label) is not str:
            raise TypeError("label")
        self.count += 1
        if self.limit is not None and self.count > self.limit:
            raise self.error

    def check(self):
        if self.check_at is not None and self.count == self.check_at:
            raise self.error


def words(bits, count):
    return bits.to_bytes(4, "little") * count


def declared_record(image_output=None, speech_output=None, image_loss=Fraction(0),
                    speech_loss=Fraction(0)):
    """Synthetic codec input only; these rows do not claim any historical run."""
    h = "0" * 64
    scope = dict(purpose=PURPOSE, source_run_id="ordinary-declared-record",
        registry_generation=h, source_objective=h, resource_digest=h,
        request_support_digest=h, parameter_digests=dict.fromkeys(old.KINDS, h),
        native_identity=dict(binary_sha256=h, binary_bytes=1, source_freeze_sha256=h,
                             qualification_sha256=h, native_seal_sha256=h),
        source_generation=h, basis_generation=h,
        target_visibility="ORIGINAL_OBSERVED_RECONSTRUCTION_INPUTS",
        historical_not_live_snapshot=True, upstream_cost_rebased=False)
    records = {}
    for kind, slot, count, output, loss in (
        ("image", 0, 784, image_output, image_loss),
        ("speech", 1, 4096, speech_output, speech_loss),
    ):
        batch = "four-ndu-slot-" + str(slot).zfill(2)
        operation = batch + ":" + kind
        binding = dict.fromkeys(("model_generation", "objective_digest", "legal_actions_digest",
                                 "support_digest", "resource_profile_digest"), h)
        frontier = dict(run_id=scope["source_run_id"], process_id=kind, epoch=0, revision=1,
                        state_digest=h)
        ticket = dict(frontier=frontier, operation_id=operation, action="readout",
                      cost=dict(zip(old.AXES, old.NEXT_COST[kind+".readout"])))
        records[kind] = dict(operation_id=operation, batch_id=batch, source_binding=binding,
            ticket=ticket, state_digest=h, encoded_emission_digest=h, emission_tree_digest=h,
            target_tree_digest=h, target_f32_le=words(0, count).hex(),
            output_f32_le=(words(0, count) if output is None else output).hex(),
            valid_count=784 if kind == "image" else 1,
            loss=dict(numerator=loss.numerator, denominator=loss.denominator))
    return dict(schema="hepta.h36-is-recorded-quality.v1", scope=scope, records=records)


class QualityCodecTests(unittest.TestCase):
    def test_image_extreme_and_complete_work(self):
        trace, work = {}, Work()
        value = score_pair("image", words(0, 784), words(0x3f800000, 784), 784,
                           work=work, trace=trace)
        self.assertEqual(value, 1)
        self.assertEqual(work.count, 785)
        self.assertEqual(trace["partial"]["validated_elements"], 784)
        self.assertTrue(trace["returned"])

    def test_speech_extreme_uses_313_bit_bound(self):
        trace = {}
        value = score_pair("speech", words(0xbf800000, 4096), words(0x3f800000, 4096),
                           4096, work=Work(), trace=trace)
        self.assertEqual(value, 1)
        self.assertEqual(trace["partial"]["sum_squares_scaled"].bit_length(), 313)

    def test_subnormal_is_not_rounded_to_zero(self):
        output = words(1, 1) + words(0, 783)
        value = score_pair("image", words(0, 784), output, 784, work=Work(), trace={})
        self.assertEqual(value, Fraction(1, 784 * (1 << 298)))

    def test_mask_excludes_validated_padding(self):
        output = words(0, 1) + words(0x3f800000, 4095)
        self.assertEqual(score_pair("speech", words(0, 4096), output, 1,
                                   work=Work(), trace={}), 0)

    def test_nonfinite_padding_is_rejected(self):
        output = words(0, 4095) + words(0x7f800000, 1)
        trace = {}
        with self.assertRaisesRegex(ValueError, "NONFINITE"):
            score_pair("speech", words(0, 4096), output, 1, work=Work(), trace=trace)
        self.assertEqual(trace["partial"]["validated_elements"], 4095)
        self.assertFalse(trace["returned"])

    def test_types_shapes_counts_and_ranges(self):
        cases = [
            ("image", words(0, 784), words(0, 784), True),
            ("image", words(0, 784), words(0, 784), 783),
            ("image", bytearray(words(0, 784)), words(0, 784), 784),
            ("image", words(0, 784), words(0, 783), 784),
            ("image", words(0xbf800000, 784), words(0, 784), 784),
            ("speech", words(0x3f800000, 4096), words(0, 4096), 1),
            ("speech", words(0, 4096), words(0x40000000, 4096), 1),
        ]
        for args in cases:
            with self.subTest(args=(args[0], args[3])):
                with self.assertRaises(ValueError):
                    score_pair(*args, work=Work(), trace={})

    def test_shared_work_is_not_restarted(self):
        work = Work()
        for _ in range(2):
            trace = {}
            score_pair("image", words(0, 784), words(0, 784), 784, work=work, trace=trace)
            self.assertIs(trace["work"], work)
            self.assertEqual(trace["completed_work_units"], 785)
        self.assertEqual(work.count, 1570)

    def test_partial_and_final_cancellation_keep_original_error(self):
        for work in (Work(limit=3), Work(check_at=785), Work(check_at=0)):
            trace = {}
            with self.assertRaises(Stop) as caught:
                score_pair("image", words(0, 784), words(0, 784), 784, work=work, trace=trace)
            self.assertIs(caught.exception, work.error)
            self.assertIs(trace["primary"], work.error)
            self.assertFalse(trace["returned"])
            if work.limit == 3:
                self.assertEqual(trace["partial"]["validated_elements"], 3)
            if work.check_at == 785:
                self.assertEqual(trace["provisional"], 0)

    def test_evidence_canonical_recomputation_and_immutability(self):
        raw, work, trace = canonical(declared_record()), Work(), {}
        quality = read_evidence(raw, work=work, trace=trace)
        self.assertIs(type(quality), QualityEvidence)
        self.assertEqual(quality.raw, raw)
        self.assertEqual(work.count, 4885)
        changed = quality.document()
        changed["scope"]["purpose"] = "PREPAID_ONLINE"
        self.assertEqual(quality.document()["scope"]["purpose"], PURPOSE)
        with self.assertRaises(AttributeError):
            quality._raw = b"x"
        with self.assertRaises(ValueError):
            read_evidence(raw+b" ", work=Work(), trace={})

    def test_record_refuses_online_wrong_binding_and_wrong_loss(self):
        for change in (
            lambda d: d["scope"].update(purpose="PREPAID_ONLINE"),
            lambda d: d["records"]["image"]["source_binding"].update(objective_digest="1"*64),
            lambda d: d["records"]["image"]["loss"].update(numerator=1),
            lambda d: d["records"]["image"]["ticket"]["cost"].update(neural_calls=True),
        ):
            record = declared_record(); change(record)
            with self.assertRaises(ValueError):
                read_evidence(canonical(record), work=Work(), trace={})

    def test_terminal_quality_and_exact_aggregate_rounding(self):
        image = words(0x3f800000, 1) + words(0, 783)
        speech = words(0x3f000000, 1) + words(0, 4095)
        quality = read_evidence(canonical(declared_record(
            image, speech, Fraction(1, 784), Fraction(1, 16))), work=Work(), trace={})
        p = (0, 2, 2, 0)
        extra = Fraction(3_000_000_000, 784) + Fraction(4_000_000_000, 16)
        ticks = terminal_debit_ticks(p, quality)
        self.assertEqual(ticks, old.terminal_loss(p) - (-extra.numerator // extra.denominator))
        exact = old.terminal_loss(p) + extra
        self.assertLessEqual(exact, ticks)
        self.assertLess(ticks-exact, 1)
        self.assertEqual(terminal_debit_ticks((0, 0, 0, 0), quality), 18_005_000_000)

    def test_absent_completion_does_not_receive_quality_credit(self):
        quality = read_evidence(canonical(declared_record()), work=Work(), trace={})
        self.assertEqual(terminal_debit_ticks((32, 2, 2, 0), quality), 5_002_000_000)
        self.assertEqual(terminal_debit_ticks((0, 1, 1, 0), quality), 18_005_000_000)
