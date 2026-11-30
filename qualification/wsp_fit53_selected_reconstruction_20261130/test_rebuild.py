"""Three new interface controls; synthetic public graphs/heads only."""
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import numpy as np
import ball_quadratic as Q
import data_contract as dc
import original_gzip312
import rebuild as B
import rebuild_inputs as I
import value_graph as vg
from records import Records, encoded, sha


def pin(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def fixture(root):
    head = np.zeros((4, 49), dtype="<f8"); head[3, 0] = 1.
    base = dict(network=dict(w2=head[:, :48].tolist(), b2=head[:, 48].tolist()),
                protected=dict(public_fixture=True))
    model = original_gzip312.compress(encoded(base), mtime=0)
    states = [dict(tick=0), dict(tick=1)]
    keys = [dc.canonical(s) for s in states]
    order_sha = sha(dc.canonical(keys).encode())
    graph = dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=states, keys=keys, state_order_sha256=order_sha, order=[0,1], initial=0,
        masks=[[True]*6, [True,False,False,False,True,True]],
        terminal=[[0.,0.,0.,0.,-.25,.25], [0.,0.,0.,0.,-.75,.75]],
        edges=[[[[1.,1,.125]],[[1.,1,.125]],[[1.,1,.125]]], [[],[],[]]])
    graph_raw = gzip.compress(encoded(graph), mtime=0)
    h = np.zeros((64,49), dtype="<f8"); h[:,-1] = 1.
    buf = io.BytesIO(); np.savez_compressed(buf, H=h); hidden = buf.getvalue()
    objects, original = {}, dict(fit_ids=list(I.FITS), fits={})
    for fit in I.FITS:
        model_path, hidden_path = "models/fit_"+str(fit)+".json.gz", "hidden/fit_"+str(fit)+".npz"
        objects["inputs/"+model_path] = model
        spec = dict(model=dict(path=model_path, **pin(model)), hidden=dict(path=hidden_path, **pin(hidden)), graphs=[])
        for index in range(32):
            path = "graphs/fit_"+str(fit)+"/world_"+str(index)+".json.gz"
            objects["inputs/"+path] = graph_raw
            spec["graphs"].append(dict(world_index=index, graph=dict(path=path, **pin(graph_raw)),
                row_start=2*index, row_end=2*index+2, state_order_sha256=order_sha))
        original["fits"][str(fit)] = spec
    objects["ORIGINAL_PROTOCOL.json"] = encoded(original)
    objects["numeric/mxcsr.so"] = b"public fixture; never loaded as a shared object"
    bank_rows = [dict(world_index=i, graph_sha256=sha(graph_raw),
        scores_sha256=dict(original_belief=Q.words(np.zeros((2,6), dtype="<f8")))) for i in range(32)]
    objects["bank/RESULT.json"] = encoded(dict(parents={"53":dict(
        status="BANK83_GENERATION_DIAGNOSTIC_COMPLETE", source_reconstruction=bank_rows)}))
    for fit in I.FITS:
        arrays = {str(i)+"/"+kind: np.asarray([0,0] if kind != "all_actions" else [5,5], dtype="i1")
                  for i in range(32) for kind in ("terminal_winners","fixed_b_actions","all_actions")}
        buf = io.BytesIO(); np.savez_compressed(buf, **arrays)
        objects["envelope/"+str(fit)+"/ENVELOPE_ACTIONS.npz"] = buf.getvalue()
    extras = {k:pin(v) for k,v in objects.items() if not k.startswith("inputs/")}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as z:
        for name, raw in objects.items(): z.writestr(name,raw)
    archive = buf.getvalue()
    (root/"OTHER173.zip").write_bytes(archive); (root/"H.npz").write_bytes(hidden)
    gram = np.zeros((49,49), dtype="<f8"); gram[48,48] = 1/3
    cross = np.zeros((49,2), dtype="<f8"); cross[48,:] = -1/24
    p = dict(objects=dict(other_archive=pin(archive), hidden=pin(hidden)), extras=extras,
        expected=dict(parent_head_sha256=Q.words(head), endpoint_head_sha256=Q.words(head),
            selected_head=pin(head.tobytes()), selected_model=pin(model),
            shared=dict(legal_rows=96, rows_by_action=[32,32,32],
                radius_squared=Q.fraction_pair(Q.radius_squared(head[:3])),
                gram_sha256=[Q.words(gram)]*3, cross_sha256=[Q.words(cross)]*3)))
    return dict(other_archive=str(root/"OTHER173.zip"), hidden=str(root/"H.npz")), p, head


class ReconstructionControls(unittest.TestCase):
    def prepare(self, root):
        config, p, head = fixture(root)
        work = {}
        original, members, hidden, _ = I.read_objects(config,p,work,lambda:None)
        base, worlds = I.decode_fit(original,members,hidden,np,dc,work,lambda:None)
        out = root/"output"; out.mkdir()
        store = Records(out,np)
        for key in vg.WORK: vg.WORK[key]=0
        return config,p,head,base,worlds,work,store,{}

    def test_complete_original_layout_and_exact_zero_radius_writer(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            config,p,head,base,worlds,work,store,result=self.prepare(root)
            B.reconstruct(base,worlds,dc,vg,original_gzip312,store,work,lambda:None,p,result)
            store.finish()
            self.assertTrue(result["selected_head_match"] and result["model_match"])
            self.assertTrue(all(result["original_shared_equal"].values()))
            self.assertEqual((store.root/"SELECTED_HEAD196.f64").read_bytes(),head.tobytes())
            self.assertEqual(work["original_archive_members_verified"],173)
            self.assertEqual((work["new_fixed_b_exact_DPs_completed"],work["eigh_completed"],
                work["raw_direct_completed"],work["exact_affine_words_completed"],
                work["original_gzip_compress_completed"]),(32,3,1,147,1))
            self.assertEqual(vg.WORK,dict(hidden_forward_calls=0,hidden_forward_rows=0,
                readout_forward_calls=32,readout_forward_rows=64,own_graphs=0,
                semantic_physical_calls=0,semantic_complete_rows=0,complete_policy_DPs=0,own_optimal_DPs=0))
            bad=json.loads(json.dumps(p)); bad["objects"]["other_archive"]["sha256"]="0"*64
            untouched={}
            with self.assertRaises(ValueError): I.read_objects(config,bad,untouched,lambda:None)
            self.assertEqual(untouched,{})
            print(json.dumps(dict(control="complete173_and_writer",work=work,source_work=vg.WORK,
                original_inputs=0,fixture_compressions_outside_algorithm=1),sort_keys=True))

    def test_budget_after_first_target_preserves_both_returned_frames(self):
        with tempfile.TemporaryDirectory() as td:
            config,p,head,base,worlds,work,store,result=self.prepare(Path(td))
            def budget():
                if work.get("target_build_completed")==1:
                    raise TimeoutError("manufactured deadline after returned target")
            with self.assertRaises(TimeoutError):
                B.reconstruct(base,worlds,dc,vg,original_gzip312,store,work,budget,p,result)
            self.assertEqual([x["stage"] for x in store.frames],["ORIGINAL_SCORES","TARGETS"])
            self.assertFalse(store.blocked)
            store.finish()
            self.assertEqual((work["new_fixed_b_exact_DPs_completed"],vg.WORK["readout_forward_calls"]),(1,1))
            self.assertNotIn("raw_direct_attempted",work)
            self.assertFalse((store.root/"SELECTED_HEAD196.f64").exists())
            print(json.dumps(dict(control="target_budget_prefix",work=work,source_work=vg.WORK,
                original_inputs=0,fixture_compressions_outside_algorithm=1),sort_keys=True))

    def test_wrong_original_head_pin_retains_return_without_model_writer(self):
        with tempfile.TemporaryDirectory() as td:
            config,p,head,base,worlds,work,store,result=self.prepare(Path(td))
            p["expected"]["selected_head"]["sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"HEAD196 byte identity NOT restored"):
                B.reconstruct(base,worlds,dc,vg,original_gzip312,store,work,lambda:None,p,result)
            self.assertTrue((store.root/"SELECTED_HEAD196.f64").is_file())
            self.assertTrue((store.root/"RAW_DIRECT_HEAD196.f64").is_file())
            self.assertFalse((store.root/"SELECTED_MODEL.json").exists())
            self.assertFalse(result["selected_head_match"])
            self.assertNotIn("original_gzip_compress_attempted",work)
            self.assertEqual((work["raw_direct_completed"],work["new_fixed_b_exact_DPs_completed"]),(1,32))
            self.assertEqual(vg.WORK["complete_policy_DPs"],0)
            store.finish()
            print(json.dumps(dict(control="head_mismatch_no_compression",work=work,source_work=vg.WORK,
                original_inputs=0,fixture_compressions_outside_algorithm=1),sort_keys=True))


if __name__=="__main__":
    unittest.main()
