"""Independent B49 source/readback, recursive Fraction values and later-Q eligibility."""
from fractions import Fraction as F
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import copy, gzip, hashlib, json, math, os, sys, time, traceback, zipfile
import numpy as np

B_PINS = {
    "DEADLINE_CORRECT": "88a7eb13ee95f60f7584b4045be66c38e6eed5df4c3ad726de3cb0569ec9d1d9",
    "ALL_CORRECT_TERMINAL": "3de3297c4a9832235d278f8394694c3ecec8cbc5e7023695af7b189955b339f1"}
TAU, PE = F(1, 2**20), F(1, 2**41)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False); f.write("\n"); f.flush(); os.fsync(f.fileno())


def recursive_values(graph, actions):
    @lru_cache(None)
    def visit(i):
        action = int(actions[i])
        assert graph["masks"][i][action]
        if action in (0, 4, 5):
            return F(graph["terminal"][i][action])
        value = F(0)
        for p, j, fee in graph["edges"][i][action-1]:
            assert graph["states"][j]["tick"] == graph["states"][i]["tick"]+1
            value += F(p)*(visit(j)-F(fee))
        return value
    return [visit(i) for i in range(len(actions))]


def terminal_gain_lower(new, old, p):
    slopes = {0: (F(0), F(0)), 4: (F(-2), F(1)), 5: (F(2), F(-1))}
    a, b = slopes[new][0]-slopes[old][0], slopes[new][1]-slopes[old][1]
    return a*(F(float(p))-PE if a >= 0 else F(float(p))+PE)+b


def run(root):
    before, wall = time.process_time(), time.monotonic()
    out = root/"independent_b_v1"; out.mkdir(exist_ok=False)
    counts = dict(worlds=0, states=0, source_hidden_words=0, baseline_score_words=0,
        candidate_score_words=0, complete_recursive_DPs=0, exact_margin_rows=0)
    result = None

    def budget():
        if time.process_time()-before > 300 or time.monotonic()-wall > 1500:
            raise TimeoutError("independent verifier bound")

    try:
        assert np.__version__ == "2.3.5"
        protocol_bytes = (root/"PROTOCOL.json").read_bytes()
        assert sha(protocol_bytes) == "074919f4e4d2fbd4d6012316d0abb208bad53a09f118d147f35acf4967b068bb"
        protocol = json.loads(protocol_bytes)
        source = json.loads((root/"INPUT_PROVENANCE.private.json").read_text())
        result_dir = root/"result"
        manifest = json.loads((result_dir/"MANIFEST.json").read_text())
        assert set(manifest) == {str(p.relative_to(result_dir)) for p in result_dir.rglob("*")
            if p.is_file() and p.name != "MANIFEST.json"}
        for name, pin in manifest.items():
            raw = (result_dir/name).read_bytes()
            assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
        final = json.loads((result_dir/"RESULT.json").read_text())
        assert final["status"] == "COMPLETE_TWO_FROZEN_B_SIGN_FAMILIES"
        assert final["primary_LP_calls"] == 2 and final["phaseI_certificate_LP_calls"] == 0
        assert final["qualified_distinct_B_hashes"] == sorted(B_PINS.values())
        original = Path(source["source_root"])
        for name, pin in protocol["input_pins"]["source_pins"].items():
            raw = (original/name).read_bytes()
            assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
        sys.path.insert(0, str(original/"authenticated_v1/044/outer/source/reference"))
        import value_graph as vg
        import data_contract as dc
        import own_context
        semantic = original/"authenticated_v1/044/outer/source/semantic"
        ctx = own_context.load({n: dc.pin(semantic/(n+".py")) for n in
            ("checked_replay", "legacy_task", "joint_task", "joint_deploy", "run_head_edit", "planning")})
        archive_raw = Path(source["archive_path"]).read_bytes()
        assert sha(archive_raw) == protocol["input_pins"]["archive_sha256"]
        with zipfile.ZipFile(BytesIO(archive_raw)) as archive:
            old_gz = archive.read("repair/candidates/KEEP.MODEL.json.gz")
            assert sha(old_gz) == protocol["input_pins"]["checkpoint_gzip_sha256"]
            model = json.loads(gzip.decompress(old_gz))
            base = np.c_[np.asarray(model["network"]["w2"]), model["network"]["b2"]]
            radius2 = sum((F(float(x))**2 for x in base[:3].flat), F(0))/4
            assert radius2 < 1
            gamma = F(100, 2**53-100)
            independent_roundoff = gamma*(sum((abs(F(float(x))) for x in base[3]), F(0))+49)+100*(1+gamma)*F(1,2**1074)
            assert independent_roundoff < F(1, 2**30)
            policy = ctx.NumpyPolicy(model)
            assert all(F(1,128) <= F(float(x)) <= 1 for x in np.asarray(model["confusion"]).flat)
            for table in policy.tables.values():
                assert table.shape == (33,33) and np.isfinite(table).all() and (table >= 0).all()
                assert all(abs(sum((F(float(x)) for x in row),F(0))-1) <= F(1,2**30) for row in table)
            observations = [json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations) == 128
            source_arrays = np.load(result_dir/"SIGN_SOURCE.private.npz", allow_pickle=False)
            stages = {}
            for name, pin in B_PINS.items():
                folder = result_dir/name
                packed = (folder/"PROPOSED_B49.MODEL.json.gz").read_bytes()
                assert sha(packed) == pin
                candidate = json.loads(gzip.decompress(packed))
                restored = copy.deepcopy(candidate)
                restored["network"]["w2"][3] = model["network"]["w2"][3]
                restored["network"]["b2"][3] = model["network"]["b2"][3]
                assert restored == model
                head = np.c_[np.asarray(candidate["network"]["w2"]), candidate["network"]["b2"]]
                assert head[:3].tobytes() == base[:3].tobytes()
                d2 = sum(((F(float(a))-F(float(b)))**2 for a,b in zip(head[3],base[3])),F(0))
                assert d2 <= radius2
                saved = json.loads((folder/"RESULT.json").read_text())
                assert saved["qualified_for_Q_stage"]
                stages[name] = dict(head=head, delta2=d2, protected=0, preserved=0,
                    metrics=[], incompatible=[], target=None, constraints=np.load(folder/"CONSTRAINTS.private.npz",allow_pickle=False))
            offset = 0
            expected_ids = {name: [] for name in B_PINS}
            expected_bounds = {name: [] for name in B_PINS}
            expected_signs = {name: [] for name in B_PINS}
            for ordinal, obs in enumerate(observations):
                budget()
                assert ordinal == obs["ordinal"]
                prefix = f"repair/confirmation/world_{ordinal:03}/"
                raw = gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
                assert sha(raw) == obs["graph_sha256"]
                g = json.loads(raw)
                assert len(g["public"]["duration"]) == len(g["public"]["drive"]) == 6
                assert all(len(s["history"]) <= 3 for s in g["states"])
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")),allow_pickle=False) as arr:
                    oldH, oldS, oldA = arr["hidden"],arr["KEEP_scores"],arr["KEEP_actions"]
                X,_ = vg.semantic_inputs(ctx,g["public"],policy,g["states"],budget)
                H = vg.strict_hidden(model,X)
                assert H.tobytes() == oldH.tobytes() and sha(H.tobytes()) == obs["hidden_sha256"]
                assert (np.abs(H) <= 1).all()
                S,_,logits = vg.strict_scores(base,H)
                assert S.tobytes() == oldS.tobytes()
                masks = np.asarray(g["masks"],dtype=bool)
                assert np.array_equal(np.where(masks,S,-np.inf).argmax(1),oldA)
                oldterm = np.asarray([0,4,5])[np.where(masks[:,[0,4,5]],S[:,[0,4,5]],-np.inf).argmax(1)]
                exact_p = [F(float(p)) for p in X[:,83]]
                direction = np.asarray([1 if p-PE>F(1,2) else -1 if p+PE<F(1,2) else 0 for p in exact_p],dtype=np.int8)
                assert all(p-PE <= F(q) <= p+PE for p,q in zip(exact_p,g["posterior"]))
                correct = ((oldterm==4)&(direction==-1))|((oldterm==5)&(direction==1))
                deadline = ~masks[:,1:4].any(1)
                count=len(H); span=slice(offset,offset+count)
                for key,observed in (("direction",direction),("old_terminal",oldterm),("correct",correct),("no_legal_continuation",deadline)):
                    assert np.array_equal(source_arrays[key][span],observed)
                assert source_arrays["analytic_probability"][span].tobytes()==X[:,83].tobytes()
                margins=[]
                for i in range(count):
                    sg = 1 if oldterm[i]==5 else -1 if oldterm[i]==4 else 0
                    z=sg*sum((F(float(h))*F(float(b)) for h,b in zip(H[i],base[3])),F(0))
                    bound=min(TAU,max(F(0),z)/2); f=float(bound)
                    if F(f)>bound: f=math.nextafter(f,-math.inf)
                    margins.append(f)
                assert np.asarray(margins).tobytes()==source_arrays["protected_margin"][span].tobytes()
                baseline=recursive_values(g,oldA)
                counts["complete_recursive_DPs"]+=1
                for name,stage in stages.items():
                    scores,_,newlogits=vg.strict_scores(stage["head"],H)
                    assert scores[:,:4].tobytes()==S[:,:4].tobytes()
                    winner=np.asarray([0,4,5])[np.where(masks[:,[0,4,5]],scores[:,[0,4,5]],-np.inf).argmax(1)]
                    actions=np.where(masks,scores,-np.inf).argmax(1)
                    v=recursive_values(g,actions); counts["complete_recursive_DPs"]+=1
                    gain=v[g["initial"]]-baseline[g["initial"]]
                    protected=correct & deadline if name=="DEADLINE_CORRECT" else correct
                    ids=np.flatnonzero(protected)
                    assert np.array_equal(winner[ids],oldterm[ids])
                    sg=np.where(oldterm[ids]==5,1,-1)
                    assert (sg*newlogits[ids,3]>=0).all()
                    stage["protected"]+=len(ids); stage["preserved"]+=len(ids)
                    expected_ids[name].extend(int(offset+i) for i in ids)
                    expected_bounds[name].extend(-margins[i] for i in ids)
                    expected_signs[name].extend(int(s) for s in sg)
                    with np.load(result_dir/name/f"world_{ordinal:03}.B_only.private.npz",allow_pickle=False) as saved:
                        assert saved["terminal_scores"].tobytes()==scores[:,4:6].tobytes()
                        assert saved["logit"].tobytes()==newlogits[:,3].tobytes()
                        assert np.array_equal(saved["winner"],winner) and np.array_equal(saved["actions"],actions)
                        assert saved["values"].tobytes()==np.asarray([float(a) for a in v]).tobytes()
                    stage["metrics"].append({"ordinal":ordinal,"domain":obs["domain"],"states":count,
                        "root_gain_exact":str(gain),"root_gain":float(gain),"changed_actions":int(np.sum(actions!=oldA)),
                        "worse_value_states":sum(a<b for a,b in zip(v,baseline))})
                    for i in np.flatnonzero(np.isin(oldA,[0,4,5]) & (winner!=oldA)):
                        lower=terminal_gain_lower(int(winner[i]),int(oldA[i]),X[i,83])
                        if lower<=0:
                            stage["incompatible"].append({"ordinal":ordinal,"state":int(i),"old_action":int(oldA[i]),
                                "new_terminal":int(winner[i]),"gain_lower_exact":str(lower)})
                    if ordinal==80:
                        assert offset==37424 and oldA[0]==4 and winner[0]==5
                        assert F(float(newlogits[0,3]))>=TAU
                        stage["target"]={"rounded_logit":float(newlogits[0,3]),"rounded_logit_hex":float(newlogits[0,3]).hex(),
                            "winner":int(winner[0]),"norm_gate":True}
                    counts["candidate_score_words"]+=scores.size
                counts["worlds"]+=1; counts["states"]+=count
                counts["source_hidden_words"]+=H.size; counts["baseline_score_words"]+=S.size
                counts["exact_margin_rows"]+=count; offset+=count
            assert offset==59256
            output={}
            for name,stage in stages.items():
                expected_ids[name].append(37424); expected_bounds[name].append(-2**-19); expected_signs[name].append(1)
                constraints=stage["constraints"]
                assert np.array_equal(constraints["global_state"],expected_ids[name])
                assert np.array_equal(constraints["sign"],expected_signs[name])
                assert constraints["bounds"].tobytes()==np.asarray(expected_bounds[name]).tobytes()
                assert constraints["original_B49"].tobytes()==base[3].tobytes()
                metrics=json.loads((result_dir/name/"B_ONLY_PER_WORLD.private.json").read_text())
                assert metrics==stage["metrics"]
                write(out/(name+".per_world.private.json"),stage["metrics"])
                write(out/(name+".Q_compatibility.private.json"),stage["incompatible"])
                output[name]={"checkpoint_sha256":B_PINS[name],"all_actual_B_gates_independently_pass":True,
                    "exact_squared_update":str(stage["delta2"]),"protected_states":stage["protected"],
                    "target":stage["target"],"incompatible_original_terminal_states":len(stage["incompatible"]),
                    "eligible_for_frozen_continuation_preserving_Q_family":not stage["incompatible"],
                    "B_only_worse_value_states":sum(x["worse_value_states"] for x in stage["metrics"])}
            result={"status":"INDEPENDENT_B_READBACK_AND_RECURSIVE_VALUES_PASS","counts":counts,"families":output,
                "source_commit":"b85daf0e4ca24fc46d31d2d4d3c330a4d2c75d7c","source_protocol_sha256":sha(protocol_bytes),
                "source_result_sha256":sha((result_dir/"RESULT.json").read_bytes()),"new512_used":False,"new_worlds":0,
                "additional_candidate_LPs":0,"phaseI_LPs":0,"Q_LPs":0,"production_adoption":False,
                "cpu_seconds":time.process_time()-before,"wall_seconds":time.monotonic()-wall}
    except BaseException:
        result={"status":"INDEPENDENT_B_READBACK_FAILED","error":traceback.format_exc(),"counts":counts,
            "new512_used":False,"new_worlds":0,"additional_candidate_LPs":0,"production_adoption":False}
    finally:
        write(out/"RESULT.json",result)
        manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
            for p in sorted(out.rglob("*")) if p.is_file()}
        write(out/"MANIFEST.json",manifest)
        print(json.dumps(result),flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
