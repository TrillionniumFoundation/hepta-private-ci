"""Check a frozen pair of actual local sessions. Standard library, no hosted services."""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest

HERE=Path(__file__).resolve().parent
tool=runpy.run_path(str(HERE/'verify108.py'))
read=tool['read']
audit=tool['audit']


class Sources(unittest.TestCase):
    def setUp(self):
        self.ref=read('references108.json')
        self.history=read('initial108.json')
        self.meta=read('source108.json')
        self.pre=read('precheck108.json')

    def check_all(self):
        return tool['precheck'](self.meta,self.ref,self.history,self.pre)

    def test_exact_binding(self):
        self.assertEqual(self.check_all(),self.ref['binding']['reference_sha256'])
        self.assertEqual(self.ref['calibration']['source'],self.ref['calibration']['fixture_source'])
        self.assertNotEqual(self.ref['original_fixture'],self.ref['calibration']['source'])

    def test_eleven_replacements_nine_distinct(self):
        entries=[k for values in self.ref['binding']['updates'].values() for k in values]
        self.assertEqual(len(entries),11)
        self.assertEqual(len(set(entries)),9)
        self.assertEqual(self.meta['stale_literal_count'],0)

    def test_initial_failed(self):
        self.history['initial']['status']['state']='succeeded'
        with self.assertRaises(ValueError):
            self.check_all()

    def test_old_list_detected(self):
        self.pre['actual_paths']=self.pre['initial_paths']
        with self.assertRaises(ValueError):
            self.check_all()

    def test_both_staged_files_required(self):
        self.history['diagnostic']['records'].pop()
        with self.assertRaises(ValueError):
            self.check_all()

    def test_fresh_source_required(self):
        self.meta['tree']=self.meta['prior']
        with self.assertRaises(ValueError):
            self.check_all()

    def test_reference_requires_current_source(self):
        self.ref['binding']['reference']['chain_source']=self.ref['original_fixture']
        with self.assertRaises(ValueError):
            self.check_all()

    def test_legacy_value_rejected(self):
        self.meta['stale_literal_count']=1
        with self.assertRaises(ValueError):
            self.check_all()

    def test_same_fleet_dependencies(self):
        self.meta['resolved']['trnm-release-bundle']=self.ref['original_fixture']
        with self.assertRaises(ValueError):
            self.check_all()


class Build(unittest.TestCase):
    def setUp(self):
        self.m=read('build_material108.json')
        self.e=read('build_runner108.json')
        self.ref=read('references108.json')

    def check(self):
        return tool['build_stage'](self.m,read('source108.json'),self.ref,self.e)

    def test_build(self):
        self.assertEqual(self.check(),self.m['binaries'][self.m['test']]['sha256'])

    def test_published_candidate(self):
        published=tool['publication'](self.m,read('published108.json'),read('remote108.json'))
        self.assertEqual(published,tool['PUBLISHED'])

    def test_old_blob_cannot_be_reported_as_published(self):
        remote=read('remote108.json')
        remote['files'][0]['head']=remote['files'][0]['base']
        with self.assertRaises(ValueError):
            tool['publication'](self.m,read('published108.json'),remote)

    def test_prior_helper_rejected(self):
        self.m['helper']=self.ref['prior_helper']
        with self.assertRaises(ValueError):
            self.check()

    def test_history_is_not_current(self):
        self.m['fixture']=self.ref['original_fixture']
        with self.assertRaises(ValueError):
            self.check()

    def test_actual_program_pins_required(self):
        self.e['records'].pop(-2)
        with self.assertRaises(ValueError):
            self.check()

    def test_materials_cannot_be_mixed(self):
        self.m['fixture_pins']['task/packet.bin']=self.m['fixture_pins']['prefix.bin']
        with self.assertRaises(ValueError):
            self.check()


class Sessions(unittest.TestCase):
    def setUp(self):
        self.data=read('projection108.json')
        self.jobs=read('launch108.json')

    def test_results(self):
        self.assertEqual(audit(self.data,self.jobs),read('verified108.json'))

    def test_record_filter(self):
        select=runpy.run_path(str(HERE/'extract108.py'))['select']
        for name,entry in self.jobs.items():
            self.assertEqual(select(name,entry['records']),entry['records'])

    def test_session_tags_checked_before_projection(self):
        self.assertEqual(self.data['distinct_local_sessions'],2)
        self.data['distinct_local_sessions']=1
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_same_test_package_two_reports(self):
        a=self.data['cases']['native108revoke']['receiver']
        b=self.data['cases']['native108fresh']['receiver']
        self.assertEqual(a['commands'],b['commands'])
        self.assertNotEqual(a['report_sha256'],b['report_sha256'])
        a['report_sha256']=b['report_sha256']
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_one_revoke_probe(self):
        self.data['cases']['native108fresh']['phases']['rev5_replay_denied']=True
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_completed_host_required(self):
        for k in tool['PLAN']:
            jobs=deepcopy(self.jobs)
            jobs[k]['records'].pop(2)
            with self.assertRaises(ValueError):
                audit(self.data,jobs)

    def test_receiver_readbacks(self):
        for k in tool['PLAN']:
            data=deepcopy(self.data)
            del data['cases'][k]['receiver']['commands']['after-task']
            with self.assertRaises(ValueError):
                audit(data,self.jobs)

    def test_new_fixture_only(self):
        self.data['cases']['native108revoke']['receiver']['linked']['fixture_source']=read('references108.json')['original_fixture']
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_follow_the_same_task(self):
        self.data['cases']['native108fresh']['phases']['fifth_previous_h2']=False
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_no_ordinary_credit_inference(self):
        self.data['cases']['native108fresh']['phases']['next_capture']=True
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)


if __name__=='__main__':
    unittest.main()
