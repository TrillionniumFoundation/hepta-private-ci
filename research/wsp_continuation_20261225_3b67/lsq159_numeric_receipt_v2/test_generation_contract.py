"""Small source-contract fixtures only. No native call or numerical solve."""
import copy
import json
import unittest

import fixture_generation as fx


def set_generation(case, value):
    case['contract']['lease']['generation'] = value
    for entry in case['reader'].items.values():
        if entry[2] == 'invocation-buffer':
            entry[3]['generation'] = value
    fx.revise_done(case, lambda obj: obj['result'].update(generation=value))


class GenerationContractTests(unittest.TestCase):
    def check(self, name, case, status, reason):
        original_intent, original_done = case['intent_raw'], case['done_raw']
        result = fx.review(name, case)
        self.assertEqual(result['status'], status)
        self.assertEqual(result.get('reason'), reason)
        self.assertEqual(case['intent_raw'], original_intent)
        self.assertEqual(case['done_raw'], original_done)
        self.assertIsNone(result['decision'])
        self.assertIsNone(result['adoption_authority'])
        self.assertIs(result['quality_evaluated'], False)
        self.assertIs(result['production_eligible'], False)
        self.assertNotIn('SPD_certificate', result)
        self.assertEqual(result['new_native_invocations'], 0)
        self.assertEqual(result['new_model_calls'], 0)
        self.assertEqual(result['TEST_reads'], 0)
        return result

    def test_01_positive_canonical_endpoints(self):
        for value in ('1', '18446744073709551615'):
            with self.subTest(value=value):
                case = fx.build(status=7)
                set_generation(case, value)
                result = self.check('canonical_' + value, case, 'NUMERIC_REFUSED',
                                    'COMPLETED_KERNEL_REFUSAL')
                self.assertIs(result['recorded_artifacts_after_equal'], True)
                self.assertIs(result['output_unchanged_on_completed_refusal'], True)
                self.assertEqual(result['record_binding']['lease']['generation'], value)

    def test_02_contract_generation_rejections(self):
        values = (0, 1, True, 1.0, -1, '0', '01', '+1', '-1', ' 1',
                  '18446744073709551616', '\u0661')
        for index, value in enumerate(values):
            with self.subTest(index=index):
                case = fx.build(status=7)
                case['contract']['lease']['generation'] = value
                self.check('contract_generation_' + str(index), case,
                           'NOT_EVALUATED', 'LEASE_DOMAIN')
                self.assertEqual(case['reader'].calls, [])

    def test_03_returned_generation_rejections(self):
        for index, value in enumerate((1, True, 1.0, '2')):
            with self.subTest(index=index):
                case = fx.build(status=7)
                fx.revise_done(case, lambda obj: obj['result'].update(generation=value))
                self.check('returned_generation_' + str(index), case,
                           'NOT_EVALUATED', 'NATIVE_LEASE_IDENTITY')
                self.assertEqual(case['reader'].calls, [])

    def test_04_buffer_generation_is_not_normalized(self):
        for index, value in enumerate((1, '2')):
            with self.subTest(index=index):
                case = fx.build(status=7)
                case['reader'].items['fixture.buffer.0'][3]['generation'] = value
                self.check('buffer_generation_' + str(index), case,
                           'NOT_EVALUATED', 'CAPTURED_BUFFER_PROVENANCE')

    def test_05_wrong_lease_identity(self):
        case = fx.build(status=7)
        case['contract']['lease']['id'] = 'fixture.different-lease'
        self.check('wrong_lease_identity', case, 'NOT_EVALUATED',
                   'CAPTURED_BUFFER_PROVENANCE')

    def test_06_wrong_returned_artifact(self):
        case = fx.build(status=7)
        artifact = copy.deepcopy(json.loads(case['done_raw'])['result']['artifact'])
        artifact['id'] = 'fixture.different-artifact'
        fx.revise_done(case, lambda obj: obj['result'].update(artifact=artifact))
        self.check('wrong_returned_artifact', case, 'NOT_EVALUATED',
                   'NATIVE_LEASE_IDENTITY')


if __name__ == '__main__':
    unittest.main()
