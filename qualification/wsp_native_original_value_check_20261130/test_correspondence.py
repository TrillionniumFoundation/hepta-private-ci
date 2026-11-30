"""New interface controls for exact state identity and ordered edge provenance."""
import copy
import unittest
from run import correspondence, encode


def fixture():
    states=[dict(tick=0,charges=0.0),dict(tick=1,charges=0.125)]
    graph=dict(states=states,keys=[encode(s).decode() for s in states],
        masks=[[True,True,False,False,True,True],[True,False,False,False,True,True]],
        terminal=[[0.0,0.0,0.0,0.0,0.5,-0.5],[0.0,0.0,0.0,0.0,0.75,-0.75]],
        edges=[[[[1.0,1,0.125],[0.0,1,0.125]],[],[]],[[],[],[]]])
    nodes=[dict(state=states[1],legal=graph['masks'][1],terminal_payoffs=[0.0,0.75,-0.75],continuations=[]),
        dict(state=states[0],legal=graph['masks'][0],terminal_payoffs=[0.0,0.5,-0.5],
        continuations=[dict(action=1,outcomes=[dict(probability=1.0,target=0,fee=0.125)])])]
    return graph,dict(nodes=nodes)


class Correspondence(unittest.TestCase):
    def test_permutation_and_zero_edge_omission(self):
        graph,native=fixture(); mapping,result=correspondence(graph,native)
        self.assertEqual(mapping,[1,0]);self.assertTrue(result['all_ordered_positive_edge_words_equal'])

    def test_equal_shape_wrong_probability_is_not_graph_parity(self):
        graph,native=fixture(); native['nodes'][1]['continuations'][0]['outcomes'][0]['probability']=0.9999999999999999
        mapping,result=correspondence(graph,native)
        self.assertEqual(mapping,[1,0]);self.assertFalse(result['all_ordered_positive_edge_words_equal'])

    def test_changed_terminal_does_not_rebind_original_quality(self):
        graph,native=fixture();native['nodes'][0]['terminal_payoffs'][1]=0.7500000000000001
        _,result=correspondence(graph,native);self.assertFalse(result['all_terminal_words_equal'])

    def test_no_nearest_float_state_fallback(self):
        graph,native=fixture();native=copy.deepcopy(native);native['nodes'][0]['state']['charges']=0.12500000000000003
        mapping,result=correspondence(graph,native)
        self.assertIsNone(mapping);self.assertFalse(result['exact_state_correspondence'])


if __name__=='__main__':
    unittest.main()
