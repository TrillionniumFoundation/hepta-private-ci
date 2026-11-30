"""Manufactured complete Bank archives through the exact original evaluator."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
import bank_bundle as bundle
import run_sign_conf as entry

REF=Path(os.environ.get("WSP_CONTROL_REFERENCES","reference"))
for name,pin in json.loads(Path("CONTROL_PROTOCOL.json").read_bytes())["dependencies"].items():
    raw=(REF/name).read_bytes()
    assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],name
sys.path.insert(0,str(REF))
from test_score_decomposition import fixture,saved,vg,exact
import score_decomposition as core
import data_contract as dc
import cell_io


def original_files(root):
    graph,keep,full=fixture();old=saved(graph,keep,full)
    gh=hashlib.sha256(json.dumps(graph,sort_keys=True).encode()).hexdigest()
    scores={"7/bank":np.array([.8,.9])};actions={};reports={};hashes={}
    for name in bundle.ALL_ARMS:
        arm="KEEP" if name=="original_belief" else "FULL"
        value=keep if arm=="KEEP" else full
        scores["7/"+name]=value;hashes[name]=core.digest(value)
        actions["7/"+name+"/actions"]=old[arm]["actions"]
        actions["7/"+name+"/occupancy"]=old[arm]["occupancy"]
        reports[name]=[dict(world_index=7,graph_sha256=gh,score_sha256=hashes[name],report=old[arm]["report"])]
    np.savez_compressed(root/"scores.npz",**scores)
    np.savez_compressed(root/"actions.npz",**actions)
    (root/"reports.json").write_text(json.dumps(dict(arms=reports)))
    pins={name:dict(path=file,bytes=(root/file).stat().st_size,sha256=bundle.digest((root/file).read_bytes()))
          for name,file in (("scores","scores.npz"),("actions","actions.npz"),("reports","reports.json"))}
    source=dict(status="BANK83_GENERATION_DIAGNOSTIC_COMPLETE",scores_archive_sha256=pins["scores"]["sha256"],
        actions_occupancy_sha256=pins["actions"]["sha256"],source_reconstruction=[dict(world_index=7,graph_sha256=gh,scores_sha256=hashes)])
    return graph,pins,source,[dict(world_index=7,graph_pin=dict(sha256=gh),H=np.zeros((2,49)))],actions


class Controls(unittest.TestCase):
    def test_whole_bundle_to_two_original_dps(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);g,p,s,items,_=original_files(root);work={};before=dict(vg.WORK)
            row=bundle.load(root,p,s,items,work,lambda:None)[7]
            self.assertEqual(vg.WORK,before)
            result,_=core.evaluate(g,row["scores"]["KEEP"],row["scores"]["FULL"],row["saved"],vg,exact,work,{},lambda:None)
            self.assertEqual(vg.WORK["complete_policy_DPs"]-before["complete_policy_DPs"],2)
            self.assertTrue(result["actual_policy_class_occupancy_fee_equal"])
            self.assertEqual(work["bank_files_authenticated"],3)
            self.assertEqual(work["original_score_arrays_authenticated"],2)

    def test_whole_byte_graph_score_or_saved_action_mismatch_is_pre_dp(self):
        for kind in ("whole","graph","score","action"):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);g,p,s,items,actions=original_files(root);before=dict(vg.WORK)
                if kind=="whole":
                    with (root/"scores.npz").open("ab") as f:f.write(b"x")
                elif kind in ("graph","score"):
                    data=json.loads((root/"reports.json").read_bytes())
                    data["arms"]["bank83_all_nodes"][0][kind+"_sha256"]="0"*64
                    (root/"reports.json").write_text(json.dumps(data))
                    p["reports"].update(bytes=(root/"reports.json").stat().st_size,sha256=bundle.digest((root/"reports.json").read_bytes()))
                else:
                    actions["7/original_belief/actions"]=np.array([5,5],dtype="i1")
                    np.savez_compressed(root/"actions.npz",**actions)
                    p["actions"].update(bytes=(root/"actions.npz").stat().st_size,sha256=bundle.digest((root/"actions.npz").read_bytes()))
                    s["actions_occupancy_sha256"]=p["actions"]["sha256"]
                with self.assertRaises(ValueError):
                    row=bundle.load(root,p,s,items,{},lambda:None)[7]
                    core.evaluate(g,row["scores"]["KEEP"],row["scores"]["FULL"],row["saved"],vg,exact,{}, {},lambda:None)
                self.assertEqual(vg.WORK,before)

    def test_completed_one_arm_prefix_is_durably_saved_by_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);g,p,s,items,_=original_files(root);work={};prefix={}
            old=bundle.load(root,p,s,items,work,lambda:None)[7]
            def cap():
                if "SIGN" in prefix:raise TimeoutError("manufactured completed-first-arm boundary")
            with self.assertRaises(TimeoutError):
                core.evaluate(g,old["scores"]["KEEP"],old["scores"]["FULL"],old["saved"],vg,exact,work,prefix,cap)
            record=dict(status="INCOMPLETE")
            entry.persist_world(root,11,7,record,prefix,dict(data_contract=dc,cell_io=cell_io),work)
            raw=(root/"11_7.npz").read_bytes()
            self.assertEqual(record["raw_prefix"],dict(bytes=len(raw),sha256=bundle.digest(raw)))
            retained=json.loads((root/"11_7.json").read_bytes())
            self.assertEqual(set(retained["completed_prefix"]),{"SIGN"})
            self.assertEqual(retained["status"],"INCOMPLETE")
            with np.load(root/"11_7.npz",allow_pickle=False) as z:
                self.assertEqual(set(z.files),{"SIGN/"+k for k in prefix["SIGN"]["detail"]})
                for key,value in prefix["SIGN"]["detail"].items():self.assertEqual(z["SIGN/"+key].tobytes(),value.tobytes())


if __name__=="__main__":unittest.main()
