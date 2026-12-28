"""Finite hand-derived certificate fixtures. No private data or solver calls."""
from fractions import Fraction as F
import struct
import unittest
import ray_exact as R
import projection_exact as P


def vector(values=None):
    values = values or {}
    return b''.join(struct.pack('<d',float(values.get(j,0))) for j in range(147))


def scores(t=F(1,4)):
    return b''.join(R.round_binary(x) for x in (F(0),F(0),F(0),F(0),t,-t))


H = tuple(F(0) for _ in range(48))+(F(1),)


def one_row():
    parent,target = vector({48:2}),vector()
    row=P.comparison_row(H,scores(),1,0,R.words64(parent,147),R.words64(target,147),'fixture',0)
    return parent,target,row


class ProjectionCertificateTests(unittest.TestCase):
    def test_half_parent_terminal_gap_and_logical_bias_coordinate(self):
        parent,target=vector({48:F(1,2)}),vector()
        row=P.comparison_row(H,scores(),1,4,R.words64(parent,147),R.words64(target,147),'t',0)
        self.assertEqual(row['coefficients'],((48,F(1)),))
        self.assertEqual((row['b'],row['alpha'],row['beta'],row['half_rhs']),
                         (F(1,4),F(1,4),F(-1,2),F(3,8)))

    def test_strict_parent_tie_refused_but_first_legal_zero_margin_allowed(self):
        z=R.words64(vector(),147)
        with self.assertRaises(ValueError): P.comparison_row(H,scores(),1,0,z,z,'strict',0)
        row=P.comparison_row(H,scores(),0,1,z,z,'first',0)
        self.assertEqual(row['alpha'],0)
        self.assertFalse(row['strict'])

    def test_original_legal_mask_and_constraint_ordinal_mapping(self):
        p,q,_=one_row()
        record=('teacher','0',H,scores(),scores(),1,[True,True,True,False,False,False])
        rows=P.compile_rows([record],p,q)
        self.assertEqual([(x['ordinal'],x['desired'],x['other'],x['strict']) for x in rows],
                         [(0,1,0,True),(1,1,2,False)])
        self.assertEqual(P.original_ray_record(rows[0])['witness'],
                         dict(source='teacher:0',desired=1,other=0))

    def test_only_exact_constant_rows_are_removed_from_numeric_problem(self):
        p,q,row=one_row();z=R.words64(p,147);t=R.words64(q,147)
        const=P.comparison_row(H,scores(),4,5,z,t,'constant',1)
        data=P.numerical_problem_words([row,const],p,q)
        self.assertEqual(data['numerical_row_ordinals'],[0])
        self.assertEqual(data['exact_constant_row_ordinals'],[1])
        self.assertEqual(len(data['matrix']),147*8)
        with self.assertRaises(ValueError): P.comparison_row(H,scores(),5,4,z,t,'bad',0)

    def test_directed_RHS_rounding_including_subnormal_and_signed_zero(self):
        for x in (F(0),F(1,3),F(-1,3),F(1,2**1075),F(-1,2**1075)):
            self.assertGreaterEqual(R.finite_word(P.ceil_binary64(x)),x)
        self.assertEqual(R.finite_word(P.ceil_binary64(F(1,2**1075))),F(1,2**1074))
        self.assertEqual(R.finite_word(P.ceil_binary64(F(-1,2**1075))),0)

    def test_exact_KKT_allows_linearly_dependent_active_rows(self):
        p,q,row=one_row();duplicate=dict(row,ordinal=1,source='redundant')
        cert=P.primal_dual_certificate([row,duplicate],vector({48:1}),p,q,struct.pack('<dd',.5,.5))
        self.assertTrue(cert['exact_KKT_optimum'])
        self.assertEqual(cert['primal_objective'],'1/2')
        self.assertEqual(cert['dual_objective'],'1/2')
        self.assertEqual(cert['certified_gap'],'0')

    def test_feasible_nonoptimal_point_gets_exact_gap_not_optimal_label(self):
        p,q,row=one_row()
        cert=P.primal_dual_certificate([row],vector({48:F(3,2)}),p,q,struct.pack('<d',1))
        self.assertTrue(cert['exact_primal_feasible'])
        self.assertFalse(cert['exact_KKT_optimum'])
        self.assertEqual(cert['certified_gap'],'5/8')
        self.assertEqual(cert['stationarity_squared'],'1/4')
        self.assertEqual(cert['complementarity_sum'],'1/2')

    def test_infeasible_numeric_success_would_not_receive_a_certified_gap(self):
        p,q,row=one_row()
        cert=P.primal_dual_certificate([row],vector({48:F(1,2)}),p,q,struct.pack('<d',1))
        self.assertFalse(cert['exact_primal_feasible'])
        self.assertEqual(cert['violated_half_margin_ordinals'],[0])
        self.assertIsNone(cert['certified_gap'])
        self.assertFalse(cert['exact_KKT_optimum'])

    def test_negative_dual_clamp_is_explicit_and_row_map_cannot_duplicate(self):
        raw,record=P.expand_nonnegative_dual(struct.pack('<dd',-3,2),[0,2],3)
        self.assertEqual(R.words64(raw,3),(F(0),F(0),F(2)))
        self.assertEqual(record['negative_finite_multipliers_zeroed'],[0])
        with self.assertRaises(ValueError): P.expand_nonnegative_dual(struct.pack('<dd',1,1),[0,0],3)

    def test_single_storage_sum_RN64_preserves_unchanged_negative_zero(self):
        parent=bytearray(vector({1:1}));parent[:8]=(1<<63).to_bytes(8,'little')
        raw,record=P.one_stored_candidate(bytes(parent),vector({1:F(1,2**53)}))
        self.assertEqual(raw[:8],parent[:8])
        self.assertEqual(raw[8:16],struct.pack('<d',1))
        self.assertEqual(F(record['error'][1]),F(-1,2**53))
        self.assertEqual(record['checkpoint_candidates'],1)
        self.assertFalse(record['feasibility_repair'])

    def test_full196_budget_keeps_fixed_B_cost_at_original_parent_center(self):
        p,q,row=one_row();x=vector({48:1})
        cert=P.primal_dual_certificate([row],x,p,q,struct.pack('<d',1))
        parent=R.replace_q147(bytes(196*8),p)
        fixed=bytearray(parent);fixed[195*8:196*8]=struct.pack('<d',1)
        body,gates=P.acceptance(cert,p,q,x,parent,bytes(fixed),p,(F(3,2),F(3)),F(0),F(0))
        self.assertEqual(gates['stored_joint_norm2'],'2')
        self.assertFalse(gates['exact_original_full196_radius_pass'])
        self.assertFalse(gates['eligible_for_separate_machine_review'])
        self.assertEqual(body[195*8:196*8],fixed[195*8:196*8])

    def test_dual_nonfinite_and_gap_tolerance_cannot_be_silently_accepted(self):
        with self.assertRaises(ValueError): P.expand_nonnegative_dual(struct.pack('<d',float('nan')),[0],1)
        p,q,row=one_row();x=vector({48:F(3,2)})
        cert=P.primal_dual_certificate([row],x,p,q,struct.pack('<d',1))
        body=R.replace_q147(bytes(196*8),p)
        _,gates=P.acceptance(cert,p,q,x,body,body,p,(F(4),F(4)),F(1,16),F(0))
        self.assertFalse(gates['gap_tolerance_pass'])
        self.assertFalse(gates['eligible_for_separate_machine_review'])


if __name__ == '__main__':
    raise RuntimeError('Use the separately frozen bounded qualification entry')
