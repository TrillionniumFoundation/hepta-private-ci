"""Identifiability, admissibility, noise and independent-law regression checks."""

import unittest

import numpy as np

from generator_compiler import (
    BirthDeath, CompileRefused, RiskProbe, compile_fields,
    finite_horizon_absorption, hitting_field, rate_perturbation_bound,
    recover_sg, sg_generator, lower_to_shared_control,
)


class GeneratorCompilerTests(unittest.TestCase):
    def setUp(self):
        self.model = BirthDeath([.6, 1.4, .9, 2.1, .7], [1.3, .7, 1.8, .8, 1.2])

    def test_two_sides_recover_spatial_generator_and_unseen_discounts(self):
        result = compile_fields(hitting_field(self.model, .4), hitting_field(self.model, .4, (0., 1.)))
        np.testing.assert_allclose(result.model.left, self.model.left, rtol=1e-12)
        np.testing.assert_allclose(result.model.right, self.model.right, rtol=1e-12)
        for discount in (0., .01, 1., 3.):
            np.testing.assert_allclose(hitting_field(result.model, discount, (.3, .8)).values,
                                       hitting_field(self.model, discount, (.3, .8)).values, atol=1e-13)
        self.assertLess(result.forward_field_max_abs, 1e-13)
        self.assertFalse(result.model.left.flags.writeable)

    def test_same_side_two_discounts_identify_rates(self):
        result = compile_fields(hitting_field(self.model, .2), hitting_field(self.model, .9))
        np.testing.assert_allclose(result.model.left, self.model.left, rtol=1e-11)
        np.testing.assert_allclose(result.model.right, self.model.right, rtol=1e-11)

    def test_zero_discount_scale_is_unidentified(self):
        left = hitting_field(self.model, 0.)
        right = hitting_field(self.model, 0., (0., 1.))
        np.testing.assert_allclose(left.values+right.values, 1., atol=1e-14)
        scaled = BirthDeath(self.model.left*7, self.model.right*7)
        np.testing.assert_allclose(left.values, hitting_field(scaled, 0.).values, atol=1e-14)
        with self.assertRaisesRegex(CompileRefused, "time scale"):
            compile_fields(left, right)
        self.assertGreater(np.max(np.abs(hitting_field(self.model, .4).values
                                        - hitting_field(scaled, .4).values)), .05)

    def test_identical_probes_are_rejected_as_unresolved(self):
        probe = hitting_field(self.model, .4)
        with self.assertRaisesRegex(CompileRefused, "unresolved"):
            compile_fields(probe, probe)

    def test_probability_fields_can_be_physically_incompatible(self):
        # With one interior state, f_left+f_right>1 at positive discount
        # demands a negative exit rate even though each field is in [0,1].
        left = RiskProbe(.3, (1., 0.), [1., .8, 0.])
        right = RiskProbe(.3, (0., 1.), [0., .8, 1.])
        with self.assertRaisesRegex(CompileRefused, "inadmissible"):
            compile_fields(left, right)

    def test_condition_and_rate_budgets_refuse_without_input_mutation(self):
        first, second = hitting_field(self.model, .4), hitting_field(self.model, .4, (0., 1.))
        before = first.values.copy(), second.values.copy()
        with self.assertRaisesRegex(CompileRefused, "unresolved"):
            compile_fields(first, second, max_condition=1.)
        with self.assertRaisesRegex(CompileRefused, "inadmissible"):
            compile_fields(first, second, maximum_rate=.1)
        np.testing.assert_array_equal(first.values, before[0])
        np.testing.assert_array_equal(second.values, before[1])

    def test_declared_noise_bound_contains_observed_perturbations(self):
        first, second = hitting_field(self.model, .4), hitting_field(self.model, .4, (0., 1.))
        reference = compile_fields(first, second)
        epsilon = 1e-7
        bounds = rate_perturbation_bound(reference, .4, epsilon)
        rng = np.random.default_rng(97213)
        for _ in range(24):
            probes = []
            for p in (first, second):
                values = p.values.copy()
                values[1:-1] += rng.uniform(-epsilon, epsilon, self.model.size)
                probes.append(RiskProbe(p.discount, p.boundary, values))
            changed = compile_fields(*probes)
            error = np.maximum(np.abs(changed.model.left-reference.model.left),
                               np.abs(changed.model.right-reference.model.right))
            self.assertTrue(np.all(error <= bounds+1e-12))

    def test_uniformization_has_known_one_site_solution(self):
        model = BirthDeath([2.], [3.])
        for t in (0., .1, 1., 4.):
            absorption, tail = finite_horizon_absorption(model, t)
            expected = np.array([[.4, .6]])*(-np.expm1(-5*t))
            np.testing.assert_allclose(absorption, expected, atol=1e-13, rtol=1e-13)
            self.assertLessEqual(tail, 1e-13)

    def test_centered_coefficients_recover_declared_stencil(self):
        spacing = .25
        drift, diffusion = self.model.centered_coefficients(spacing)
        np.testing.assert_allclose(diffusion/spacing**2-drift/(2*spacing), self.model.left)
        np.testing.assert_allclose(diffusion/spacing**2+drift/(2*spacing), self.model.right)

    def test_sg_roundtrip_recovers_fixed_diffusion_and_spatial_drift(self):
        drift = np.linspace(-.7, .7, 15)
        original = sg_generator(drift, .08, .125)
        compiled = compile_fields(hitting_field(original, .3), hitting_field(original, .3, (0., 1.)))
        recovered = recover_sg(compiled.model, .125, shared_diffusion=.08)
        np.testing.assert_allclose(recovered.drift, drift, atol=1e-12)
        np.testing.assert_allclose(recovered.diffusion, .08, atol=1e-13)
        self.assertTrue(recovered.shared_diffusion_compatible)

    def test_spatial_diffusion_is_not_admitted_to_fixed_diffusion_family(self):
        model = sg_generator(np.linspace(-.3, .3, 5), np.linspace(.05, .1, 5), .2)
        recovered = recover_sg(model, .2)
        self.assertFalse(recovered.shared_diffusion_compatible)
        self.assertTrue(recovered.lowering_scope.startswith("extended_generator"))
        with self.assertRaisesRegex(CompileRefused, "outside the declared"):
            recover_sg(model, .2, shared_diffusion=.08)

    def test_sg_equal_and_nearly_equal_rates_have_stable_limit(self):
        model = BirthDeath([2., 2.], [2., 2.+1e-12])
        recovered = recover_sg(model, .25)
        np.testing.assert_allclose(recovered.diffusion, [.125, .125], rtol=1e-12)
        np.testing.assert_allclose(recovered.drift, [0., .25*(model.right[1]-2.)], atol=0.)

    def test_finite_diffusion_mean_does_not_overflow_into_false_membership(self):
        model = BirthDeath([2e307, 3e307, 4e307], [2e307, 3e307, 4e307])
        recovered = recover_sg(model, 2.)
        self.assertTrue(np.isfinite(recovered.diffusion).all())
        self.assertFalse(recovered.shared_diffusion_compatible)
        self.assertTrue(np.isfinite(recovered.maximum_relative_diffusion_spread))
        with self.assertRaisesRegex(CompileRefused, "outside the declared"):
            recover_sg(model, 2., shared_diffusion=1.2e308)

    def test_reflecting_top_two_discounts_recover_rates_and_unseen_laws(self):
        right = self.model.right.copy()
        right[-1] = 0.
        original = BirthDeath(self.model.left, right, "reflecting_upper")
        result = compile_fields(hitting_field(original, .2), hitting_field(original, .9))
        self.assertEqual(result.model.topology, "reflecting_upper")
        np.testing.assert_allclose(result.model.left, original.left, rtol=1e-11)
        np.testing.assert_allclose(result.model.right, original.right, rtol=1e-11)
        for discount in (0., .03, 2.):
            np.testing.assert_allclose(hitting_field(result.model, discount).values,
                                       hitting_field(original, discount).values, atol=1e-13)
        reference, _ = finite_horizon_absorption(original, .7)
        candidate, _ = finite_horizon_absorption(result.model, .7)
        np.testing.assert_allclose(candidate, reference, atol=1e-13)
        np.testing.assert_array_equal(candidate[:, 1], 0.)
        np.testing.assert_allclose(hitting_field(original, 0.).values[:-1], 1., atol=1e-14)

    def test_reflecting_single_site_exact_law_and_cap_consistency(self):
        original = BirthDeath([2.], [0.], "reflecting_upper")
        first, second = hitting_field(original, .2), hitting_field(original, .9)
        result = compile_fields(first, second)
        np.testing.assert_allclose(result.model.left, [2.], rtol=1e-14)
        absorption, _ = finite_horizon_absorption(original, .4)
        np.testing.assert_allclose(absorption, [[-np.expm1(-.8), 0.]], atol=1e-13)
        incompatible = hitting_field(BirthDeath([3.], [0.], "reflecting_upper"), .9)
        with self.assertRaisesRegex(CompileRefused, "same reflecting-cap rate"):
            compile_fields(first, incompatible)

    def test_reflecting_sg_cap_requires_diffusion_and_recovers_signed_drifts(self):
        for last_drift in (-.7, 0., .7):
            drift = np.linspace(-.3, .3, 7)
            drift[-1] = last_drift
            original = sg_generator(drift, .08, .25, topology="reflecting_upper")
            result = compile_fields(hitting_field(original, .2), hitting_field(original, .9))
            recovered = recover_sg(result.model, .25, shared_diffusion=.08)
            np.testing.assert_allclose(recovered.drift, drift, atol=1e-11)
            np.testing.assert_allclose(recovered.diffusion, .08, atol=1e-12)
            with self.assertRaisesRegex(CompileRefused, "needs declared shared diffusion"):
                recover_sg(result.model, .25)

    def test_reflecting_topology_is_explicit_and_must_match(self):
        reflective = BirthDeath([2.], [0.], "reflecting_upper")
        with self.assertRaisesRegex(ValueError, "same boundary topology"):
            compile_fields(hitting_field(reflective, .2), hitting_field(BirthDeath([2.], [1.]), .9))
        with self.assertRaisesRegex(ValueError, "canonical payoff zero"):
            hitting_field(reflective, .2, (0., 1.))
        with self.assertRaises(ValueError):
            BirthDeath([2.], [1.], "reflecting_upper")
        with self.assertRaises(ValueError):
            BirthDeath([2., 2.], [0., 0.], "reflecting_upper")
        with self.assertRaisesRegex(CompileRefused, "clipped reflecting-cap"):
            reflective.centered_coefficients(.2)

    def test_declared_force_and_scalar_control_roundtrip(self):
        force = np.linspace(.2, .6, 7)
        before = force.copy()
        diffusion, reference, top, control = .08, .48, 1.3, 3.
        drift = reference-force-diffusion/top*control
        original = sg_generator(drift, diffusion, .2, topology="reflecting_upper")
        compiled = compile_fields(hitting_field(original, .2), hitting_field(original, .9))
        lowered = lower_to_shared_control(compiled.model, .2, diffusion=diffusion,
                                            force=force, reference=reference, top=top)
        self.assertAlmostEqual(lowered.control, control, delta=1e-10)
        self.assertLess(lowered.maximum_drift_residual, 1e-12)
        np.testing.assert_array_equal(force, before)
        self.assertEqual(len(lowered.geometry_sha256), 64)
        self.assertFalse(lowered.controls_per_state.flags.writeable)
        self.assertIn("one fixed context only", lowered.lowering_scope)

    def test_shared_diffusion_alone_does_not_pass_force_or_control_gate(self):
        force = np.linspace(.2, .6, 7)
        options = dict(diffusion=.08, force=force, reference=.48, top=1.3)
        drift = .48-force-.08/1.3*3.
        drift[2] += .03
        spatial = sg_generator(drift, .08, .2, topology="reflecting_upper")
        self.assertTrue(recover_sg(spatial, .2, shared_diffusion=.08).shared_diffusion_compatible)
        with self.assertRaisesRegex(CompileRefused, "cannot share the declared force"):
            lower_to_shared_control(spatial, .2, **options)
        excessive = sg_generator(.48-force-.08/1.3*35., .08, .2, topology="reflecting_upper")
        with self.assertRaisesRegex(CompileRefused, "outside the declared bounded family"):
            lower_to_shared_control(excessive, .2, **options)

    def test_invalid_inputs_are_refused(self):
        with self.assertRaises(ValueError):
            BirthDeath([0.], [1.])
        with self.assertRaises(ValueError):
            BirthDeath([1e308], [1e308])
        with self.assertRaises(ValueError):
            RiskProbe(.1, (1., 0.), [1., float("nan"), 0.])
        with self.assertRaises(ValueError):
            RiskProbe(.1, (1., 0.), [.9, .5, 0.])
        with self.assertRaises(ValueError):
            hitting_field(self.model, -.1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
