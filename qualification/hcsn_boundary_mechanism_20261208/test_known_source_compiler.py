"""Conditional inversion, source omission, units, and numerical refusal checks."""
from dataclasses import replace
import unittest

import numpy as np

from generator_compiler import BirthDeath, CompileRefused
from known_source_compiler import KnownSourceProbe, compile_known_sources, forward_probe


class KnownSourceCompilerTests(unittest.TestCase):
    def setUp(self):
        self.model=BirthDeath([.8,1.1,.7,1.4],[1.2,.9,1.3,.8])
        self.first=forward_probe(self.model,.2,[.3,.6,.2,.4],(.2,-.1),field_unit='currency')
        self.second=forward_probe(self.model,.7,[-.2,.1,.4,-.3],(-.1,.4),field_unit='signal')

    def test_signed_sources_and_boundaries_recover_model(self):
        result=compile_known_sources(self.first,self.second)
        np.testing.assert_allclose(result.model.left,self.model.left,rtol=1e-12)
        np.testing.assert_allclose(result.model.right,self.model.right,rtol=1e-12)
        self.assertLess(result.forward_field_scaled_max_abs,1e-13)
        self.assertFalse(result.model.left.flags.writeable)

    def test_reflecting_top_is_one_rate_and_uses_both_equations(self):
        model=BirthDeath([.8,1.1,.7,1.4],[1.2,.9,1.3,0.],'reflecting_upper')
        a=forward_probe(model,.2,[.3,.6,.2,.4],(.2,0.))
        b=forward_probe(model,.7,[-.2,.1,.4,-.3],(-.1,0.))
        result=compile_known_sources(a,b)
        np.testing.assert_allclose(result.model.left,model.left,rtol=1e-12)
        np.testing.assert_allclose(result.model.right,model.right,rtol=1e-12)
        changed=b.source.copy(); changed[-1]+=.1
        with self.assertRaises(CompileRefused):
            compile_known_sources(a,replace(b,source=changed))
        # The unreachable sentinel column cannot inflate the cap residual
        # budget. A large common field offset is not a physical second rate.
        offset=KnownSourceProbe(0.,(1e12,0.),[1e12,1e12-1,0.],[-1.],
                                topology='reflecting_upper')
        with self.assertRaisesRegex(CompileRefused,'both known-source equations'):
            compile_known_sources(offset,replace(offset,source=[-1.001]),field_tolerance=.01)

    def test_zero_discount_known_sources_can_identify_time(self):
        a=forward_probe(self.model,0.,[1.,.2,-.4,.3],(.2,0.))
        b=forward_probe(self.model,0.,[-.2,.7,.1,-.5],(-.1,.4))
        result=compile_known_sources(a,b)
        np.testing.assert_allclose(result.model.left,self.model.left,rtol=1e-12)
        np.testing.assert_allclose(result.model.right,self.model.right,rtol=1e-12)

    def test_zero_discount_without_sources_is_unidentified(self):
        a=forward_probe(self.model,0.,np.zeros(4),(1.,0.))
        b=forward_probe(self.model,0.,np.zeros(4),(0.,1.))
        with self.assertRaises(CompileRefused):
            compile_known_sources(a,b)

    def test_omitting_known_source_can_compile_a_wrong_clock(self):
        model=BirthDeath([2.],[3.])
        a=forward_probe(model,.5,[-.2],(1.,0.))
        b=forward_probe(model,.5,[-.3],(0.,1.))
        correct=compile_known_sources(a,b)
        wrong=compile_known_sources(replace(a,source=np.zeros(1)),replace(b,source=np.zeros(1)))
        np.testing.assert_allclose(correct.model.left,[2.],rtol=1e-13)
        np.testing.assert_allclose(wrong.model.left,[.9],rtol=1e-13)
        np.testing.assert_allclose(wrong.model.right,[1.35],rtol=1e-13)

    def test_declared_field_rescaling_preserves_rates(self):
        factor=1e8
        changed=replace(self.first,values=self.first.values*factor,source=self.first.source*factor,
                        boundary=tuple(x*factor for x in self.first.boundary),field_scale=factor,
                        field_unit='microcurrency')
        result=compile_known_sources(changed,self.second)
        np.testing.assert_allclose(result.model.left,self.model.left,rtol=2e-12)
        np.testing.assert_allclose(result.model.right,self.model.right,rtol=2e-12)

    def test_time_unit_mismatch_requires_explicit_conversion(self):
        with self.assertRaisesRegex(ValueError,'time unit'):
            compile_known_sources(self.first,replace(self.second,time_unit='millisecond'))
        probes=[replace(p,discount=p.discount/1000,source=p.source/1000,time_unit='millisecond')
                for p in (self.first,self.second)]
        result=compile_known_sources(*probes)
        np.testing.assert_allclose(result.model.left,self.model.left/1000,rtol=2e-12)

    def test_degenerate_fields_are_refused(self):
        with self.assertRaises(CompileRefused):
            compile_known_sources(self.first,self.first)

    def test_negative_rates_are_refused(self):
        a=KnownSourceProbe(.3,(1.,0.),[1.,.8,0.],[0.])
        b=KnownSourceProbe(.3,(0.,1.),[0.,.8,1.],[0.])
        with self.assertRaisesRegex(CompileRefused,'inadmissible'):
            compile_known_sources(a,b)

    def test_source_and_field_dimensions_and_nonfinite_inputs(self):
        for source in ([1.],[1.,2.,3.,float('nan')]):
            with self.assertRaises(ValueError):
                replace(self.first,source=source)
        with self.assertRaises(ValueError):
            replace(self.first,discount=float('inf'))
        with self.assertRaises(ValueError):
            replace(self.first,field_scale=0.)
        with self.assertRaises(CompileRefused):
            compile_known_sources(replace(self.first,field_scale=1e-320),self.second)

    def test_rate_and_condition_budgets_are_enforced(self):
        with self.assertRaises(CompileRefused):
            compile_known_sources(self.first,self.second,maximum_rate=.1)
        with self.assertRaises(CompileRefused):
            compile_known_sources(self.first,self.second,max_condition=1.)

    def test_unseen_source_resolvent_is_reproduced(self):
        result=compile_known_sources(self.first,self.second)
        expected=forward_probe(self.model,.43,[.9,-.2,.1,.8],(.3,-.5))
        observed=forward_probe(result.model,.43,expected.source,expected.boundary)
        np.testing.assert_allclose(observed.values,expected.values,atol=1e-13)


if __name__=='__main__':
    unittest.main(verbosity=2)
