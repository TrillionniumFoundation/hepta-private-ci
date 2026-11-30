"""Independent exact verification of the retained feasible-point certificate."""
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def rational(x):
    return Fraction(int(x["numerator"]), int(x["denominator"]))


def main():
    cpu, wall = time.process_time(), time.monotonic()
    here = Path(__file__).resolve().parent
    owner = here / "owner"
    request = json.loads((here / "REQUEST.json").read_bytes())
    source = Path(request["source_root"])
    protocol_raw = (source / "PROTOCOL.json").read_bytes()
    assert hashlib.sha256(protocol_raw).hexdigest() == request["protocol_sha256"]
    protocol = json.loads(protocol_raw)
    for name, expected in protocol["source_files"].items():
        assert pin((source / name).read_bytes()) == expected
    final = json.loads((owner / "OWNED_FINAL.json").read_bytes())
    assert final["terminal"] == "SUCCEEDED" and final["process"]["cleanup_certain"]
    assert final["process"]["all_children_absent_echild"] and not final["process"]["unexpected_descendants"]
    assert json.loads((here / "OUTER_EXIT.json").read_bytes())["exit_code"] == 0
    raw = (owner / "RESULTS.zip").read_bytes()
    assert pin(raw) == {k:final["archive"][k] for k in ("bytes","sha256")}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist(); assert len(names)==len(set(names))==4 and z.testzip() is None
        manifest=json.loads(z.read("ARTIFACT_MEMBERS.json"))
        assert set(names)==set(manifest)|{"ARTIFACT_MEMBERS.json"}
        for name, expected in manifest.items():
            content=z.read(name)
            assert pin(content)==expected and content==(owner/"science"/name).read_bytes()
        result=json.loads(z.read("RESULT.json")); assert result["status"]=="COMPLETE"
        with np.load(io.BytesIO(z.read("NEW_PRIMAL.npz")),allow_pickle=False) as arrays:
            assert set(arrays.files)=={"point","singular_values","strengthened_active_rhs"}
            point=arrays["point"]
            assert all(np.isfinite(arrays[k]).all() for k in arrays.files)
    config=json.loads(Path(request["inputs"]).read_bytes())
    old_raw=Path(config["reconstruction_archive"]).read_bytes()
    assert pin(old_raw)==protocol["input_archive"]
    with zipfile.ZipFile(io.BytesIO(old_raw)) as z:
        for name, expected in protocol["input_members"].items():
            assert pin(z.read(name))==expected
        with np.load(io.BytesIO(z.read("RECONSTRUCTED.npz")),allow_pickle=False) as arrays:
            a=arrays["matrix"][protocol["selected_rows"]]
            b=arrays["outer"][protocol["selected_rows"]]
            parent=arrays["parent_q"]
        with np.load(io.BytesIO(z.read("NEW_MULTIPLIERS.npz")),allow_pickle=False) as arrays:
            direction=arrays["multipliers"]
    assert np.flatnonzero(direction>0).tolist()==result["numerical"]["active_rows"]
    certificate=result["exact_certificate"]
    x=list(map(Fraction.from_float,map(float,point)))
    assert len(x)==147
    slacks=[]
    for row, rhs in zip(a,b):
        slacks.append(sum((Fraction.from_float(float(v))*w for v,w in zip(row,x)),Fraction(0))
                      -Fraction.from_float(float(rhs)))
    squared=sum((v*v for v in x),Fraction(0))
    radius=sum((Fraction.from_float(float(v))**2 for v in parent.flat),Fraction(0))/4
    assert len(slacks)==46 and all(v>=0 for v in slacks) and squared<=radius
    assert slacks==[rational(v) for v in certificate["row_slacks"]]
    assert squared==rational(certificate["squared_norm"])
    assert radius==rational(certificate["radius_squared"])
    assert radius-squared==rational(certificate["ball_slack"])
    assert min(slacks)==rational(certificate["minimum_row_slack"])
    assert certificate["recorded_relaxed_ball_has_exact_feasible_point"]
    answer=dict(schema="hepta.cutoff1.exact-primal-independent-readback.v1",
        archive=pin(raw),members=4,arrays=3,all_archive_crc_size_sha_external_bytes=True,
        predecessor_whole_archive_and_member_pins=True,independent_all_46_exact_slacks_equal=True,
        independent_exact_original_ball_equal=True,recorded_relaxed_ball_intersection_proved=True,
        all_657_rows_or_actual_policy_proved=False,new_model_quality_claim=False,
        numerical_solves=0,model_calls=0,DP_calls=0,
        cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,
        cost_excludes_imports_and_final_receipt_write=True)
    raw=(json.dumps(answer,sort_keys=True,separators=(",",":"))+"\n").encode()
    with (here/"READBACK.json").open("xb") as f:f.write(raw)
    assert (here/"READBACK.json").read_bytes()==raw
    print(json.dumps(dict(readback=answer,record=pin(raw)),sort_keys=True))


if __name__ == "__main__":
    main()
