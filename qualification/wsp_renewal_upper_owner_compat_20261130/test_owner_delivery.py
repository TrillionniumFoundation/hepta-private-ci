"""Exercise the unmodified authenticated launcher delivery, without science."""
import ast
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT=Path(os.environ["REPO_ROOT"])
HERE=Path(__file__).parent
P=json.loads((HERE/"PROTOCOL.json").read_bytes())
source=Path(os.environ["OWNER_SOURCE"]).read_bytes()
if hashlib.sha256(source).hexdigest()!=P["owner"]["sha256"]:raise ValueError("original launcher")
spec=importlib.util.spec_from_file_location("original_owned_launcher",os.environ["OWNER_SOURCE"])
OWNER=importlib.util.module_from_spec(spec);spec.loader.exec_module(OWNER)


def driver_study(item,protocol_sha):
    raw=(ROOT/item["driver"]).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=item["sha256"]:raise ValueError("actual driver source")
    function=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=="execute")
    assignments=[n for n in function.body if isinstance(n,ast.Assign)
        and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id=="study"]
    if len(assignments)!=1:raise ValueError("one actual study assignment")
    scope=dict(hashlib=hashlib,protocol_sha256=protocol_sha)
    exec(compile(ast.Module(body=assignments,type_ignores=[]),"actual-driver-study","exec"),scope)
    return scope["study"]


def artifacts(root,study,protocol_sha):
    root=Path(root);(root/"attempt").mkdir()
    def raw(obj):return (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()
    def pin(value):return dict(bytes=len(value),sha256=hashlib.sha256(value).hexdigest())
    ledger=raw(dict(study_identity=study,job_index=1,parents=[]))
    receipt=raw(dict(study_identity=study,job_index=1,completion="NORMAL_COMPLETION",
        protocol_sha256=protocol_sha,attempt_ledger_sha256=pin(ledger)["sha256"]))
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w") as archive:
        archive.writestr("JOB_RECEIPT.json",receipt);archive.writestr("ATTEMPT_LEDGER.json",ledger)
    payload=stream.getvalue()
    summary=raw(dict(study_identity=study,job_index=1,scientific_completion="NORMAL_COMPLETION",
        qualified_before_summary_write=True,cleanup_qualified=True,packaging_error=None,
        complete_results_zip=pin(payload),job_receipt=pin(receipt),attempt_ledger=pin(ledger)))
    for path,value in (("RESULTS.zip",payload),("SUMMARY.json",summary),
        ("attempt/JOB_RECEIPT.json",receipt),("attempt/ATTEMPT_LEDGER.json",ledger)):
        (root/path).write_bytes(value)


class OwnerIdentityControls(unittest.TestCase):
    def test_both_actual_driver_assignments_pass_original_delivery(self):
        identities=[]
        for index,item in enumerate(P["drivers"],1):
            protocol_sha=str(index)*64
            study=driver_study(item,protocol_sha);identities.append(study)
            with tempfile.TemporaryDirectory() as root:
                artifacts(root,study,protocol_sha)
                self.assertEqual(set(OWNER.delivery(root,1,protocol_sha)),
                    {"RESULTS.zip","SUMMARY.json","JOB_RECEIPT.json","ATTEMPT_LEDGER.json"})
        self.assertNotEqual(*identities)

    def test_both_previous_namespaces_are_rejected_without_gate_change(self):
        for item in P["drivers"]:
            protocol_sha="a"*64
            study=hashlib.sha256(item["previous_prefix"].encode()+b"\0"+bytes.fromhex(protocol_sha)).hexdigest()
            with tempfile.TemporaryDirectory() as root:
                artifacts(root,study,protocol_sha)
                with self.assertRaisesRegex(ValueError,"actual scientific identity differs"):
                    OWNER.delivery(root,1,protocol_sha)


if __name__=="__main__":unittest.main()
