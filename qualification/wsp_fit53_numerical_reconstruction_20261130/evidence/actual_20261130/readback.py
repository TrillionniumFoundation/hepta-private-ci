"""Read the complete finished archive; no head evaluation, DP or optimization."""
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


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def words(array):
    return hashlib.sha256(np.ascontiguousarray(array, dtype="<f8").tobytes()).hexdigest()


def rational(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def main():
    cpu, wall = time.process_time(), time.monotonic()
    here = Path(__file__).resolve().parent
    owner = here / "owner"
    final = json.loads((owner / "OWNED_FINAL.json").read_bytes())
    assert final["terminal"] == "SUCCEEDED"
    assert final["process"]["cleanup_certain"]
    assert final["process"]["all_children_absent_echild"]
    assert not final["process"]["unexpected_descendants"]
    assert json.loads((here / "OUTER_EXIT.json").read_bytes())["exit_code"] == 0
    archive_raw = (owner / "RESULTS.zip").read_bytes()
    assert pin(archive_raw) == {k: final["archive"][k] for k in ("bytes", "sha256")}
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == final["archive"]["members"]
        assert archive.testzip() is None
        manifest = json.loads(archive.read("ARTIFACT_MEMBERS.json"))
        assert set(names) == set(manifest) | {"ARTIFACT_MEMBERS.json"}
        for name, expected in manifest.items():
            assert not Path(name).is_absolute() and ".." not in Path(name).parts
            raw = archive.read(name)
            assert pin(raw) == expected
            assert raw == (owner / "science" / name).read_bytes()
            if name.endswith(".npz"):
                with np.load(io.BytesIO(raw), allow_pickle=False) as npz:
                    arrays[name] = {key: npz[key] for key in npz.files}
                    assert all(np.isfinite(value).all() for value in arrays[name].values())
        result = json.loads(archive.read("RESULT.json"))
        row_identities = json.loads(archive.read("ROW_IDENTITIES.json"))
        assert result["status"] == "COMPLETE"
        assert len(result["worlds"]) == 32
        matrices, inner, outer, recovered_ids = [], [], [], []
        for world in result["worlds"]:
            index = world["world_index"]
            name = "WORLD_" + str(index)
            assert pin(archive.read(name + ".npz")) == world["arrays"]
            item = arrays[name + ".npz"]
            assert set(item) == {"raw_q", "aligned_q", "scores", "actions", "terminal_winners", "matrix", "inner", "outer"}
            n = len(item["scores"])
            assert item["scores"].shape == (n, 6)
            assert item["raw_q"].shape == item["aligned_q"].shape == (n, 3)
            assert item["actions"].shape == item["terminal_winners"].shape == (n,)
            assert np.isin(item["actions"], [0, 1, 2, 3, 4, 5]).all()
            assert np.isin(item["terminal_winners"], [0, 4, 5]).all()
            assert item["matrix"].shape == (world["rows"], 147)
            assert item["inner"].shape == item["outer"].shape == (world["rows"],)
            assert np.all(item["inner"] >= item["outer"])
            assert words(item["scores"]) == world["scores_word_sha256"]
            info = json.loads(archive.read(name + ".json"))
            assert all(info[k] == v for k, v in world.items())
            recovered_ids.extend(dict(world_index=index, **row) for row in info["constraint_identities"])
            matrices.append(item["matrix"]); inner.append(item["inner"]); outer.append(item["outer"])
        assert recovered_ids == row_identities
        reconstructed = arrays["RECONSTRUCTED.npz"]
        for key, parts in (("matrix", matrices), ("inner", inner), ("outer", outer)):
            assert np.concatenate(parts).tobytes() == reconstructed[key].tobytes()
        old = result["reconstructed_word_pins"]
        assert words(reconstructed["matrix"]) == old["matrix_sha256"]
        assert words(reconstructed["outer"]) == old["outer_rhs_sha256"]
        assert words(reconstructed["parent_q"]) == old["parent_q_sha256"]
        assert hashlib.sha256(canonical(row_identities)).hexdigest() == old["row_identity_sha256"]
        request = json.loads((here / "REQUEST.json").read_bytes())
        source = Path(request["source_root"])
        protocol_raw = (source / "PROTOCOL.json").read_bytes()
        assert hashlib.sha256(protocol_raw).hexdigest() == final["protocol_sha256"]
        protocol = json.loads(protocol_raw)
        assert old == protocol["expected_word_pins"]
        for name, expected in protocol["source_files"].items():
            assert pin((source / name).read_bytes()) == expected
        original = Path(json.loads(Path(request["inputs"]).read_bytes())["original_root"])
        for relative, expected in result["original_inputs"].items():
            assert pin((original / relative).read_bytes()) == expected
        rows = protocol["selected_rows"]
        a, b = reconstructed["matrix"][rows], reconstructed["outer"][rows]
        lam = arrays["NEW_MULTIPLIERS.npz"]["multipliers"]
        assert lam.shape == (46,) and np.all(lam >= 0)
        lf = list(map(Fraction.from_float, map(float, lam)))
        alpha = sum((Fraction.from_float(float(x))*y for x, y in zip(b, lf)), Fraction(0))
        image = [sum((Fraction.from_float(float(x))*y for x, y in zip(a[:, j], lf)), Fraction(0)) for j in range(147)]
        beta = sum((x*x for x in image), Fraction(0))
        radius = sum((Fraction.from_float(float(x))**2 for x in reconstructed["parent_q"].flat), Fraction(0))/4
        certificate = result["exact_certificate"]
        assert alpha == rational(certificate["alpha"])
        assert beta == rational(certificate["beta"])
        assert radius == rational(certificate["radius_squared"])
        assert alpha*alpha-radius*beta == rational(certificate["squared_cauchy_margin"])
        assert (alpha > 0 and alpha*alpha > radius*beta) == certificate["recorded_constraint_ball_excluded"]
        assert beta > 0 and alpha > 0
        assert alpha*alpha/(2*beta) == rational(certificate["maximum_finite_ray_dual"])
    answer = dict(schema="hepta-fit53-whole-readback-v1", archive=pin(archive_raw),
        members=len(names), array_containers=len(arrays), arrays=sum(len(x) for x in arrays.values()),
        original_inputs_rechecked=len(result["original_inputs"]), worlds=32,
        all_crc_bytes_sha_and_external_files=True, all_old_matrix_and_row_word_pins=True,
        independent_exact_certificate_equal=True, hidden_forwards=0, readout_calls=0,
        policy_DPs=0, exact_Bellman_DPs=0, numerical_solves=0,
        displayed_ray_dual=float(alpha*alpha/(2*beta)), displayed_radius_half=float(radius/2),
        recorded_constraint_ball_excluded=False,
        cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall,
        cost_excludes_imports_and_final_receipt_write=True)
    raw=canonical(answer)+b"\n"
    with (here / "READBACK.json").open("xb") as stream:
        stream.write(raw)
    assert (here / "READBACK.json").read_bytes() == raw
    print(json.dumps(dict(readback=answer, record=pin(raw)), sort_keys=True))


if __name__ == "__main__":
    main()
