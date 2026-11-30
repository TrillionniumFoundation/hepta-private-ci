import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

import assemble_probe

BOOTSTRAP = Path('/tmp/wsp_kaggle_profile_4cbd/research/qualification/wsp_renewal_kaggle_execution_20261130/bootstrap.py')


class Controls(unittest.TestCase):
    def test_real_child_mixed_network_failures_preserve_every_phase(self):
        source = Path(__file__).with_name('network_probe.py').read_bytes()
        code, prefix = assemble_probe.assemble(source, BOOTSTRAP.read_bytes())
        namespace = {'__name__': 'manufactured_control'}
        exec(compile(prefix, 'public-owner-control', 'exec'), namespace)
        child = source.decode().split('if __name__ == "__main__":')[0] + '''
def controlled_dns(host):
    if host == "raw.githubusercontent.com":raise socket.gaierror(-3,"manufactured DNS failure")
    return dict(answer_count=1,address_families=[2],addresses_not_exported=True)
def controlled_head(url):
    if "raw.githubusercontent.com" in url:
        signal.setitimer(signal.ITIMER_REAL,.03);time.sleep(2)
    return dict(status=200,body_bytes_read=0)
run(Path(sys.argv[1]),controlled_dns,controlled_head)
'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); output = root/'output'; output.mkdir()
            observed = namespace['main'](child.encode(),hashlib.sha256(child.encode()).hexdigest(),
                                        'manufactured-public-network-control',output,root)
            self.assertTrue(observed['cleanup_certain'])
            self.assertTrue(observed['owner_reaped'])
            self.assertEqual(observed['owner_exit_code'],0)
            self.assertGreater(observed['complete_waited_cpu_seconds'],0)
            result = json.loads((output/'ENVIRONMENT_RESULT.json').read_bytes())
            self.assertEqual([r['status'] for r in result['phases']],['FAILED','FAILED','OBSERVED','OBSERVED'])
            self.assertEqual(result['phases'][0]['error']['type'],'gaierror')
            self.assertEqual(result['phases'][1]['error']['type'],'TimeoutError')
            self.assertEqual(result['model_calls'],0)
            self.assertFalse(result['identity']['numpy_imported'])
            self.assertFalse(any(result['identity']['inspected_packages_imported'].values()))
            self.assertEqual(len(result['identity']['package_versions']),7)
            manifest = json.loads((output/'KAGGLE_MANIFEST.json').read_bytes())
            self.assertEqual(len(manifest['files']),13)
            for row in manifest['files']:
                raw = (output/row['path']).read_bytes()
                self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(row['bytes'],row['sha256']))


if __name__ == '__main__':unittest.main()
