"""Create-only normal release installation after whole native preflight acceptance."""
import hashlib
import json
import os
from pathlib import Path
import pwd
import resource
import stat
import sys
import time
import traceback
SPEC = json.loads("{\"schema\":\"hepta.owned-encoder.normal-install.v1\",\"root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-owned-encoder-normal-install-v1\",\"python\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python\",\"prefix\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv\",\"preflight_root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-owned-encoder-native-preflight-v1\",\"preflight_source\":{\"bytes\":77036,\"sha256\":\"862725cc79729922f7e7fff577140c357cc407acfc7689e4544fa162f009ab2b\",\"git_blob\":\"c6f303324128cf686b0fe09945ac46e1f458932c\"},\"preflight_input\":{\"bytes\":562633,\"sha256\":\"97fe939c89d1717cb4bde2cf73e4c8dc9d3955444b4811b7cc4f1bfc2db8142d\",\"git_blob\":\"bec65a0b6c279ba1ad3e8ccb991c9fcadc6b1bc4\"},\"current\":{\"/home/qian-qi/.config/hepta-colab/release-map.json\":{\"bytes\":31623,\"sha256\":\"a9dff92c0a9d07a4230fbad530b37bdedb4c4ae4a0bee8e2258865c34cfe2459\",\"git_blob\":\"545fd67b238790e8fcf283c68099508cf8b270f1\"},\"/home/qian-qi/.local/bin/hepta-compute\":{\"bytes\":475,\"sha256\":\"0177f70b64a7209d8381f2bd34062b8a2545b314194d94cf94d18954784a9325\",\"git_blob\":\"77a9d43229e2709a7ce5d6ca2fb9089f2ebb2570\"},\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/bootstrap_fixed.py\":{\"bytes\":4469,\"sha256\":\"d7dba3018a8b877070fd174c04ab95100e0e72a864c0c6ff5cd49ec5905cc2f2\",\"git_blob\":\"a4e3f8365e483b95ff4dbc63dc559c1f85963139\"},\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/runtime-files.json\":{\"bytes\":2150,\"sha256\":\"dcac67d24f9ae375f7d3df074e1907e8b8c7f3f5cc893e8cec008f6fa106cd5e\",\"git_blob\":\"774a440dfbcea21a6ee9d9136a22a362665eb8c1\"},\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/hepta_compute_base.py\":{\"bytes\":125670,\"sha256\":\"357a695eec57a5b324ead1b6e69eaed1e934c0aeb0af537670e7728d16fe84d4\",\"git_blob\":\"b58eca89d3f04cb4e65630952745d46cc35a6af2\"},\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/resource_profiles.py\":{\"bytes\":8652,\"sha256\":\"fc664542ce0db61828506a24d700295cc0a386518eb271bdf36201af6aba6b45\",\"git_blob\":\"e587dc4ff2334c4b85d4b13b41f4b85bf84addf8\"}},\"new_files\":{\"colab_private_owned_encoder.py\":{\"bytes\":149178,\"sha256\":\"fa49986624c5ebe344a9c3cdfacd53f25f114b78e217dde774221e7cdf171276\",\"git_blob\":\"8c65ad81dc81dc64bce1ed4c3a7c8ec41a4111c2\"},\"resource_profiles.py\":{\"bytes\":14926,\"sha256\":\"c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa\",\"git_blob\":\"0aa43c9a0546e9af93dc305321cdd89f974dd88d\"},\"hepta_colab.py\":{\"bytes\":65895,\"sha256\":\"88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c\",\"git_blob\":\"09984c66cc55146ce015c6ded43a2aed1fc3666b\"},\"remote_runner.py\":{\"bytes\":42920,\"sha256\":\"80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171\",\"git_blob\":\"f4ebc60200a783d33832bcfda1840b44554db640\"},\"hepta_compute_base.py\":{\"bytes\":129455,\"sha256\":\"2597572457a16ad527cb274c399a0e97c5374500b059f42794b355a8e14101e2\",\"git_blob\":\"f88d84af0606e27a3fbbbcee36c0a72538c9828f\"},\"hepta_compute_adoption.py\":{\"bytes\":27201,\"sha256\":\"81da653d820443ee6418162c770e46d8eaee8a4b4f8395b59cc46b12c76348b1\",\"git_blob\":\"bb0cc36645653b13ab08c97f8e29eadfb7468f25\"},\"stage_registered_runner.py\":{\"bytes\":10465,\"sha256\":\"4d4a488992efe7c00b37d9471d96525452e6afe0a6633d90e11b74bf0d418cc0\",\"git_blob\":\"da15121a5863df578112791c3abcbb947fbd16f4\"},\"bootstrap_fixed.py\":{\"bytes\":4514,\"sha256\":\"563542d71c7399bedc9af7d64cc80d790c1029f34c20cded4286857c7cdcc54b\",\"git_blob\":\"0ff0f785010c36d49b713737298cb172ae5f4154\"},\"hepta-compute\":{\"bytes\":461,\"sha256\":\"53c8c160584a8202dcafc38a26d29cdc1ecb10c1948398d2edd0bb4280a9062a\",\"git_blob\":\"e3d3f392668d9809f24522c374e1c98e62ae1181\"},\"release-map.json\":{\"bytes\":34368,\"sha256\":\"a827b61cfd05f32e22048748db6ff47412a7376f530cea4e096fd0d8f43e90fd\",\"git_blob\":\"2887bd2bc773df0dcaf1eb1b34b1ec5c84081ca4\"},\"runtime-files.json\":{\"bytes\":2355,\"sha256\":\"0518a1a576141e6fda83901641375e5b8463feb9b1f8bb6b0abc1939661440f0\",\"git_blob\":\"bc54122d3dfa6cc5e9d36a97fdccd8b7d2693014\"},\"colab_private_cpu600.py\":{\"bytes\":16064,\"sha256\":\"1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9\",\"git_blob\":\"7dfc46383a95cda29484389d8e92272595398c69\"},\"encoder_credit_shard.py\":{\"bytes\":28629,\"sha256\":\"7cbb6e016b0294cb69d280ef90cc17c74405490ecd051b7b7acd6b3c4ace8db5\",\"git_blob\":\"942b2db68fa698ecd809e2251f349feabe3ab948\"}},\"copy_plan\":{\"job\":{\"root\":\"/home/qian-qi/.hepta-colab-releases/private-upload-chunk256-a467-v1\",\"files\":{\"account_launcher.py\":\"6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b\",\"authorize_colab.py\":\"2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9\",\"colab_private_protocol.py\":\"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae\",\"launch_authorization.py\":\"67141c1be3cf7bf6015def09406c5661d294338352033844ce749d093230add8\",\"manage_colab.py\":\"a5ab4f50ff4d1d96240339b39ebc70ebcaa12792e18924d5580053106a71b2a6\",\"release_dispatcher.py\":\"17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264\",\"stage_control.py\":\"8b200043d98b94beb6465bec4b1c4ac10bc1384c47746ece100766c775a5d955\",\"stage_observation.py\":\"80b74b7220da7dd75a63f033fd695d2eab8bd32787c40f516c009ca69cb44825\",\"stage_phase_receipts.py\":\"0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4\",\"stage_upload_diagnostics.py\":\"16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5\",\"stale_bound_contract.py\":\"bd8a835d662add2459ededdcb68a8abe04390173dd16cdd06f3d142c86654f16\",\"stale_bound_current.py\":\"32b83e6386073fd75334dc3f8e4c0ccb6052f1e8b60e62d226fc0889f71566ad\",\"stale_bound_legacy.py\":\"56b681862470d62e285a7eeae31083327bd9d05359ca30767f6e5c4951614708\",\"stale_bound_v5.py\":\"cc3ae5a4ffee79ace9b0337054860b60216f0509e4a109a463d8506374ca9127\"}},\"control\":{\"root\":\"/home/qian-qi/.hepta-colab-releases/private-stage-absence-observation-v369\",\"files\":{\"account_launcher.py\":\"6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b\",\"authorize_colab.py\":\"2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9\",\"colab_private_protocol.py\":\"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae\",\"launch_authorization.py\":\"67141c1be3cf7bf6015def09406c5661d294338352033844ce749d093230add8\",\"manage_colab.py\":\"1d7154e7efc6c751945e911ec458d2b972b4291be9280e489b278fe9696a3ae1\",\"release_dispatcher.py\":\"17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264\",\"stage_absence_backend.py\":\"a5972d1c568a5a23b6e1b08bad7bfd1c8453bef03b727dc32d478862b979ff30\",\"stage_absence_contract.py\":\"fab7630b6d324d8493488a43250d5152d5bba3b8fdcaccc46b1a0f74923704aa\",\"stage_absence_control.py\":\"ac1c18256cd09408003351b3b89874d26b1f9b708f3634c58275c87de62ca70f\",\"stage_continuation.py\":\"a0b1fcc278296b05a7ae1ec508b3109e9973ae27292107adee9d9efa79540084\",\"stage_control.py\":\"8b200043d98b94beb6465bec4b1c4ac10bc1384c47746ece100766c775a5d955\",\"stage_failure_evidence.py\":\"93ebbb4d7290206e3f3ea7aa813af1c6f2a93e63882a2550e0b5cc52b22379df\",\"stage_observation.py\":\"80b74b7220da7dd75a63f033fd695d2eab8bd32787c40f516c009ca69cb44825\",\"stage_phase_receipts.py\":\"0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4\",\"stage_upload_diagnostics.py\":\"16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5\",\"stale_bound_contract.py\":\"bd8a835d662add2459ededdcb68a8abe04390173dd16cdd06f3d142c86654f16\",\"stale_bound_current.py\":\"32b83e6386073fd75334dc3f8e4c0ccb6052f1e8b60e62d226fc0889f71566ad\",\"stale_bound_legacy.py\":\"56b681862470d62e285a7eeae31083327bd9d05359ca30767f6e5c4951614708\",\"stale_bound_v5.py\":\"cc3ae5a4ffee79ace9b0337054860b60216f0509e4a109a463d8506374ca9127\"}},\"compute\":{\"root\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369\",\"files\":{\"adoption_controller.py\":\"ec9e06f78918eb693baba96ab70054144eab5e028a9bcfc57ecdfb1167cda231\",\"adoption_security.py\":\"dda6481d27311a609de03c54860f4111afbcf0d16dbe5c9a0981db3d65e9e295\",\"colab_private_protocol.py\":\"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae\",\"cpu08_registered_target.json\":\"7ffa1a9190f961b50e7ad95c3c70981eb7298e16a8c490f95ba1c34d044451ea\",\"hepta_compute_batch.py\":\"8d08f161857ef4e5297a7b83de3e5fba8321421b19812bb73ba1db0cfc0ea050\",\"hepta_kaggle_adoption.py\":\"6d7be23d39f7379636ba8e231bae71c1587958d3b2febc7f67580bc3d863ae14\",\"kaggle_adoption_target.py\":\"0e9463facb2ec917bf862876a21d4a3f6bc12fb9e1708f600c643750a359773a\",\"kaggle_bound_target.py\":\"e108eb4de3f1387f2ebd9d5f058af627be18936640917b08883ec4bb444315ab\",\"kaggle_jobs.py\":\"b3611eeef6624952ac0ec6b655e08dcb2ef9b757f12229dc16e060dcd4a14931\",\"kaggle_transport.py\":\"99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c\",\"mac_sign_adoption.py\":\"b5ddaa97bafd3250405feca9b635005dfdd42aa7f5dba776165acc956c38b753\",\"register_mac_authority.py\":\"28e1288be7ec1157112c13381073465d4485b9ba2b7f12f4f7de980a9e96ef4e\",\"reservation_retirement.py\":\"18d13c75f9cc3b99457fec040307bc0b9244408769ee8136964d93edb54b4b67\",\"stage_absence_contract.py\":\"fab7630b6d324d8493488a43250d5152d5bba3b8fdcaccc46b1a0f74923704aa\",\"stage_absence_router.py\":\"2a71f3ffabdffd7d17afb20564b37cd66528cec01e9564380d6fba54ec3c38d7\",\"stage_failure_evidence.py\":\"93e54c2b8734cf6be0439e2a3dae07b925958ec6913113aaa0fdb4a99362249d\",\"stage_phase_receipts.py\":\"0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4\",\"trusted/account_launcher.py\":\"4ac7d361f11f7712154f39d23ae924b1e4805238afd084cf477f436e443bb5f4\"}}},\"prospective_roots\":{\"job\":\"/home/qian-qi/.hepta-colab-releases/private-owned-encoder-v1\",\"control\":\"/home/qian-qi/.hepta-colab-releases/private-owned-encoder-control-v1\",\"compute\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/v20-private-owned-encoder-v1\"},\"normal_source_closure\":{\"bytes\":10262,\"sha256\":\"67990b5c6c6beadce0bc6dc2e7535a86dc8bdd3285ea14e792497c9eb4ba3575\",\"git_blob\":\"3277391c60d6e762596e4fb0dfa59ed2295316a2\"}}")
START_CPU, START_WALL = time.process_time(), time.monotonic()
ROOT = Path(SPEC["root"])
READS, CHECKS = {}, []
CREATED = False
PUBLICATION_LIMIT = 1 << 20
def need(ok, name):
    if not ok:
        raise ValueError(name)
    CHECKS.append(name)


def check(publish=False):
    cpu = 38 if publish else 34
    wall = 54 if publish else 48
    need(time.process_time() - START_CPU <= cpu
         and time.monotonic() - START_WALL <= wall, "bounded preflight work")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def token(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_uid,
            st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def read_whole(path, maximum=4 << 20, expected=None, remember=True):
    check(publish=True)
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "absolute fixed preflight input")
    for parent in (path, *path.parents):
        need(not parent.is_symlink(), "preflight no symlink source")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid in (0, os.geteuid()) and not before.st_mode & 0o022
             and 0 <= before.st_size <= maximum, "safe whole preflight source")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    need(len(raw) == before.st_size <= maximum
         and token(before) == token(after) == token(path.lstat()),
         "full stable preflight source")
    actual = pin(raw)
    if expected is not None:
        need(all(actual[key] == value for key, value in expected.items()),
             "complete original source identity")
    if remember:
        old = READS.setdefault(str(path), actual)
        need(old == actual, "same source repeated read")
    return raw


def create(path, raw, maximum=4 << 20):
    check(publish=True)
    path = Path(path)
    need(path.is_relative_to(ROOT) and len(raw) <= maximum, "private bounded preflight output")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    for parent in (path.parent, *path.parent.parents):
        need(not parent.is_symlink(), "private preflight ancestor")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read_whole(path, maximum, pin(raw), remember=False) == raw,
         "full created preflight readback")
    return {"path": str(path), **pin(raw)}



def require_pin(value, maximum=1 << 20):
    need(isinstance(value, dict) and set(value) == {"bytes", "sha256", "git_blob"}
         and type(value["bytes"]) is int and 0 < value["bytes"] <= maximum
         and isinstance(value["sha256"], str) and len(value["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in value["sha256"])
         and isinstance(value["git_blob"], str) and len(value["git_blob"]) == 40
         and all(c in "0123456789abcdef" for c in value["git_blob"]),
         "complete bounded actual preflight pin")
    return value


def preflight_gate(config):
    need(set(config) == {"schema", "source", "preflight", "root_full_H_acceptance"}
         and config["schema"] == SPEC["schema"], "exact finite install envelope")
    orig = sys.orig_argv
    need(orig.count("-c") == 1 and "-I" in orig[:orig.index("-c")]
         and "-B" in orig[:orig.index("-c")], "actual isolated installer invocation")
    source = orig[orig.index("-c") + 1].encode()
    need(pin(source) == config["source"], "whole current installer source")
    need(sys.executable == SPEC["python"] and str(Path(sys.prefix)) == SPEC["prefix"]
         and os.getuid() == os.geteuid() != 0
         and pwd.getpwuid(os.geteuid()).pw_dir == "/home/qian-qi",
         "same actual nonroot compute SDK")
    preflight = config["preflight"]
    need(isinstance(preflight, dict) and set(preflight) == {"result", "manifest"},
         "whole preflight result and manifest only")
    root_receipt = config["root_full_H_acceptance"]
    need(isinstance(root_receipt, dict)
         and set(root_receipt) == {"schema", "job_id", "launch", "status", "output",
                                  "original_job_terminal_success", "complete_originals_accepted"}
         and root_receipt["schema"] == "hepta.root-original-H-preflight-acceptance.v1"
         and isinstance(root_receipt["job_id"], str) and 0 < len(root_receipt["job_id"]) < 120
         and root_receipt["original_job_terminal_success"] is True
         and root_receipt["complete_originals_accepted"] is True,
         "explicit ROOT external original-H acceptance assertion")
    for key in ("launch", "status", "output"):
        require_pin(root_receipt[key], 16 << 20)
    # ROOT authenticates these H originals externally. The installer does not
    # turn their hashes or the two assertion booleans into an H authority proof.
    for path, expected in SPEC["current"].items():
        read_whole(path, 4 << 20, expected)
    pre = Path(SPEC["preflight_root"])
    read_whole(pre / "PREFLIGHT.py", 262144, SPEC["preflight_source"])
    raw_input = read_whole(pre / "INPUT.json", 1 << 20, SPEC["preflight_input"])
    input_value = json.loads(raw_input)
    need(input_value["source"] == SPEC["preflight_source"]
         and set(input_value["files"]) == set(SPEC["new_files"]),
         "actual preflight complete original source input")
    raw = read_whole(pre / "PREFLIGHT_RESULT.json", 1 << 20, require_pin(preflight["result"]))
    raw_manifest = read_whole(pre / "PREFLIGHT_MANIFEST.json", 65536,
                             require_pin(preflight["manifest"]))
    value, manifest = json.loads(raw), json.loads(raw_manifest)
    need(value.get("schema") == "hepta.owned-encoder.native-preflight-result.v1"
         and value.get("passed") is True and value.get("normal_registration_changed") is False
         and value.get("actual_cloud_execution") is False and value.get("science_executed") is False
         and value.get("external_operations_denied") == []
         and value.get("input") == SPEC["preflight_input"]
         and value.get("native_compiled_file_count") == 70
         and len(value.get("compiled", [])) == 70
         and "postimage_error" not in value and "error_type" not in value,
         "actual complete passed native preflight")
    functional = value.get("functional", {})
    need(functional.get("schema") == "hepta.owned-encoder.native-functional-suite.v1"
         and functional.get("passed") is True
         and functional.get("retained_old60_and_private600", {}).get("passed") is True
         and functional.get("owned_extension", {}).get("passed") is True
         and functional.get("no_formal_registration_or_provider_execution") is True,
         "both actual old and new functional suites passed")
    result_descriptor = {"path": str(pre / "PREFLIGHT_RESULT.json"), **pin(raw)}
    need(manifest.get("schema") == "hepta.owned-encoder.native-preflight-manifest.v1"
         and manifest.get("result") == result_descriptor and manifest.get("passed") is True
         and manifest.get("all_postimages_complete") is True
         and manifest.get("normal_registration_changed") is False
         and manifest.get("actual_cloud_execution") is False,
         "whole actual manifest binds result and complete postimages")
    postimages = value.get("whole_postimages")
    need(isinstance(postimages, list) and postimages, "actual full source postimages")
    post = {row["path"]: {k:row[k] for k in ("bytes","sha256","git_blob")} for row in postimages}
    need(len(post) == len(postimages), "unique original postimages")
    for path, expected in SPEC["current"].items():
        need(post.get(path) == expected, "actual preflight original preimage recorded")
    for path in SPEC["prospective_roots"].values():
        p = Path(path)
        for ancestor in (p, *p.parents):
            need(not ancestor.is_symlink(), "no prospective release symlink")
        need(not p.exists(), "all future release roots still absent")
    return value, input_value, source


def stage_sources(preflight, input_value):
    pre = Path(SPEC["preflight_root"])
    files = input_value["files"]
    for name, row in files.items():
        need({k:row[k] for k in ("bytes","sha256","git_blob")} == SPEC["new_files"][name]
             and pin(row["content"].encode()) == SPEC["new_files"][name],
             "same frozen preflight prospective source")
    mapping = json.loads(files["release-map.json"]["content"])
    runtime = json.loads(files["runtime-files.json"]["content"])
    route = mapping["original_routing"]
    need(route["job_registry"]["current"] == "private-owned-encoder-v1"
         and route["control"]["label"] == "private-owned-encoder-control-v1",
         "only the fixed owned normal release labels")
    inventories = {
        "job": route["job_registry"]["releases"]["private-owned-encoder-v1"]["files"],
        "control": route["control"]["files"],
        "compute": runtime["files"] | {
            "bootstrap_fixed.py": SPEC["new_files"]["bootstrap_fixed.py"]["sha256"],
            "runtime-files.json": SPEC["new_files"]["runtime-files.json"]["sha256"]}}
    bodies, expected_compiled = {}, {}
    for group, inventory in inventories.items():
        need(group in SPEC["prospective_roots"], "fixed release group")
        bodies[group] = {}
        for name, digest in sorted(inventory.items()):
            relative = Path(name)
            need(not relative.is_absolute() and relative.parts
                 and all(part not in ("", ".", "..") for part in relative.parts),
                 "exact bounded relative release entry")
            body = read_whole(pre / "staged" / group / relative, 4 << 20,
                              {"sha256": digest})
            bodies[group][name] = body
            if name.endswith(".py"):
                expected_compiled[(group, name)] = pin(body)
                compile(body, str(pre / "staged" / group / relative), "exec", dont_inherit=True)
        actual = {p.relative_to(pre / "staged" / group).as_posix()
                  for p in (pre / "staged" / group).rglob("*") if p.is_file() or p.is_symlink()}
        need(actual == set(inventory), "whole original staged release namespace")
    for name in ("encoder_credit_shard.py", "provider-preparation-component.py"):
        body = read_whole(pre / "fixtures" / name, 262144)
        expected_compiled[("fixture-source", name)] = pin(body)
    compiled = {(row["group"], row["relative"]):
                {k:row[k] for k in ("bytes","sha256","git_blob")}
                for row in preflight["compiled"]}
    need(len(compiled) == 70 and compiled == expected_compiled,
         "actual full compiled inventory equals current complete installation source")
    for group, plan in SPEC["copy_plan"].items():
        for name, digest in plan["files"].items():
            read_whole(Path(plan["root"]) / name, 4 << 20, {"sha256": digest})
    return bodies, files


def write_new(path, raw, mode, allowed_root):
    path, allowed_root = Path(path), Path(allowed_root)
    need(path.is_relative_to(allowed_root) and len(raw) <= 4 << 20,
         "bounded exact create-only installation file")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    for ancestor in (path, *path.parents):
        need(not ancestor.is_symlink(), "no new installation symlink")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            need(count > 0, "whole new installation write")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read_whole(path, 4 << 20, pin(raw), remember=False) == raw,
         "whole stable new installation readback")
    return {"path": str(path), **pin(raw)}


def replace_fixed(path, body, expected, temp_name, mode, report):
    path = Path(path)
    current = read_whole(path, 4 << 20, expected, remember=False)
    create(ROOT / ("backup-" + path.name), current)
    temp = path.with_name(temp_name)
    descriptor = write_new(temp, body, mode, path.parent)
    # These two files have separate atomic replacements, not a cross-file
    # transaction. A crash leaves exact original backups and partial-state
    # evidence; no registry/job rollback or hidden retry is performed.
    read_whole(path, 4 << 20, expected, remember=False)
    os.replace(temp, path)
    report["normal_registration_changed"] = True
    item = {"path": str(path), "before": pin(current), "expected_after": pin(body),
            "complete_readback": False, "directory_fsynced": False}
    report["atomic_replacements"].append(item)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
        item["directory_fsynced"] = True
    finally:
        os.close(directory)
    actual = read_whole(path, 4 << 20, pin(body), remember=False)
    item.update(after=pin(actual), complete_readback=True)


def main():
    global CREATED
    os.umask(0o077)
    raw = sys.stdin.buffer.read((128 << 10) + 1)
    need(len(sys.argv) == 2 and 0 < len(raw) <= 128 << 10
         and hashlib.sha256(raw).hexdigest() == sys.argv[1], "whole finite install input")
    need(sys.platform == "linux" and sys.flags.isolated and sys.dont_write_bytecode,
         "actual isolated Linux installation")
    for kind, bound in ((resource.RLIMIT_CPU, (40,41)), (resource.RLIMIT_AS, (512<<20,512<<20)),
                        (resource.RLIMIT_FSIZE, (4<<20,4<<20)), (resource.RLIMIT_NOFILE, (64,64)),
                        (resource.RLIMIT_CORE, (0,0))):
        soft, hard = resource.getrlimit(kind)
        cap = lambda old,new: new if old == resource.RLIM_INFINITY else min(old,new)
        hard = cap(hard,bound[1])
        resource.setrlimit(kind,(min(cap(soft,bound[0]),hard),hard))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0) < 15: os.nice(15-os.nice(0))
    report = {"schema":"hepta.owned-encoder.normal-install-result.v1", "passed":False,
              "normal_registration_changed":False, "atomic_replacements":[],
              "created_release_files":[], "science_executed":False, "provider_calls":0,
              "execution_job_or_account_ledger_modified":False, "old_releases_modified":False}
    code = 1
    try:
        need(not ROOT.exists() and not ROOT.is_symlink(), "new installation operation root")
        ROOT.mkdir(mode=0o700)
        CREATED = True
        create(ROOT / "INPUT.json",raw,128<<10)
        config = json.loads(raw)
        preflight, input_value, source = preflight_gate(config)
        create(ROOT / "INSTALL.py",source,262144)
        report["input"] = pin(raw)
        report["actual_preflight"] = config["preflight"]
        report["ROOT_external_H_assertion"] = config["root_full_H_acceptance"]
        bodies, files = stage_sources(preflight,input_value)
        for group in ("job","control","compute"):
            destination = Path(SPEC["prospective_roots"][group])
            need(not destination.exists() and not destination.is_symlink(),
                 "create-only final release still absent")
            destination.mkdir(mode=0o700)
            for name, body in sorted(bodies[group].items()):
                report["created_release_files"].append(
                    write_new(destination / name, body,0o600,destination))
            namespace={p.relative_to(destination).as_posix()
                       for p in destination.rglob("*") if p.is_file() or p.is_symlink()}
            need(namespace == set(bodies[group]),"complete final fixed release namespace")
        check()
        for path, expected in SPEC["current"].items():
            read_whole(path,4<<20,expected,remember=False)
        map_path="/home/qian-qi/.config/hepta-colab/release-map.json"
        launcher="/home/qian-qi/.local/bin/hepta-compute"
        replace_fixed(map_path,files["release-map.json"]["content"].encode(),
                      SPEC["current"][map_path],".release-map-owned-encoder-v1.tmp",0o600,report)
        replace_fixed(launcher,files["hepta-compute"]["content"].encode(),
                      SPEC["current"][launcher],".hepta-compute-owned-encoder-v1.tmp",0o755,report)
        for row in report["created_release_files"]:
            read_whole(row["path"],4<<20,{k:row[k] for k in ("bytes","sha256","git_blob")},remember=False)
        post=[]
        changed={row["path"] for row in report["atomic_replacements"]}
        for path,expected in tuple(READS.items()):
            if path not in changed:
                read_whole(path,max(1,expected["bytes"]),expected,remember=False)
                post.append({"path":path,**expected})
        report["whole_unchanged_postimages"]=post
        report["normal_source_closure"]=SPEC["normal_source_closure"]
        report["passed"]=True
        code=0
    except BaseException as exc:
        report.update(error_type=type(exc).__name__,error=str(exc)[:2048],
                      traceback=traceback.format_exc()[-8192:])
    report.update(cpu_seconds=time.process_time()-START_CPU,
                  wall_seconds=time.monotonic()-START_WALL,checks=len(CHECKS),
                  check_names=list(CHECKS),
                  scope="Actual create-only reviewed normal source registration. No cloud allocation, preparation, science, credential inspection or UNKNOWN replay.")
    if not CREATED:
        print(json.dumps(report,sort_keys=True),flush=True)
        return 1
    check(publish=True)
    result=create(ROOT/"INSTALL_RESULT.json",canonical(report),PUBLICATION_LIMIT)
    manifest=create(ROOT/"INSTALL_MANIFEST.json",canonical({
        "schema":"hepta.owned-encoder.normal-install-manifest.v1","result":result,
        "passed":report["passed"],"normal_registration_changed":report["normal_registration_changed"],
        "atomic_replacements_completed":len(report["atomic_replacements"])}),65536)
    print(json.dumps({"schema":report["schema"],"passed":report["passed"],"exit_code":code,
                     "result":result,"manifest":manifest,
                     "normal_registration_changed":report["normal_registration_changed"],
                     "original_H_terminal_and_full_reception_required":True},sort_keys=True),flush=True)
    check(publish=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
