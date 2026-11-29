"""Original API integration, manufactured records only; no research model."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PROCESS = REPO/"qualification/wsp_renewal_owned_cpu_20261129/owned_process.py"
NUMERIC = REPO/"qualification/wsp_renewal_confirmation_20261129/fresh_io.py"
PROCESS_SHA = "8757bcae47d800b077085b07a9d053e4231071c062ca97b44ef2c2e3c1206d9a"
NUMERIC_SHA = "96520388e7712c8a8e52626e4493147f24f0f6e3f0bbc8c930728ba56151c759"
digest = lambda raw: hashlib.sha256(raw).hexdigest()

def put(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n").encode()
    path.write_bytes(raw)
    return digest(raw)

@unittest.skipUnless(sys.platform == "linux" and platform.machine() == "x86_64", "Linux x86_64 owner")
class OriginalAPIs(unittest.TestCase):
    def test_real_owner_numeric_entry_package_and_readback(self):
        self.assertEqual(digest(PROCESS.read_bytes()), PROCESS_SHA)
        self.assertEqual(digest(NUMERIC.read_bytes()), NUMERIC_SHA)
        previous = os.sched_getaffinity(0)
        os.sched_setaffinity(0, {min(previous)})
        try:
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary); source = root/"source"; source.mkdir()
                protocol = json.loads((HERE/"OWNER_PROTOCOL.json").read_bytes())
                for name in protocol["local_sources"]:
                    shutil.copyfile(HERE/name, source/name)
                data = root/"data"; (data/"numeric").mkdir(parents=True)
                control = data/"numeric/mxcsr.so"
                c = b"#include <xmmintrin.h>\nunsigned hepta_read_mxcsr(void){return _mm_getcsr();}\n"
                subprocess.run(["cc", "-shared", "-fPIC", "-O2", "-x", "c", "-", "-o", str(control)],
                    input=c, check=True, timeout=20, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                reader_sha = digest(control.read_bytes())
                spec = importlib.util.spec_from_file_location("_original_numeric", NUMERIC)
                numeric = importlib.util.module_from_spec(spec); spec.loader.exec_module(numeric)
                capsule = numeric.runtime_record(control, reader_sha)
                profile = root/"PROFILE.json"
                profile_sha = put(profile, {"boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                    "numeric_capsule": capsule})
                program_dir = root/"program"; program_dir.mkdir()
                native_protocol_sha = put(program_dir/"PROTOCOL.json", {"manufactured_control": True})
                program = program_dir/"run.py"
                program.write_text("""import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--config');p.add_argument('--protocol-sha256');a=p.parse_args()
config=json.loads(Path(a.config).read_bytes());out=Path(config['output']);out.mkdir()
result={'complete':True,'cleanup_certain':True,'native_child_launch_attempts':5,'all_pass':False,
 'records':[{'fit':fit,'status':'MANUFACTURED_NO_MODEL','process':{'child_reaped':True,'cleanup_certain':True}} for fit in (11,23,37,53,71)],
 'actual_python_work':{'manufactured_control':True,'model_calls':0},
 'semantic_identity':'wsp-renewal-native-five-gen-first-20261129-4cbd-v1',
 'protocol_sha256':a.protocol_sha256}
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True)+'\\n')
""")
                native = root/"NATIVE_NOT_EXECUTED"; native.write_bytes(b"manufactured placeholder")
                protocol["status"] = "FROZEN_FOR_ONE_NATIVE_DIAGNOSTIC"
                protocol["pins"].update(process=PROCESS_SHA, program=digest(program.read_bytes()),
                    profile=profile_sha, numeric_helper=NUMERIC_SHA, native=digest(native.read_bytes()))
                protocol["native_protocol_sha256"] = native_protocol_sha
                protocol["numeric_reader_sha256"] = reader_sha
                owner_protocol_sha = put(source/"OWNER_PROTOCOL.json", protocol)
                paths = {"process": PROCESS, "entry": source/"native_entry.py", "program": program,
                    "profile": profile, "numeric_helper": NUMERIC, "native": native}
                request = {"schema":"hepta-native-parity-owned-request-v1",
                    "owned_root":str(root/"owner"), "data":str(data),
                    "protocol_sha256":native_protocol_sha,"numeric_reader_sha256":reader_sha}
                request.update({key:{"path":str(path),"sha256":protocol["pins"][key]} for key,path in paths.items()})
                request_path = root/"REQUEST.json"; request_sha = put(request_path, request)
                env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
                    OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
                completed = subprocess.run([sys.executable,"-B",str(source/"owned_native.py"),
                    str(request_path),request_sha,owner_protocol_sha],env=env,timeout=30,
                    stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                self.assertEqual(completed.returncode, 0, completed.stderr.decode())
                final = json.loads((root/"owner/NATIVE_OWNER_FINAL.json").read_bytes())
                process = final["original_process_result"]
                self.assertTrue(final["native_owner_qualified"])
                self.assertFalse(final["numeric_parity_qualified"])
                self.assertTrue(process["child_reaped"] and process["scientific_cost_complete"])
                self.assertEqual(process["child_exit_code"], 0)
                self.assertTrue(final["archive_crosscheck"]["all_members_verified"])
                self.assertTrue(final["archive_crosscheck"]["receipt_ledger_result_byte_identical"])
                self.assertTrue((root/"owner/RESULTS.zip").is_file())
                print("ORIGINAL_APIS_FULL_CHAIN_PASS real_scientific_child=1 research_model_calls=0 native_execs=0")
        finally:
            os.sched_setaffinity(0, previous)

if __name__ == "__main__":
    unittest.main()
