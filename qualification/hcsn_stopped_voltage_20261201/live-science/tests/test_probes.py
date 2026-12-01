import json
import math
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import probes


class Probes(unittest.TestCase):
    def test_public_schema_and_reproducibility(self):
        for name in probes.catalog():
            a=probes.run_probe(name,seed=21)
            json.dumps(a,allow_nan=False)
            self.assertEqual(a,probes.run_probe(name,seed=21))
            self.assertEqual({'kind','params','seed','metrics','checks','comparison','units','scope'},set(a))
        cat=probes.catalog();cat.clear();self.assertEqual(len(probes.catalog()),6)

    def test_reject_unbounded_or_nonfinite_input(self):
        for kind,par,seed in [('unknown',{},1),('moving_wall',{'paths':True},0),('two_price',{'margin':math.nan},1),('photo_retrieval',{'direction':'filename'},1),('photo_retrieval',{'direction':'it','path':'/tmp'},1),('protected_edit',{'angle_deg':1e-40},1),('refractory_reset',{},-1),('two_censor',{'rate':0},1)]:
            with self.assertRaises(ValueError):probes.run_probe(kind,par,seed)

    def test_split_semigroup_and_boundary_derivative(self):
        a=probes.run_probe('moving_wall',{'jump':0,'sigma_first':.24,'sigma_second':.24,'paths':512},4)
        true=probes._hit(.24,1,.03,.24)
        self.assertLess(abs(a['metrics']['hit_probability']-true),2e-7)
        for jump in (-.18,.18):
            r=probes.run_probe('moving_wall',{'jump':jump,'paths':1500},88)
            self.assertLess(r['checks']['derivative_fd_abs'],2e-7)
            self.assertLess(r['checks']['first_stage_mass_abs'],2e-8)

    def test_refractory_dynamic_state(self):
        r=probes.run_probe('refractory_reset',{'paths':4000},182)
        self.assertGreater(r['metrics']['active_expected_count'],r['metrics']['refractory_expected_count'])
        self.assertGreater(r['metrics']['irreducible_group_mean_mse'],0)
        self.assertTrue(r['checks']['both_mc_in_5se'])
        # Reflection symmetry when drift zero: exact finite-horizon first passage and no count if refractory beyond horizon.
        self.assertAlmostEqual(probes._hit(.1,.7,0,.23),math.erfc(.1/(.23*math.sqrt(1.4))),places=14)
        z=probes.run_probe('refractory_reset',{'horizon':.3,'refractory':.3,'remaining_fraction':1.,'paths':512},5)
        self.assertEqual(z['metrics']['refractory_expected_count'],0)

    def test_two_censor_algebra_and_close_rate(self):
        for u in (.35,.75,1.5):
            for v in (.2,.8,1.6):
                for r in (.15,.5,.9):
                    for ratio in (1.001,2.,8.):
                        pp=[probes._clock_probability(u,v,rv) for rv in (r,r*ratio)]
                        result=probes._invert(*pp,r,r*ratio)
                        self.assertTrue(all(abs(a-b)<1e-8 for a,b in zip((u,v),result)))
        close=probes.run_probe('two_censor',{'ratio':1.001,'trials_per_clock':300,'repeats':100},20)
        self.assertGreater(close['metrics']['requested_design']['invalid_replicates'],close['metrics']['control_design']['invalid_replicates'])

    def test_protected_exact_alias_and_gain(self):
        exact=probes.run_probe('protected_edit',{'angle_deg':0.},1)
        self.assertAlmostEqual(exact['metrics']['target_residual_l2'],.26/math.sqrt(2))
        small=probes.run_probe('protected_edit',{'angle_deg':.2},1)
        open_=probes.run_probe('protected_edit',{'angle_deg':45.},1)
        self.assertGreater(small['metrics']['protected_weight_norm'],50*open_['metrics']['protected_weight_norm'])
        self.assertEqual(small['metrics']['protected_drift'],0)

    def test_two_price_independent_baseline(self):
        z=probes.run_probe('two_price',{'premium':.01,'equity_move':.001,'loss_move':0.},7)
        # Boundary correct to 1e-7 relative under the original rounded Table-I contract.
        self.assertAlmostEqual(z['metrics']['old_boundary'],67.44151539060366,places=9)
        self.assertLess(z['checks']['equity_closed_form_slope_abs'],1e-7)
        self.assertLess(z['metrics']['two_input_residual_l2'],1e-7)
        self.assertGreater(z['metrics']['one_margin_search_residual_l2'],1e-5)

    def test_flickr_aggregate_from_archived_receipt(self):
        r=probes.run_probe('photo_retrieval',{'draws':200},1)
        self.assertAlmostEqual(r['metrics']['full_r10_percent'],4.255555555555556,places=12)
        self.assertAlmostEqual(r['metrics']['paired_difference_percentage_points'],.095555555555556,places=12)
        self.assertEqual(r['metrics']['photos'],1000)

    def test_parameter_extremes_emit_finite_json(self):
        for kind,meta in probes.catalog().items():
            for which in ('min','max'):
                params={k:(v[which] if which in v else v['choices'][0 if which=='min' else -1]) for k,v in meta['params'].items()}
                z=probes.run_probe(kind,params,4);json.dumps(z,allow_nan=False)


if __name__=='__main__':unittest.main()
