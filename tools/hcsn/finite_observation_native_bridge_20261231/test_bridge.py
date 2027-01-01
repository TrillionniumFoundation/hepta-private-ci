"""Host mechanics with explicitly fabricated buffers; zero HIA/native execution."""
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from ..binary_stopping_field_20261231.finite_observation import FiniteObservationField
from ..binary_stopping_field_20261231.field import canonical, identity, strict_json
from ..integer_mass_bellman_native_20261231 import adapter, layout as L, raw
from .bridge import BoundRequest, inspect_retained
from .transport import admission_workload, freeze_protocol, invoke_once


def request(horizon=1, prior=Fraction(1, 2), accuracy=Fraction(3, 4),
            cost=Fraction(1, 10), coordinate=None, operation="query"):
    model = FiniteObservationField(prior, accuracy, cost, horizon)
    state = model.initial_state if coordinate is None else next(
        i for i, row in enumerate(model.rows) if row[:2] == coordinate)
    payload = model.dumps()
    return BoundRequest(payload, identity(payload), state, model.rows[state][:2], operation)


def fabricated_buffers(bound):
    """Encode stored rows as an ABI fixture, never as evidence of HIA execution."""
    head, c = bound._head, bound._compiled
    rows = {(row[0], row[1]): row for row in head.rows}
    data = bytearray(raw.pack_output())
    k, h, belief = head.rows[bound.target][:3]
    ranks = {}

    def scaled(value, denominator):
        exact = value*denominator
        if exact.denominator != 1:
            raise AssertionError("fixture is not exactly representable")
        return exact.numerator

    def node(index, k, h, masses):
        row, base = rows[(k, h)], L.NODE_BASE+index*L.FRAME_BYTES
        total, scale = sum(masses), c.ordinary_scale[h]
        denominator = c.q_w*scale*total
        if h:
            for positive in (0, 1):
                e0 = c.p_q16 if positive else L.D-c.p_q16
                node(2*index+1+positive, k-1+2*positive, h-1,
                     (masses[0]*L.D*e0, masses[1]*L.D*(L.D-e0)))
        children = [ranks[2*index+1], ranks[2*index+2]] if row[8] == 2 else [0xffffffff]*2
        rank = 2+children[0]*L.ROWS[h-1]+children[1] if row[8] == 2 else row[8]
        ranks[index] = rank
        words = {L.FRAME_VISITED: 1, L.FRAME_DEPTH: h,
            L.FRAME_REASON: 2 if not h else 6 if row[8] == 2 else 7,
            L.FRAME_ACTION: row[8], L.FRAME_RANK: rank,
            L.FRAME_CHILDREN[0]: children[0], L.FRAME_CHILDREN[1]: children[1],
            L.FRAME_BEST_ACTION: 0 if row[4][0] >= row[4][1] else 1}
        for offset, value in words.items():
            raw.put32(data, base+offset, value)
        for offset, value in zip(L.FRAME_MASS, masses):
            raw.put_unsigned(data, base+offset, value, L.MASS_LIMBS)
        raw.put_unsigned(data, base+L.FRAME_TOTAL, total, L.MASS_LIMBS)
        raw.put_unsigned(data, base+L.FRAME_SCALE, scale, L.SCORE_LIMBS)
        for offset, value in ((L.FRAME_SCORE, scaled(row[5], denominator)),
                (L.FRAME_BEST, scaled(max(row[4][:2]), denominator)),
                (L.FRAME_OBSERVED, scaled(row[4][2], denominator) if h else 0),
                (L.FRAME_UPPER, c.ordinary_observation_bound[h]*total if h else 0)):
            raw.put_signed(data, base+offset, value, L.SCORE_LIMBS)

    node(0, k, h, (belief.numerator, belief.denominator-belief.numerator))
    root = L.NODE_BASE
    data[L.OUT_SCORE:L.OUT_SCORE+L.SIGNED_BYTES] = data[
        root+L.FRAME_SCORE:root+L.FRAME_SCORE+L.SIGNED_BYTES]
    raw.put_unsigned(data, L.OUT_DENOMINATOR, c.q_w*c.ordinary_scale[h], L.SCORE_LIMBS)
    for dst, src in ((L.OUT_ACTION, L.FRAME_ACTION), (L.OUT_RANK, L.FRAME_RANK),
                    *zip(L.OUT_CHILDREN, L.FRAME_CHILDREN)):
        raw.put32(data, dst, raw.read32(data, root+src))
    for offset, value in ((L.OUT_NODES, len(ranks)), (L.OUT_KERNELS, len(ranks)-1),
                          (L.OUT_HORIZON, h), (L.OUT_COMMIT, 1), (L.OUT_P, c.p_q16)):
        raw.put32(data, offset, value)
    return [bound.config, bound.query, bytes(data)]


def fabricated_receipt(buffers, status=0):
    return dict(artifact=dict(adapter.IMAGE), status="returned", termination_confirmed=True,
        values=[status], buffers=[dict(argument=i, kind=kind, byte_length=len(data),
            sha256=identity(data), artifact=dict(sha256=identity(data)))
            for i, (data, kind) in enumerate(zip(buffers, ("readbuf", "readbuf", "mutbuf")))])


class BindingTests(TestCase):
    def test_exact_q_full_subtree_and_unavailable_zero_quota(self):
        for h in range(4):
            q = request(horizon=h)
            buffers = fabricated_buffers(q)
            answer = inspect_retained(q, fabricated_receipt(buffers), buffers)
            expected = q._head.forward(q.target)
            self.assertEqual(answer["q"], [
                [x.numerator, x.denominator] if x is not None else None for x in expected["q"]])
            self.assertEqual((answer["action"], answer["action_mask"], answer["checked_nodes"]),
                             (expected["action"], list(expected["action_mask"]), (1 << (h+1))-1))
            self.assertFalse(answer["execution_origin_authenticated"])
            self.assertFalse(answer["native_profile_qualified"])

    def test_both_ties_stop_first_and_observation_still_has_counterfactual_q(self):
        q = request(cost=Fraction(1, 4))
        buffers = fabricated_buffers(q)
        answer = inspect_retained(q, fabricated_receipt(buffers), buffers)
        self.assertEqual((answer["q"], answer["action"]), ([[1, 2]]*3, 0))
        with self.assertRaises(ValueError):
            request(cost=Fraction(1, 4), operation="positive")
        with self.assertRaises(ValueError):
            request(horizon=0, operation="negative")

    def test_observation_preserves_head_and_reduces_quota(self):
        q = request(horizon=3, cost=Fraction(1, 50), operation="positive")
        b = q.binding()
        self.assertEqual((b["state_before"]["net_index"], b["state_before"]["remaining"],
                          b["state_after"]["net_index"], b["state_after"]["remaining"]), (0, 3, 1, 2))
        buffers = fabricated_buffers(q)
        self.assertEqual(inspect_retained(q, fabricated_receipt(buffers), buffers)["checked_nodes"], 7)
        for symbol in ("", "POSITIVE", 1, True):
            with self.assertRaises(ValueError):
                request(operation=symbol)

    def test_complete_head_and_explicit_coordinates_are_both_required(self):
        q = request(horizon=3)
        for digest, state, coords in ((q.expected_head_identity, q.state, (0, 1)),
                ("0"*64, q.state, q.coordinates),
                (q.expected_head_identity, True, q.coordinates)):
            with self.assertRaises(ValueError):
                BoundRequest(q.payload, digest, state, coords)
        changed = strict_json(q.payload)
        changed["rows"][0]["q"][0][0] += 1
        payload = canonical(changed)
        with self.assertRaises(ValueError):
            BoundRequest(payload, identity(payload), q.state, q.coordinates)

    def test_subdomain_rejection_does_not_round_or_reset_a_quota(self):
        for arguments in (dict(horizon=4), dict(accuracy=Fraction(2, 3)), dict(cost=Fraction(2))):
            with self.assertRaises(ValueError):
                request(**arguments)
        q = request(horizon=4, coordinate=(-1, 3))
        buffers = fabricated_buffers(q)
        self.assertEqual(inspect_retained(q, fabricated_receipt(buffers), buffers)["checked_nodes"], 15)

    def test_identical_numeric_queries_do_not_merge_head_and_state_identities(self):
        a = request(horizon=1)
        b = request(horizon=3, coordinate=(0, 1))
        self.assertEqual((a.config, a.query), (b.config, b.query))
        self.assertNotEqual(a.identity, b.identity)
        self.assertNotEqual(freeze_protocol(a), freeze_protocol(b))

    def test_mutated_readonly_input_and_unmatched_model_are_rejected(self):
        q = request()
        for index in (0, 1, 2):
            buffers = fabricated_buffers(q)
            changed = bytearray(buffers[index])
            offset = 32 if index == 0 else 8 if index == 1 else L.OUT_P
            raw.put32(changed, offset, raw.read32(changed, offset)+1)
            buffers[index] = bytes(changed)
            with self.assertRaises(ValueError):
                inspect_retained(q, fabricated_receipt(buffers), buffers)

    def test_plausible_record_with_wrong_counterfactual_value_is_rejected(self):
        q = request(cost=Fraction(1, 4))
        buffers = fabricated_buffers(q)
        changed = bytearray(buffers[2])
        offset = L.NODE_BASE+L.FRAME_OBSERVED
        raw.put_signed(changed, offset, raw.signed(changed, offset)+1, L.SCORE_LIMBS)
        buffers[2] = bytes(changed)
        with self.assertRaises(ValueError):
            inspect_retained(q, fabricated_receipt(buffers), buffers)

    def test_one_attempt_retains_intent_and_fences_unknown_without_a_second_call(self):
        q, calls = request(), []
        protocol = freeze_protocol(q)
        with TemporaryDirectory() as temporary:
            native = object.__new__(adapter.NativeIntegerBellman)
            native.protocol_sha256 = identity(protocol)
            native.receipt = dict(protocol_sha256=identity(protocol),
                source=dict(sha256=adapter.SOURCE_SHA), image=dict(adapter.IMAGE))
            native.sequence, native.fenced, native.owner = 0, False, object()
            native.workdir = Path(temporary)
            (native.workdir/"ADMISSION_WORKLOAD.json").write_bytes(
                adapter.canonical(admission_workload(q))+b"\n")

            def unknown(_self, config, query, before, key):
                calls.append(key)
                self.assertTrue((native.workdir/"finite_observation_binding"/"INTENT.json").is_file())
                native.sequence += 1
                raise RuntimeError("synthetic unknown for host-control test only")

            with patch.object(adapter.NativeIntegerBellman, "invoke", unknown):
                with self.assertRaises(RuntimeError):
                    invoke_once(native, q, protocol)
                with self.assertRaises(ValueError):
                    invoke_once(native, q, protocol)
            self.assertEqual(calls, ["integer-bellman-native01/1"])
            self.assertTrue(native.fenced)
            self.assertTrue((native.workdir/"finite_observation_binding"/"BRIDGE_FAILURE.json").is_file())


    def test_unmatched_admission_workload_rejects_before_the_owned_attempt(self):
        q = request()
        protocol = freeze_protocol(q)
        with TemporaryDirectory() as temporary:
            native = object.__new__(adapter.NativeIntegerBellman)
            native.protocol_sha256 = identity(protocol)
            native.receipt = dict(protocol_sha256=identity(protocol),
                source=dict(sha256=adapter.SOURCE_SHA), image=dict(adapter.IMAGE))
            native.sequence, native.fenced, native.owner = 0, False, object()
            native.workdir = Path(temporary)
            (native.workdir/"ADMISSION_WORKLOAD.json").write_bytes(b"{}\n")
            with patch.object(adapter.NativeIntegerBellman, "invoke") as call:
                with self.assertRaises(ValueError):
                    invoke_once(native, q, protocol)
                call.assert_not_called()
            self.assertFalse((native.workdir/"finite_observation_binding").exists())


if __name__ == "__main__":
    main()
