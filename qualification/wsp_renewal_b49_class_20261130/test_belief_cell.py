import sys
import unittest
from pathlib import Path
from fractions import Fraction
import numpy as np
import belief_cell as cell
sys.path.insert(0, str(Path(__file__).parent/'reference'))
import active_projection


def fixture(q=.2, s=.8, truth=.6):
    h=np.zeros((1,49),dtype='<f8');h[0,-1]=1
    parent=np.zeros((4,49),dtype='<f8')
    scores=np.array([[0,q,-1,-1,-s,s]],dtype='<f8')
    terminal=np.array([[0,0,0,0,-truth,truth]],dtype='<f8')
    return h,parent,scores,np.ones((1,6),dtype=bool),terminal


class Controls(unittest.TestCase):
    def test_continue_closed_tie_has_two_interior_rows(self):
        h,p,s,m,t=fixture(s=.2)
        a,b,ids=cell.build_world(h,p,s,m,t,{},lambda:None)
        self.assertEqual(a.shape,(2,49));self.assertTrue(np.all(b<0))
        self.assertEqual([r['kind'] for r in ids],['CONTINUE_LOWER','CONTINUE_UPPER'])
        self.assertTrue(np.array_equal(a[0],-a[1]))

    def test_continuation_one_automatic(self):
        args=fixture(q=1,s=1)
        a,b,_=cell.build_world(*args,{},lambda:None)
        self.assertEqual(a.shape,(0,49));self.assertEqual(len(b),0)

    def test_correct_terminal_direction_and_strict_margin(self):
        args=fixture(truth=-.6)
        a,b,ids=cell.build_world(*args,{},lambda:None)
        self.assertEqual(a[0,-1],-1);self.assertGreater(b[0],cell.threshold(.2,{}))
        self.assertEqual(ids[0]['kind'],'CORRECT_TERMINAL')

    def test_zero_truth_stop_is_unconstrained(self):
        args=fixture(q=0,s=0,truth=0)
        a,b,_=cell.build_world(*args,{},lambda:None)
        self.assertEqual(len(b),0)

    def test_zero_truth_positive_q_preserves_old_side(self):
        args=fixture(q=.2,s=-.8,truth=0)
        a,b,_=cell.build_world(*args,{},lambda:None)
        self.assertEqual(a[0,-1],-1);self.assertGreater(b[0],0)

    def test_original_stop_may_become_correct_submit(self):
        _,_,old,m,t=fixture(q=0,s=0,truth=.6)
        new=old.copy();new[0,4:]=[-.5,.5]
        gate=cell.policy_gate(old,new,m,t)
        self.assertTrue(gate['passed']);self.assertEqual(gate['original_STOP_actions_changed'],1)

    def test_terminal_tie_with_q_rejected(self):
        _,_,old,m,t=fixture()
        new=old.copy();new[0,4:]=[-.2,.2]
        self.assertFalse(cell.policy_gate(old,new,m,t)['passed'])

    def test_protected_score_word_change_rejected(self):
        _,_,old,m,t=fixture()
        new=old.copy();new[0,1]=np.nextafter(new[0,1],np.inf)
        self.assertFalse(cell.policy_gate(old,new,m,t)['passed'])

    def test_original_solver_actual_49dim_interface_once(self):
        h,p,_,_,_=fixture()
        out,record=cell.propose(h,np.array([.25]),p,active_projection,{},lambda:None)
        self.assertEqual(out[3,-1],.25);self.assertEqual(record['multipliers'][0],.25)
        self.assertFalse(record['exact_minimum_norm_proved'])
        work={'proposal_calls_attempted':1}
        with self.assertRaises(RuntimeError):cell.propose(h,np.array([.25]),p,active_projection,work,lambda:None)

    def test_round_up_and_value_word_gate(self):
        x=Fraction(1,10);self.assertGreaterEqual(Fraction(cell.ceil_f64(x)),x)
        d={'values':np.array([.1,.2]),'occupancy':np.array([1.,.5])}
        e={'values':np.array([.2,.3]),'occupancy':d['occupancy'].copy()}
        r={'expected_expense':.03}
        self.assertTrue(cell.value_gate(d,e,r,r)['passed'])
        e['values'][0]=.09
        self.assertFalse(cell.value_gate(d,e,r,r)['passed'])

    def test_original_solver_abstention_retains_work(self):
        h,p,_,_,_=fixture();a=np.concatenate((h,-h));work={}
        with self.assertRaises(active_projection.SolverAbstained):
            cell.propose(a,np.array([1.,1.]),p,active_projection,work,lambda:None)
        self.assertEqual(work['numerical_solver_calls_attempted'],1)
        self.assertNotIn('numerical_solver_calls_completed',work)
        self.assertIn('active_solver_refusal',work['solver_work'])


if __name__=='__main__':unittest.main()
