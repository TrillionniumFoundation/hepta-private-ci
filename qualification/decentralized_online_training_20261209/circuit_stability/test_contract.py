"""Exact counterexamples and finite controls; zero neural/model calls."""
from fractions import Fraction as F
import unittest
from contract import block_error_bound, common_gain_certificate, weighted_max


V = (F(2), F(1))
MODES = (((F(1,4), F(1)), (F(1,8), F(1,4))),
         ((F(1,4), F(1,2)), (F(1,4), F(1,8))))
BINDING = dict(circuit_definition_sha256='1'*64, parameter_bundle_sha256='2'*64,
    route_policy_sha256='3'*64, state_schema_sha256='4'*64, gain_derivation_sha256='5'*64)


def certificate(modes=MODES, weights=V, q=F(3,4), **kwargs):
    return common_gain_certificate(modes, weights, q, binding=kwargs.get('binding', BINDING),
                                   max_update_gap=2, max_message_delay=2)


def mv(a, v):
    return tuple(sum((x*y for x,y in zip(row,v)),F(0)) for row in a)


def mm(a,b):
    return tuple(tuple(sum((a[i][k]*b[k][j] for k in range(len(b))),F(0))
                       for j in range(len(b[0]))) for i in range(len(a)))


def delayed_control():
    history = [V]
    for t in range(40):
        value = list(history[-1]); i = t % 2; a = MODES[(t//3) % 2]
        # Every coordinate is updated within B=2; all delays are <= D=2.
        value[i] = sum((a[i][j]*history[max(0,t-((t+i+j)%3))][j]
                        for j in range(2)),F(0)) + V[i]/16
        history.append(tuple(value))
    rows=[]
    for t in range(4,41,4):
        window=max(weighted_max(x,V) for x in history[t-2:t+1])
        bound=block_error_bound(F(3,4),1,F(1,16),t//4)
        rows.append(dict(step=t,window_error=str(window),certified_bound=str(bound),passed=window<=bound))
    return rows


class ExactControls(unittest.TestCase):
    def test_each_nilpotent_mode_stable_but_switching_expands_fourfold(self):
        a=((F(0),F(2)),(F(0),F(0)))
        b=((F(0),F(0)),(F(2),F(0)))
        zero=((F(0),F(0)),(F(0),F(0)))
        self.assertEqual(mm(a,a),zero);self.assertEqual(mm(b,b),zero)
        self.assertEqual(mm(b,a),((F(0),F(0)),(F(0),F(4))))
        value=(F(0),F(1))
        for _ in range(6):value=mv(b,mv(a,value))
        self.assertEqual(value,(F(0),F(4**6)))
        with self.assertRaisesRegex(ValueError,'NO_DECLARED_COMMON_CONTRACTION'):
            certificate((a,b),(1,1))

    def test_weighted_certificate_and_frozen_identity(self):
        c=certificate()
        self.assertEqual(c['weighted_row_bounds'],[['3/4','1/2'],['1/2','5/8']])
        # The ordinary unweighted row sum for mode one's first row is >1.
        self.assertGreater(sum(MODES[0][0]),1)
        with self.assertRaisesRegex(ValueError,'NO_DECLARED_COMMON_CONTRACTION'):
            certificate(weights=(1,1))
        c2=certificate(binding={**BINDING,'route_policy_sha256':'6'*64})
        self.assertNotEqual(c['certificate_sha256'],c2['certificate_sha256'])
        self.assertFalse(c['native_gain_derivation_verified'])
        self.assertFalse(c['live_schedule_verified'])

    def test_fair_bounded_delay_control_satisfies_perturbed_block_bound(self):
        rows=delayed_control()
        self.assertEqual(len(rows),10)
        self.assertTrue(all(r['passed'] for r in rows))
        self.assertEqual(block_error_bound(F(3,4),0,F(1,16),5),F(1,4))
        # With initial error below the disturbance floor, blindly applying a
        # single q contraction per block could understate repeated disturbances.
        self.assertGreater(block_error_bound(F(3,4),0,F(1,16),1),F(1,16))

    def test_scalar_delayed_zero_noise_bound_is_attained(self):
        history=[F(1)]
        for t in range(12):history.append(history[max(0,t-1)]/2)
        for t in range(2,13,2):
            self.assertEqual(max(history[t-1:t+1]),block_error_bound(F(1,2),1,0,t//2))

    def test_starvation_and_unbounded_staleness_do_not_inherit_rate(self):
        state=(F(1),F(1))
        for _ in range(20):state=(state[0]/2,state[1])
        self.assertEqual(state[1],1)
        self.assertGreater(weighted_max(state,(1,1)),block_error_bound(F(1,2),1,0,10))
        # Every update reads the original state forever: freshness is violated.
        stale=[F(1)]+[F(1,2)]*20
        self.assertGreater(stale[-1],block_error_bound(F(1,2),1,0,10))

    def test_constant_experts_do_not_bound_hard_router_sensitivity(self):
        def routed(x):return F(-1) if x<0 else F(1)
        for power in range(1,9):
            eta=F(1,10**power)
            self.assertEqual((routed(eta)-routed(-eta))/(2*eta),10**power)
        # Each expert alone is constant (gain zero); the full gate is not.
        self.assertEqual(routed(F(1)),routed(F(2)))

    def test_nonnegative_gain_and_strict_contraction_are_required(self):
        with self.assertRaisesRegex(ValueError,'NONNEGATIVE_ERROR_GAIN'):
            certificate((((1,-1),(0,0)),))
        with self.assertRaisesRegex(ValueError,'POSITIVE_WEIGHTS_STRICT_CONTRACTION'):
            certificate(q=1)
        with self.assertRaisesRegex(ValueError,'EXACT_RATIONAL_REQUIRED'):
            certificate(q=0.75)

    def test_integer_norm_does_not_silently_round_through_float(self):
        value=weighted_max([2**53+1],[1])
        self.assertEqual(value,F(2**53+1))
        self.assertGreater(value,2**53)
        self.assertIs(type(value),F)
        for bad in (1.0,float('nan'),float('inf')):
            with self.assertRaisesRegex(ValueError,'EXACT_RATIONAL_REQUIRED'):
                weighted_max([bad],[1])


if __name__=='__main__':unittest.main(verbosity=2)
