"""Prepared hand fixtures only. No NumPy, actual state or checkpoint is used.

Eight methods, 35 counted top-level calls: 15 returns and 20 refusals. The one
four-word reference fixture contains four RN additions; it is not a BLAS test.
"""
from collections import Counter
import copy
import struct
import unittest
import actor_check
import selection_contract as c

COUNTS = Counter()
REFERENCE_COUNTS = Counter()
SIGN = 1 << 63
ONE = 0x3ff0000000000000
HALF = 0x3fe0000000000000


def call(function, *args):
    COUNTS['top_level_attempts'] += 1
    result = function(*args)
    COUNTS['returns'] += 1
    return result


class HandContract(unittest.TestCase):
    def refuse(self, function, *args):
        COUNTS['top_level_attempts'] += 1
        with self.assertRaises(ValueError):
            function(*args)
        COUNTS['expected_refusals'] += 1

    def row(self, old=1, terminal=4, threshold=5):
        return {'parent_action':old, 'terminal_action':terminal, 'threshold_word':threshold,
                'legal':[0,1,4,5], 'whole_domain_rank_lock':
                    {'whole_domain_continuation_order_proved':True}}

    def test_01_words_extents_finiteness_and_negative_zero(self):
        self.assertEqual(call(c.words, bytes(8), 1), (0,))
        self.refuse(c.words, bytes(7), 1)
        self.refuse(c.words, bytes(8), True)
        self.refuse(c.words, bytearray(8), 1)
        self.refuse(c.words, (0x7ff0000000000000).to_bytes(8,'little'), 1)
        self.refuse(c.words, (0x7ff8000000000000).to_bytes(8,'little'), 1)
        self.assertEqual(call(c.words, SIGN.to_bytes(8,'little'), 1), (SIGN,))

    def test_02_low_index_ties_and_complete_mask(self):
        self.assertEqual(call(c.exact_argmax, (0,ONE,ONE,0,0,0), (1,2)), 1)
        self.assertEqual(call(c.exact_argmax, (0,SIGN,0,0,0,0), (0,1)), 0)
        self.assertEqual(call(c.exact_argmax, (ONE,0,0,0,0,0), (2,)), 2)
        self.refuse(c.exact_argmax, (0,ONE,ONE,0,0,0), (2,1))
        self.refuse(c.exact_argmax, (0,ONE,ONE,0,0,0), (True,))

    def test_03_event_word_boundary(self):
        self.assertEqual(call(c.event_action, self.row(), 4), 1)
        self.assertEqual(call(c.event_action, self.row(), 5), 4)
        self.assertEqual(call(c.event_action, self.row(), 6), 4)

    def test_04_old_terminal_and_unproved_refusals(self):
        self.assertEqual(call(c.event_action, self.row(0,0,0), 0), 0)
        self.assertEqual(call(c.event_action, self.row(4,4,0), ONE), 4)
        self.refuse(c.event_action, self.row(4,4,1), ONE)
        bad=self.row();bad['whole_domain_rank_lock']['whole_domain_continuation_order_proved']=False
        self.refuse(c.event_action, bad, ONE)
        self.refuse(c.event_action, self.row(), True)

    def test_05_four_exact_RN_words(self):
        before=struct.pack('<4Q',ONE,SIGN,1,ONE|SIGN)
        biases=(HALF,SIGN,1,HALF)
        expected=struct.pack('<4Q',0x3ff8000000000000,SIGN,2,HALF|SIGN)
        self.assertEqual(call(c.reference_candidate,before,biases,REFERENCE_COUNTS),expected)

    def test_06_unbound_or_changed_selected_buffer_refused(self):
        raw=bytes(32);identity=c.pin(raw)
        self.assertEqual(call(c.selected_buffer,raw,identity),(0,0,0,0))
        self.refuse(c.selected_buffer,raw,None)
        short=bytes(31);self.refuse(c.selected_buffer,short,c.pin(short))
        changed=bytes(24)+SIGN.to_bytes(8,'little')
        self.refuse(c.selected_buffer,changed,identity)

    def test_07_prediction_schema_and_raw_word_extraction(self):
        p={'q':[0.,1.,2.,3.,.5,-.5], 'belief':.25, 'logit':-0.,
           'mass':[0.]*33, 'bank':[0.]*9}
        # Fabricated wire vectors, not an Actor, normalized model or quality case.
        got=call(actor_check.prediction_bytes,p)
        self.assertEqual(got['out4'],struct.pack('<4d',1.,2.,3.,-0.))
        bad=copy.deepcopy(p);bad['mass'].pop()
        self.refuse(actor_check.prediction_bytes,bad)
        bad=copy.deepcopy(p);bad['q'][0]=-0.
        self.refuse(actor_check.prediction_bytes,bad)
        bad=copy.deepcopy(p);bad['bank'][0]=float('inf')
        self.refuse(actor_check.prediction_bytes,bad)

    def test_08_json_and_exact_fraction_types(self):
        self.assertEqual(call(c.document,b'{"a":1}'),{'a':1})
        self.refuse(c.document,b'{"a":1,"a":2}')
        self.refuse(c.document,b'{"a":NaN}')
        self.assertEqual(call(c.rational,{'numerator':'1','denominator':'2'}),c.F(1,2))
        self.refuse(c.rational,{'numerator':'2','denominator':'4'})
        self.refuse(c.rational,{'numerator':True,'denominator':'1'})


def run_prepared_suite():
    """Only an independently authorized synthetic launcher may call this."""
    if COUNTS or REFERENCE_COUNTS:
        raise ValueError('ONE_SYNTHETIC_SUITE_PER_PROCESS')
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(HandContract)
    result=unittest.TestResult()
    suite.run(result)
    return {'methods':result.testsRun,
            'failures':[{'test':str(t),'traceback':text} for t,text in result.failures],
            'errors':[{'test':str(t),'traceback':text} for t,text in result.errors],
            'counts':dict(COUNTS),'reference_counts':dict(REFERENCE_COUNTS),
            'expected_counts':{'top_level_attempts':35,'returns':15,'expected_refusals':20},
            'expected_reference_counts':{'candidate_score_reference_RN_attempts':4,
                                         'candidate_score_reference_RN_returns':4},
            'actual_Actor_or_NumPy_calls':0,'actual_TRAIN_or_TEST_reads':0,
            'does_not_qualify_the_original_BLAS_or_full_Actor':True}
