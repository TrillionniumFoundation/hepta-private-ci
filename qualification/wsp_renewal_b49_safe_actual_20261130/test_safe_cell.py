import unittest
import numpy as np
import safe_belief_cell as cell
import min_linf


def world(q=.2, s=.8, truth=-.6, n=1):
    h=np.zeros((n,49),dtype='<f8');h[:,-1]=1
    scores=np.tile(np.array([0,q,-1,-1,-s,s],dtype='<f8'),(n,1))
    terminal=np.tile(np.array([0,0,0,0,-truth,truth],dtype='<f8'),(n,1))
    return dict(hidden=h,scores=scores,masks=np.ones((n,6),dtype=bool),terminal=terminal,
                occupancy=np.ones(n,dtype='<f8'))


def build(w, flips):
    return cell.build_world(w['hidden'],np.zeros((4,49),dtype='<f8'),w['scores'],
        w['masks'],w['terminal'],np.asarray(flips,dtype=bool),{},lambda:None)


class Controls(unittest.TestCase):
    def test_first_occupied_target_exact_words_and_unoccupied_alias(self):
        w=world(n=3);w['occupancy'][1:]=0
        w['hidden'][2,0]=np.nextafter(0.,1.)
        record,masks=cell.choose_class([w],{},lambda:None)
        self.assertEqual(record['status'],'ONE_CLASS_SELECTED')
        self.assertEqual((record['target']['ordinal'],record['target']['node']),(0,0))
        self.assertEqual(record['target']['direction'],-1)
        self.assertEqual(masks[0].tolist(),[True,True,False])
        with self.assertRaises(RuntimeError):cell.choose_class([w],{'target_selections_attempted':1},lambda:None)
        w['occupancy'][:]=0
        self.assertEqual(cell.choose_class([w],{},lambda:None)[0]['status'],'KEEP_NO_OCCUPIED_WRONG_SUBMIT')

    def test_exact_alias_opposite_positive_payoff_abstains_before_lp(self):
        bad=world();protected=world(truth=.6)
        record,_=cell.choose_class([bad,protected],{},lambda:None)
        self.assertEqual(record['status'],'ABSTAIN_TARGET_PROXY_SIGN_ALIAS_CONFLICT')
        self.assertEqual(len(record['conflicts']),1)
        self.assertEqual(record['conflicts'][0]['ordinal'],1)

    def test_wrong_terminal_union_is_not_all_oracle_and_stop_can_stay(self):
        wrong=world(q=0)
        self.assertEqual(len(build(wrong,[False])[1]),0)
        a,b,ids=build(wrong,[True]);self.assertEqual(a[0,-1],-1);self.assertGreater(b[0],0)
        positive_q=world(q=.2)
        a,_,ids=build(positive_q,[False]);self.assertEqual(a[0,-1],1)
        self.assertEqual(ids[0]['kind'],'UNSELECTED_TERMINAL_OLD_SIDE')
        stop=world(q=0,s=0,truth=.6)
        a,b,ids=build(stop,[False]);self.assertEqual(a[0,-1],1);self.assertEqual(b[0],0)
        self.assertEqual(ids[0]['kind'],'STOP_NONNEGATIVE_PAYOFF')
        zero=world(q=0,s=0,truth=0)
        self.assertEqual(len(build(zero,[False])[1]),0)

    def test_continuation_ties_and_target_only_policy_gate(self):
        w=world(q=.2,s=.2)
        a,b,ids=build(w,[False]);self.assertEqual(len(b),2)
        self.assertEqual([v['kind'] for v in ids],['CONTINUE_LOWER','CONTINUE_UPPER'])
        self.assertEqual(len(build(world(q=1,s=1),[False])[1]),0)
        w=world(n=2);candidate=w['scores'].copy();candidate[0,4:]=[.8,-.8]
        mask=np.array([True,False])
        gate=cell.policy_gate(w['scores'],candidate,w['masks'],w['terminal'],mask)
        self.assertTrue(gate['passed'])
        candidate[0,4:]=[.2,-.2]
        self.assertFalse(cell.policy_gate(w['scores'],candidate,w['masks'],w['terminal'],mask)['passed'])
        candidate[0,4:]=[.8,-.8];candidate[1,1]=np.nextafter(candidate[1,1],np.inf)
        self.assertFalse(cell.policy_gate(w['scores'],candidate,w['masks'],w['terminal'],mask)['passed'])

    def test_one_real_49dim_linf_lp_and_complete_returned_vectors(self):
        a=np.zeros((2,49),dtype='<f8');a[0,0]=1;a[1,1]=-1
        p=np.zeros((4,49),dtype='<f8');work={};prefix={}
        answer,record,vectors=min_linf.propose(a,np.array([.25,.125]),p,work,lambda:None,prefix)
        self.assertTrue(record['success']);self.assertEqual(record['status'],0)
        self.assertTrue(record['only_expected_option_forwarding_warning'])
        self.assertAlmostEqual(vectors['LP_solution'][49],.25)
        self.assertGreaterEqual(answer[3,0],.25);self.assertLessEqual(answer[3,1],-.125)
        self.assertEqual(answer[:3].tobytes(),p[:3].tobytes())
        self.assertEqual(len(vectors['ineqlin_marginals']),100)
        self.assertIs(prefix['vectors'],vectors)
        self.assertFalse(record['exact_optimality_proved'])
        with self.assertRaises(RuntimeError):min_linf.propose(a,np.array([.25,.125]),p,work,lambda:None,{})

    def test_infeasible_lp_retained_and_no_ball_or_union_conclusion(self):
        a=np.zeros((2,49),dtype='<f8');a[0,0]=1;a[1,0]=-1
        prefix={};work={}
        answer,record,vectors=min_linf.propose(a,np.ones(2),np.zeros((4,49)),work,lambda:None,prefix)
        self.assertIsNone(answer);self.assertEqual(record['status'],2)
        self.assertFalse(record['candidate_constructed'])
        self.assertFalse(record['original_ball_constraint_in_LP'])
        self.assertEqual(work['numerical_LP_attempted'],1)
        self.assertEqual(work['numerical_LP_completed'],1)
        self.assertIs(prefix['report'],record)


if __name__=='__main__':unittest.main()
