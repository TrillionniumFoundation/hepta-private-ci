import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('check128',ROOT/'verify.py')
v=importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Recount(unittest.TestCase):
    def setUp(self):
        self.d,self.s,self.h=v.read()

    def rejected(self):
        with self.assertRaises(ValueError):
            v.check(self.d,self.s,self.h)

    def test_unsupported_exit(self):
        self.d['test']['original_outer_exit']=0
        self.rejected()

    def test_platform(self):
        self.s['default_incompatible']=False
        self.rejected()

    def test_nested_run_not_additive(self):
        r=self.d['tests']['hepta-neuron/hepta-neuron-unit-tests']
        self.assertEqual(r['headings'],[303,1])
        r['passed']=sum(r['headings'])
        self.rejected()

    def test_package_revision(self):
        self.s['packages']['trnm-release-bundle']['fragment']=None
        self.rejected()

    def test_xml_to_log(self):
        next(iter(self.d['tests'].values()))['xml_stdout_match']=False
        self.rejected()

    def test_optimized(self):
        for options in ('-IB','-IBO'):
            data=subprocess.check_output([sys.executable,options,str(ROOT/'verify.py')])
            self.assertEqual(data,(ROOT/'verified.json').read_bytes())


if __name__=='__main__':
    unittest.main()
