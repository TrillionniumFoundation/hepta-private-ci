"""Native compile and isolated functional preflight; never registers or dispatches."""
import contextlib
import copy
import hashlib
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import pwd
import re
import resource
import stat
import sys
import time
import traceback

SPEC = json.loads("{\"schema\":\"hepta.owned-encoder.native-preflight.v1\",\"root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-owned-encoder-native-preflight-v1\",\"python\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python\",\"prefix\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv\",\"current\":{\"/home/qian-qi/.config/hepta-colab/release-map.json\":{\"bytes\":31623,\"sha256\":\"a9dff92c0a9d07a4230fbad530b37bdedb4c4ae4a0bee8e2258865c34cfe2459\",\"git_blob\":\"545fd67b238790e8fcf283c68099508cf8b270f1\"},\"/home/qian-qi/.local/bin/hepta-compute\":{\"bytes\":475,\"sha256\":\"0177f70b64a7209d8381f2bd34062b8a2545b314194d94cf94d18954784a9325\",\"git_blob\":\"77a9d43229e2709a7ce5d6ca2fb9089f2ebb2570\"},\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/bootstrap_fixed.py\":{\"bytes\":4469,\"sha256\":\"d7dba3018a8b877070fd174c04ab95100e0e72a864c0c6ff5cd49ec5905cc2f2\",\"git_blob\":\"a4e3f8365e483b95ff4dbc63dc559c1f85963139\"},\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/runtime-files.json\":{\"bytes\":2150,\"sha256\":\"dcac67d24f9ae375f7d3df074e1907e8b8c7f3f5cc893e8cec008f6fa106cd5e\",\"git_blob\":\"774a440dfbcea21a6ee9d9136a22a362665eb8c1\"},\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/hepta_compute_base.py\":{\"bytes\":125670,\"sha256\":\"357a695eec57a5b324ead1b6e69eaed1e934c0aeb0af537670e7728d16fe84d4\",\"git_blob\":\"b58eca89d3f04cb4e65630952745d46cc35a6af2\"},\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/resource_profiles.py\":{\"bytes\":8652,\"sha256\":\"fc664542ce0db61828506a24d700295cc0a386518eb271bdf36201af6aba6b45\",\"git_blob\":\"e587dc4ff2334c4b85d4b13b41f4b85bf84addf8\"}},\"new_files\":{\"colab_private_owned_encoder.py\":{\"bytes\":149178,\"sha256\":\"fa49986624c5ebe344a9c3cdfacd53f25f114b78e217dde774221e7cdf171276\",\"git_blob\":\"8c65ad81dc81dc64bce1ed4c3a7c8ec41a4111c2\"},\"resource_profiles.py\":{\"bytes\":14926,\"sha256\":\"c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa\",\"git_blob\":\"0aa43c9a0546e9af93dc305321cdd89f974dd88d\"},\"hepta_colab.py\":{\"bytes\":65895,\"sha256\":\"88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c\",\"git_blob\":\"09984c66cc55146ce015c6ded43a2aed1fc3666b\"},\"remote_runner.py\":{\"bytes\":42920,\"sha256\":\"80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171\",\"git_blob\":\"f4ebc60200a783d33832bcfda1840b44554db640\"},\"hepta_compute_base.py\":{\"bytes\":129455,\"sha256\":\"2597572457a16ad527cb274c399a0e97c5374500b059f42794b355a8e14101e2\",\"git_blob\":\"f88d84af0606e27a3fbbbcee36c0a72538c9828f\"},\"hepta_compute_adoption.py\":{\"bytes\":27201,\"sha256\":\"81da653d820443ee6418162c770e46d8eaee8a4b4f8395b59cc46b12c76348b1\",\"git_blob\":\"bb0cc36645653b13ab08c97f8e29eadfb7468f25\"},\"stage_registered_runner.py\":{\"bytes\":10465,\"sha256\":\"4d4a488992efe7c00b37d9471d96525452e6afe0a6633d90e11b74bf0d418cc0\",\"git_blob\":\"da15121a5863df578112791c3abcbb947fbd16f4\"},\"bootstrap_fixed.py\":{\"bytes\":4514,\"sha256\":\"563542d71c7399bedc9af7d64cc80d790c1029f34c20cded4286857c7cdcc54b\",\"git_blob\":\"0ff0f785010c36d49b713737298cb172ae5f4154\"},\"hepta-compute\":{\"bytes\":461,\"sha256\":\"53c8c160584a8202dcafc38a26d29cdc1ecb10c1948398d2edd0bb4280a9062a\",\"git_blob\":\"e3d3f392668d9809f24522c374e1c98e62ae1181\"},\"release-map.json\":{\"bytes\":34368,\"sha256\":\"a827b61cfd05f32e22048748db6ff47412a7376f530cea4e096fd0d8f43e90fd\",\"git_blob\":\"2887bd2bc773df0dcaf1eb1b34b1ec5c84081ca4\"},\"runtime-files.json\":{\"bytes\":2355,\"sha256\":\"0518a1a576141e6fda83901641375e5b8463feb9b1f8bb6b0abc1939661440f0\",\"git_blob\":\"bc54122d3dfa6cc5e9d36a97fdccd8b7d2693014\"},\"colab_private_cpu600.py\":{\"bytes\":16064,\"sha256\":\"1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9\",\"git_blob\":\"7dfc46383a95cda29484389d8e92272595398c69\"},\"encoder_credit_shard.py\":{\"bytes\":28629,\"sha256\":\"7cbb6e016b0294cb69d280ef90cc17c74405490ecd051b7b7acd6b3c4ace8db5\",\"git_blob\":\"942b2db68fa698ecd809e2251f349feabe3ab948\"}},\"copy_plan\":{\"job\":{\"root\":\"/home/qian-qi/.hepta-colab-releases/private-upload-chunk256-a467-v1\",\"files\":{\"account_launcher.py\":\"6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b\",\"authorize_colab.py\":\"2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9\",\"colab_private_protocol.py\":\"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae\",\"launch_authorization.py\":\"67141c1be3cf7bf6015def09406c5661d294338352033844ce749d093230add8\",\"manage_colab.py\":\"a5ab4f50ff4d1d96240339b39ebc70ebcaa12792e18924d5580053106a71b2a6\",\"release_dispatcher.py\":\"17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264\",\"stage_control.py\":\"8b200043d98b94beb6465bec4b1c4ac10bc1384c47746ece100766c775a5d955\",\"stage_observation.py\":\"80b74b7220da7dd75a63f033fd695d2eab8bd32787c40f516c009ca69cb44825\",\"stage_phase_receipts.py\":\"0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4\",\"stage_upload_diagnostics.py\":\"16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5\",\"stale_bound_contract.py\":\"bd8a835d662add2459ededdcb68a8abe04390173dd16cdd06f3d142c86654f16\",\"stale_bound_current.py\":\"32b83e6386073fd75334dc3f8e4c0ccb6052f1e8b60e62d226fc0889f71566ad\",\"stale_bound_legacy.py\":\"56b681862470d62e285a7eeae31083327bd9d05359ca30767f6e5c4951614708\",\"stale_bound_v5.py\":\"cc3ae5a4ffee79ace9b0337054860b60216f0509e4a109a463d8506374ca9127\"}},\"control\":{\"root\":\"/home/qian-qi/.hepta-colab-releases/private-stage-absence-observation-v369\",\"files\":{\"account_launcher.py\":\"6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b\",\"authorize_colab.py\":\"2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9\",\"colab_private_protocol.py\":\"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae\",\"launch_authorization.py\":\"67141c1be3cf7bf6015def09406c5661d294338352033844ce749d093230add8\",\"manage_colab.py\":\"1d7154e7efc6c751945e911ec458d2b972b4291be9280e489b278fe9696a3ae1\",\"release_dispatcher.py\":\"17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264\",\"stage_absence_backend.py\":\"a5972d1c568a5a23b6e1b08bad7bfd1c8453bef03b727dc32d478862b979ff30\",\"stage_absence_contract.py\":\"fab7630b6d324d8493488a43250d5152d5bba3b8fdcaccc46b1a0f74923704aa\",\"stage_absence_control.py\":\"ac1c18256cd09408003351b3b89874d26b1f9b708f3634c58275c87de62ca70f\",\"stage_continuation.py\":\"a0b1fcc278296b05a7ae1ec508b3109e9973ae27292107adee9d9efa79540084\",\"stage_control.py\":\"8b200043d98b94beb6465bec4b1c4ac10bc1384c47746ece100766c775a5d955\",\"stage_failure_evidence.py\":\"93ebbb4d7290206e3f3ea7aa813af1c6f2a93e63882a2550e0b5cc52b22379df\",\"stage_observation.py\":\"80b74b7220da7dd75a63f033fd695d2eab8bd32787c40f516c009ca69cb44825\",\"stage_phase_receipts.py\":\"0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4\",\"stage_upload_diagnostics.py\":\"16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5\",\"stale_bound_contract.py\":\"bd8a835d662add2459ededdcb68a8abe04390173dd16cdd06f3d142c86654f16\",\"stale_bound_current.py\":\"32b83e6386073fd75334dc3f8e4c0ccb6052f1e8b60e62d226fc0889f71566ad\",\"stale_bound_legacy.py\":\"56b681862470d62e285a7eeae31083327bd9d05359ca30767f6e5c4951614708\",\"stale_bound_v5.py\":\"cc3ae5a4ffee79ace9b0337054860b60216f0509e4a109a463d8506374ca9127\"}},\"compute\":{\"root\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369\",\"files\":{\"adoption_controller.py\":\"ec9e06f78918eb693baba96ab70054144eab5e028a9bcfc57ecdfb1167cda231\",\"adoption_security.py\":\"dda6481d27311a609de03c54860f4111afbcf0d16dbe5c9a0981db3d65e9e295\",\"colab_private_protocol.py\":\"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae\",\"cpu08_registered_target.json\":\"7ffa1a9190f961b50e7ad95c3c70981eb7298e16a8c490f95ba1c34d044451ea\",\"hepta_compute_batch.py\":\"8d08f161857ef4e5297a7b83de3e5fba8321421b19812bb73ba1db0cfc0ea050\",\"hepta_kaggle_adoption.py\":\"6d7be23d39f7379636ba8e231bae71c1587958d3b2febc7f67580bc3d863ae14\",\"kaggle_adoption_target.py\":\"0e9463facb2ec917bf862876a21d4a3f6bc12fb9e1708f600c643750a359773a\",\"kaggle_bound_target.py\":\"e108eb4de3f1387f2ebd9d5f058af627be18936640917b08883ec4bb444315ab\",\"kaggle_jobs.py\":\"b3611eeef6624952ac0ec6b655e08dcb2ef9b757f12229dc16e060dcd4a14931\",\"kaggle_transport.py\":\"99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c\",\"mac_sign_adoption.py\":\"b5ddaa97bafd3250405feca9b635005dfdd42aa7f5dba776165acc956c38b753\",\"register_mac_authority.py\":\"28e1288be7ec1157112c13381073465d4485b9ba2b7f12f4f7de980a9e96ef4e\",\"reservation_retirement.py\":\"18d13c75f9cc3b99457fec040307bc0b9244408769ee8136964d93edb54b4b67\",\"stage_absence_contract.py\":\"fab7630b6d324d8493488a43250d5152d5bba3b8fdcaccc46b1a0f74923704aa\",\"stage_absence_router.py\":\"2a71f3ffabdffd7d17afb20564b37cd66528cec01e9564380d6fba54ec3c38d7\",\"stage_failure_evidence.py\":\"93e54c2b8734cf6be0439e2a3dae07b925958ec6913113aaa0fdb4a99362249d\",\"stage_phase_receipts.py\":\"0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4\",\"trusted/account_launcher.py\":\"4ac7d361f11f7712154f39d23ae924b1e4805238afd084cf477f436e443bb5f4\"}}},\"prospective_roots\":{\"job\":\"/home/qian-qi/.hepta-colab-releases/private-owned-encoder-v1\",\"control\":\"/home/qian-qi/.hepta-colab-releases/private-owned-encoder-control-v1\",\"compute\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/v20-private-owned-encoder-v1\"}}")

START_CPU, START_WALL = time.process_time(), time.monotonic()
ROOT = Path(SPEC["root"])
READS, CHECKS, DENIED_EXTERNAL, COMPILED = {}, [], [], []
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


def reject(name, operation, expected_type=Exception, code=None):
    try:
        operation()
    except expected_type as error:
        if code is not None:
            need(getattr(error, "code", str(error)) == code,
                 name + " exact rejection code")
        CHECKS.append(name)
        return
    raise ValueError(name + " was wrongly accepted")


def import_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def deny_external(event, args):
    forbidden = event.startswith("socket.") or event in {
        "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
        "os.fork", "os.forkpty"}
    def local(value):
        if not isinstance(value, (str, bytes, os.PathLike)):
            return True
        path = Path(os.fsdecode(value)).absolute()
        return path.is_relative_to(ROOT)
    if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        path = str(Path(os.fsdecode(args[0])).absolute())
        if (("/.config/hepta-" in path and path != "/home/qian-qi/.config/hepta-colab/release-map.json")
                or "/.local/state/hepta-" in path):
            forbidden = True
        flags = args[2] if len(args) > 2 else 0
        if type(flags) is int and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            forbidden = forbidden or not local(args[0])
    if event in {"os.mkdir", "os.rmdir", "os.remove", "os.chmod", "os.chown"} and args:
        forbidden = forbidden or not local(args[0])
    if event in {"os.rename", "os.link"} and len(args) >= 2:
        forbidden = forbidden or not local(args[0]) or not local(args[1])
    if event == "os.symlink" and len(args) >= 2:
        # The portable-Python fixture exercises exactly lib64 -> lib.
        link = Path(os.fsdecode(args[1])).absolute()
        forbidden = (forbidden or os.fsdecode(args[0]) != "lib" or link.name != "lib64"
                     or ".." in link.parts or not local(link) or not local(link.parent / "lib"))
    if forbidden:
        DENIED_EXTERNAL.append(event)
        raise RuntimeError("preflight_external_effect_forbidden")


def prepare(raw, envelope):
    global CREATED
    need(set(envelope) == {"schema", "source", "files"}
         and envelope["schema"] == SPEC["schema"], "exact source preflight envelope")
    need(set(envelope["files"]) == set(SPEC["new_files"]), "complete new source bundle")
    orig = sys.orig_argv
    need(orig.count("-c") == 1 and "-I" in orig[:orig.index("-c")]
         and "-B" in orig[:orig.index("-c")], "isolated no-bytecode actual entry")
    source = orig[orig.index("-c") + 1].encode()
    need(pin(source) == envelope["source"], "actual complete preflight source")
    need(sys.executable == SPEC["python"] and str(Path(sys.prefix)) == SPEC["prefix"],
         "actual configured compute SDK interpreter")
    need(os.getuid() == os.geteuid() != 0
         and pwd.getpwuid(os.geteuid()).pw_dir == "/home/qian-qi",
         "configured nonroot host account")
    for path, expected in SPEC["current"].items():
        read_whole(path, 4 << 20, expected)
    for path in SPEC["prospective_roots"].values():
        need(not Path(path).exists() and not Path(path).is_symlink(),
             "prospective live release still absent")
    need(not ROOT.exists() and not ROOT.is_symlink(), "fresh preflight root")
    ROOT.mkdir(mode=0o700)
    CREATED = True
    create(ROOT / "INPUT.json", raw, 1 << 20)
    create(ROOT / "PREFLIGHT.py", source, 262144)
    payloads = {}
    for name, expected in SPEC["new_files"].items():
        row = envelope["files"][name]
        need(set(row) == {"content", "bytes", "sha256", "git_blob"}
             and {key: row[key] for key in expected} == expected,
             "fixed complete prospective source descriptor")
        body = row["content"].encode()
        need(pin(body) == expected, "fixed complete prospective source bytes")
        payloads[name] = body
    new_map = json.loads(payloads["release-map.json"])
    runtime = json.loads(payloads["runtime-files.json"])
    original_map = json.loads(read_whole("/home/qian-qi/.config/hepta-colab/release-map.json"))
    original_runtime = json.loads(read_whole(
        "/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/runtime-files.json"))
    common = ("colab_private_cpu600.py", "colab_private_owned_encoder.py", "resource_profiles.py", "hepta_colab.py",
              "remote_runner.py", "stage_registered_runner.py")
    staged = {}
    for group in ("job", "control", "compute"):
        directory = ROOT / "staged" / group
        directory.mkdir(mode=0o700, parents=True)
        staged[group] = directory
        plan = SPEC["copy_plan"][group]
        for name, digest in plan["files"].items():
            raw_source = read_whole(Path(plan["root"]) / name, expected={"sha256": digest})
            create(directory / name, raw_source)
        additions = common if group != "compute" else (
            "colab_private_cpu600.py", "colab_private_owned_encoder.py", "resource_profiles.py", "hepta_compute_base.py",
            "hepta_compute_adoption.py")
        for name in additions:
            create(directory / name, payloads[name])
        if group == "compute":
            create(directory / "bootstrap_fixed.py", payloads["bootstrap_fixed.py"])
            create(directory / "runtime-files.json", payloads["runtime-files.json"])
    create(ROOT / "fixtures/encoder_credit_shard.py", payloads["encoder_credit_shard.py"])
    compile(payloads["encoder_credit_shard.py"], "<frozen-scientific-driver-not-executed>", "exec", dont_inherit=True)
    COMPILED.append({"group": "fixture-source", "relative": "encoder_credit_shard.py", **pin(payloads["encoder_credit_shard.py"])})
    for name in ("release-map.json", "hepta-compute"):
        create(ROOT / "prospective" / name, payloads[name])
    old_dir = ROOT / "old_source"
    create(old_dir / "hepta_compute_base.py", read_whole(
        "/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/hepta_compute_base.py"))
    create(old_dir / "resource_profiles.py", read_whole(
        "/home/qian-qi/.hepta-kaggle-adoption-releases/v18-private-stage-absence-observation-v369/resource_profiles.py"))
    for group, directory in staged.items():
        for path in sorted(directory.rglob("*.py")):
            body = read_whole(path)
            compile(body, str(path), "exec", dont_inherit=True)
            COMPILED.append({"group": group, "relative": path.relative_to(directory).as_posix(), **pin(body)})
    for path in sorted(old_dir.glob("*.py")):
        compile(read_whole(path), str(path), "exec", dont_inherit=True)
    need(len(COMPILED) >= 50, "complete three-directory native Python compilation")
    sys.addaudithook(deny_external)
    sys.path[:0] = [str(staged["compute"]), str(staged["job"]), str(staged["control"])]
    return staged, payloads, original_map, new_map, original_runtime, runtime


def fixture_evaluation(**kwargs):
    return {"schema": "explicit-native-preflight-fixture-not-cloud-observation",
            "candidates": [{"provider": "colab", "account": "qiqian",
                            "account_identity_sha256": "a" * 64,
                            "ready": True, "authenticated": True, "blockers": []}],
            "actual_cloud_observation": False}


def make_router(module, state, base):
    instance = module.Router.__new__(module.Router)
    instance.home = ROOT / "fixture_home"
    instance.store = base.Store(state)
    instance.evaluate = fixture_evaluation
    class NoLauncher:
        def call(self, *args, **kwargs):
            raise RuntimeError("preflight_launcher_forbidden")
    instance.launcher = NoLauncher()
    return instance


def make_fixture(base, label):
    directory = ROOT / "fixtures" / label
    directory.mkdir(mode=0o700, parents=True)
    body = b"read-only synthetic preflight input\n"
    row = create(directory / "INPUT.txt", body)
    code = b"print('preflight-only-not-executed')\n"
    source = create(directory / "science.py", code)
    manifest = {"schema": "hepta-private-input-manifest-v1", "owning_task": label,
                "is_private": True, "license_name": "Proprietary",
                "total_bytes": len(body),
                "files": [{"name": "INPUT.txt", "path": row["path"],
                           "bytes": len(body), "sha256": row["sha256"]}]}
    mf = create(directory / "PRIVATE_INPUTS.json", canonical(manifest))
    return Path(source["path"]), Path(mf["path"]), manifest, code

def run_existing_functional(staged, payloads, old_map, new_map, old_runtime, runtime):
    check()
    base = importlib.import_module("hepta_compute_base")
    adoption = importlib.import_module("hepta_compute_adoption")
    profiles = importlib.import_module("resource_profiles")
    private60 = importlib.import_module("colab_private_protocol")
    private600 = importlib.import_module("colab_private_cpu600")
    adapter = importlib.import_module("hepta_colab")
    remote = import_path("_private600_remote_preflight", staged["job"] / "remote_runner.py")
    dispatcher = import_path("_private600_dispatcher_preflight", staged["control"] / "release_dispatcher.py")
    old_profiles = import_path("_private600_old_profiles", ROOT / "old_source/resource_profiles.py")
    old_base = import_path("_private600_old_base", ROOT / "old_source/hepta_compute_base.py")
    old_base.resources = old_profiles
    need(base.VERSION == "0.1.11-private-owned-encoder-v1", "native new router imported")
    need(private60.PROCESS_PROFILE["cpu_soft_seconds"] == 45
         and private60.PROCESS_PROFILE["cpu_hard_seconds"] == 46
         and private60.PROCESS_PROFILE["address_space_bytes"] == 1 << 30
         and private600.PROCESS_PROFILE["cpu_soft_seconds"] == 550
         and private600.PROCESS_PROFILE["cpu_hard_seconds"] == 560
         and private600.PROCESS_PROFILE["address_space_bytes"] == 16 << 30,
         "native separate immutable process profiles")
    need(profiles.contract(profiles.LEGACY) == old_profiles.contract(old_profiles.LEGACY)
         and profiles.contract(profiles.RESEARCH) == old_profiles.contract(old_profiles.RESEARCH)
         and profiles.contract(profiles.PUBLIC_ML) == old_profiles.contract(old_profiles.PUBLIC_ML),
         "all original public and legacy contracts exact")
    c600 = profiles.contract(profiles.PRIVATE_CPU600)
    need(c600["limits"] == {"max_wall_seconds": 600, "max_artifact_bytes": 96 << 20,
                           "max_output_bytes": 8 << 20, "max_work_file_bytes": 4 << 20},
         "native closed private600 resource contract")
    cli = ["plan", "--request-id", "fixture-private600", "--source", "/tmp/not-executed.py",
           "--provider", "colab", "--account", "qiqian", "--accelerator", "cpu",
           "--timeout", "600", "--private-input-manifest", "/tmp/not-opened.json",
           "--colab-resource-profile", profiles.PRIVATE_CPU600,
           "--colab-private-inputs-cpu600-v1"]
    args = base.parser().parse_args(cli)
    need(args.colab_private_inputs_cpu600_v1 is True
         and args.colab_private_inputs_v1 is False and args.timeout == 600,
         "real base parser new private600 flag")
    adoption_args = adoption.parser().parse_args(cli)
    need(adoption_args.colab_private_inputs_cpu600_v1 is True
         and adoption_args.colab_private_inputs_v1 is False,
         "real normal adoption parser new private600 flag")
    legacy_cli = ["plan", "--request-id", "fixture-private60", "--source", "/tmp/not-executed.py",
                  "--provider", "colab", "--account", "qiqian", "--accelerator", "cpu",
                  "--timeout", "60", "--private-input-manifest", "/tmp/not-opened.json",
                  "--colab-private-inputs-v1"]
    args = adoption.parser().parse_args(legacy_cli)
    need(args.colab_private_inputs_v1 is True and args.colab_private_inputs_cpu600_v1 is False
         and args.colab_resource_profile is None, "real normal parser retained old flag")
    with contextlib.redirect_stderr(io.StringIO()):
        reject("real parser forbids invented resource profile", lambda:
               base.parser().parse_args(cli[:cli.index("--colab-resource-profile") + 1]
                                        + ["caller-numeric-limits"]), SystemExit)
    need(profiles.validate_router_request(None, "colab", "fixture", True, False) == {},
         "native absent selector preserves old request fields")
    positive_fields = profiles.validate_router_request(profiles.PRIVATE_CPU600, "colab", "fixture", False, True)
    need(positive_fields == {"colab_resource_profile": profiles.PRIVATE_CPU600,
                             "colab_resource_contract": c600},
         "native explicit private600 request pairing")
    reject("native flags conflict", lambda: profiles.validate_router_request(
        profiles.PRIVATE_CPU600, "colab", "fixture", True, True), profiles.ResourceProfileError)
    reject("native public private inputs rejected", lambda: profiles.validate_router_request(
        profiles.PUBLIC_ML, "colab", "fixture", True, False), profiles.ResourceProfileError)
    reject("native private600 requires manifest", lambda: profiles.validate_router_request(
        profiles.PRIVATE_CPU600, "colab", None, False, True), profiles.ResourceProfileError)
    reject("native private600 requires explicit provider", lambda: profiles.validate_router_request(
        profiles.PRIVATE_CPU600, None, "fixture", False, True), profiles.ResourceProfileError)
    reject("native private600 requires dedicated flag", lambda: profiles.validate_router_request(
        profiles.PRIVATE_CPU600, "colab", "fixture", False, False), profiles.ResourceProfileError)
    reject("native private600 forbids public selector", lambda: profiles.validate_router_request(
        profiles.PUBLIC_ML, "colab", "fixture", False, True), profiles.ResourceProfileError)

    old_source, old_mf, _, fixture_code = make_fixture(base, "preflight-private60")
    common = dict(provider="colab", account="qiqian", accelerator="cpu",
                  wall_seconds=60, artifacts=("FIXTURE_RESULT.json",),
                  private_input_manifest=old_mf, colab_private_inputs_v1=True)
    old_router = make_router(old_base, ROOT / "fixture_state/old-base", old_base)
    new_router = make_router(base, ROOT / "fixture_state/new-base", base)
    old_record = old_router.plan("preflight-private60", old_source, **common)
    new_old_record = new_router.plan("preflight-private60", old_source, **common)
    need(old_record["intent"] == new_old_record["intent"]
         and old_record["digest"] == new_old_record["digest"]
         and new_old_record["intent"]["colab_private_input_protocol"]["schema"] == private60.SCHEMA,
         "real old versus new private60 whole durable intent and digest")
    need("colab_resource_profile" not in new_old_record["intent"]
         and "colab_private_inputs_cpu600_v1" not in new_old_record["intent"],
         "old intent contains no added default fields")

    source, mf_path, _, _ = make_fixture(base, "preflight-private600")
    options = dict(provider="colab", account="qiqian", accelerator="cpu",
                   wall_seconds=600, artifacts=("FIXTURE_RESULT.json",),
                   private_input_manifest=mf_path,
                   colab_resource_profile=profiles.PRIVATE_CPU600,
                   colab_private_inputs_cpu600_v1=True)
    router = make_router(adoption, ROOT / "fixture_state/new-adoption", base)
    record = router.plan("preflight-private600", source, **options)
    need(record["state"] == "PLANNED" and record["effects"] == {}
         and record["receipts"] == {}
         and record["intent"]["colab_private_input_protocol"]["schema"] == private600.SCHEMA
         and record["intent"]["colab_private_input_protocol"]["protocol_sha256"]
             == SPEC["new_files"]["colab_private_cpu600.py"]["sha256"],
         "actual normal Router.plan private600 no dispatch")
    need(set(record["intent"]["artifacts"]) ==
         {"FIXTURE_RESULT.json", private600.ATTESTATION, private600.RESOURCE_ATTESTATION},
         "actual normal plan injects both fixed managed artifacts")
    need(profiles.router_contract(record["intent"], provider="colab") == c600
         and profiles.allocation_arguments(record["intent"]) ==
             ["--resource-profile", profiles.PRIVATE_CPU600],
         "actual normal plan-to-allocation resource argument")
    same_record = router.plan("preflight-private600", source, **options)
    need(same_record["digest"] == record["digest"] and same_record["state"] == "PLANNED",
         "same local plan is immutable and has no dispatch")
    reject("native original plan key cannot change intent", lambda:
           router.plan("preflight-private600", source, **(options | {"artifacts": ("OTHER.json",)})),
           base.RouterError, "REQUEST_INTENT_CONFLICT")
    reject("native private600 wrong timeout rejected", lambda:
           router.plan("preflight-private600", source, **(options | {"wall_seconds": 60})),
           base.RouterError, "COLAB_PRIVATE_EXPLICIT_CPU_PROFILE_REQUIRED")
    reject("native private600 GPU rejected", lambda:
           router.plan("preflight-private600", source, **(options | {"accelerator": "T4"})),
           base.RouterError, "COLAB_PRIVATE_EXPLICIT_CPU_PROFILE_REQUIRED")
    reject("native both private flags rejected", lambda:
           router.plan("preflight-private600", source, **(options | {"colab_private_inputs_v1": True})),
           base.RouterError, "PRIVATE_PROTOCOL_FLAGS_CONFLICT")

    binding = {"task_id": record["request_id"], "intent_sha256": record["digest"],
               "account_identity_sha256": record["account_identity_sha256"]}
    declaration, archive = private600.snapshot(mf_path,
        record["intent"]["private_input_manifest_sha256"], binding)
    need(private600.router_contract_matches(record, declaration),
         "real actual tiny archive normal router-to-adapter declaration")
    need(adapter.private_protocol_module(declaration) is private600
         and base.private_protocol_module(declaration) is private600,
         "actual router and adapter select only new immutable module")
    reject("native unknown protocol schema rejected", lambda:
           adapter.private_protocol_module(declaration | {"schema": "arbitrary"}),
           ValueError)
    profile = adapter.Profile(name="preflight", session_name="preflight",
        state_file=str(ROOT / "fixtures/auth-state-not-opened.json"),
        endpoint="https://preflight.invalid/", kernel_id="fixture-kernel", session_id="fixture-session",
        max_wall_seconds=600, max_artifact_bytes=96 << 20, max_output_bytes=8 << 20,
        expected_account_email="preflight@example.invalid", resource_contract=c600)
    need(profiles.profile_resource_contract(profile) == c600,
         "actual Profile validates private600 tuple")
    profiles.require_private_profile(profile, declaration)
    CHECKS.append("actual private600 Profile and declaration admitted")
    public_profile = adapter.Profile(name="preflight-public", session_name="preflight",
        state_file=str(ROOT / "fixtures/public-auth-not-opened.json"),
        endpoint="https://preflight.invalid/", kernel_id="fixture-kernel-public", session_id="fixture-session",
        resource_contract=profiles.contract(profiles.PUBLIC_ML))
    reject("actual adapter public profile cannot carry private600", lambda:
           profiles.require_private_profile(public_profile, declaration), profiles.ResourceProfileError)
    old_profile = adapter.Profile(name="preflight-old", session_name="preflight",
        state_file=str(ROOT / "fixtures/old-auth-not-opened.json"),
        endpoint="https://preflight.invalid/", kernel_id="fixture-kernel-old", session_id="fixture-session")
    reject("actual adapter default profile cannot carry private600", lambda:
           profiles.require_private_profile(old_profile, declaration), profiles.ResourceProfileError)
    reject("actual adapter private600 cannot carry old protocol", lambda:
           profiles.require_private_profile(profile, {"schema": private60.SCHEMA}),
           profiles.ResourceProfileError)
    ledger = adapter.Ledger(ROOT / "fixture_adapter_ledger")
    artifact_names = ("FIXTURE_RESULT.json", private600.ATTESTATION, private600.RESOURCE_ATTESTATION)
    job = ledger.submit(profile, "preflight-only-one", fixture_code.decode(),
                        artifacts=artifact_names, wall_seconds=600,
                        private_snapshot=(declaration, archive))
    need(job["state"] == "queued" and job["submit_attempts"] == 0
         and job["private_input"]["contract"] == declaration,
         "actual adapter ledger submit carries new private contract without cloud action")
    same_job = ledger.submit(profile, "preflight-only-one", fixture_code.decode(),
                             artifacts=artifact_names, wall_seconds=600,
                             private_snapshot=(declaration, archive))
    need(same_job["job_id"] == job["job_id"] and same_job["submit_attempts"] == 0,
         "actual adapter duplicate submit preserves original job")
    reject("actual adapter key payload conflict", lambda:
           ledger.submit(profile, "preflight-only-one", fixture_code.decode() + "# changed",
                         artifacts=artifact_names, wall_seconds=600,
                         private_snapshot=(declaration, archive)), adapter.Conflict)
    need(ledger.claim(job["job_id"]) is True and ledger.claim(job["job_id"]) is False,
         "actual ledger permits exactly one claim")
    ledger.problem(job["job_id"], "preflight-synthetic-unknown")
    unknown = ledger.get(job["job_id"])
    need(unknown["state"] == "unknown" and unknown["submit_attempts"] == 1,
         "actual ledger retains uncertain claimed effect")
    reject("actual unknown session blocks another submit", lambda:
           ledger.submit(profile, "preflight-only-two", fixture_code.decode(),
                         artifacts=artifact_names, wall_seconds=600,
                         private_snapshot=(declaration, archive)), adapter.SessionBusy)
    need(ledger.claim(job["job_id"]) is False,
         "actual unknown original job cannot be reclaimed")
    need(DENIED_EXTERNAL == [], "no attempted external operation during ledger tests")

    identity = {"job_id": job["job_id"], "payload_sha256": job["payload_sha256"],
                "endpoint": profile.endpoint, "kernel_id": profile.kernel_id,
                "session_id": profile.session_id}
    payload = identity | {"private_inputs": declaration, "wall_seconds": 600,
                          "max_artifact_bytes": 96 << 20, "max_output_bytes": 8 << 20,
                          "max_work_file_bytes": 4 << 20, "resource_contract": c600,
                          "phase_capture": job["private_input"]["phase_capture"],
                          "code_sha256": job["code_sha256"]}
    bootstrap = private600.child_bootstrap(payload, ROOT / "fixtures", ROOT / "fixtures")
    compile(bootstrap, "<new-private600-generated-child>", "exec", dont_inherit=True)
    old_bootstrap = private60.child_bootstrap(
        payload | {"private_inputs": {"process_profile": private60.PROCESS_PROFILE}},
        ROOT / "fixtures", ROOT / "fixtures")
    compile(old_bootstrap, "<unchanged-private60-generated-child>", "exec", dont_inherit=True)
    need('sys.argv=[sys.argv[1]]' in bootstrap
         and 'os.umask(0o077)' in bootstrap
         and '"HF_HUB_OFFLINE"' in bootstrap,
         "actual new generated bootstrap compiles with zeroargv private offline contract")
    CHECKS.append("actual old generated private60 bootstrap compiles unchanged")
    need(remote._hepta_validate_resources(payload) == c600,
         "actual remote runner accepts only closed private600 resource tuple")
    capture = remote._hepta_phase_capture(payload)
    transport = remote._hepta_chunk_transport_context(payload, capture)
    need(transport["private_protocol_sha256"] == declaration["protocol_sha256"]
         and transport["automatic_chunk_retry"] is False
         and transport["whole_archive_readback_required"] is True
         and transport["chunk_bytes"] == 1 << 18,
         "actual remote transport source binding and complete original chunk contract")
    reject("actual remote cannot raise FSIZE through resource payload", lambda:
           remote._hepta_validate_resources(payload | {"max_work_file_bytes": 1 << 30}),
           ValueError)
    reject("actual remote cannot accept public private mixing", lambda:
           remote._hepta_validate_resources(payload | {"resource_contract": profiles.contract(profiles.PUBLIC_ML)}),
           ValueError)
    reject("actual remote cannot exchange private protocol source", lambda:
           remote._hepta_validate_resources(payload | {"private_inputs": declaration | {"protocol_sha256": "0" * 64}}),
           ValueError)
    receipt = {"resource_contract": c600, "phase": "bound",
               "bound_resource_contract_sha256": c600["sha256"]}
    profiles.verify_router_receipt(record["intent"], receipt, stage="bind")
    CHECKS.append("actual normal bound resource receipt accepted")
    reject("actual bound resource digest required", lambda:
           profiles.verify_router_receipt(record["intent"], receipt | {"bound_resource_contract_sha256": "0" * 64}, stage="bind"),
           profiles.ResourceProfileError)

    saved = []
    class MemoryStore:
        def save(self, row, event=None):
            saved.append({"state": row["state"], "event": event})
    owner_router = base.Router.__new__(base.Router)
    owner_router.store = MemoryStore()
    original = copy.deepcopy(record)
    original["effects"] = {"allocate": {"status": "started"}}
    original["receipts"] = {"allocate": {}}
    owned = {"phase": "runtime_ready", "key": record["provision_key"],
             "owned_runtime": True, "runtime_submit_attempts": 1,
             "endpoint": "https://preflight.invalid/"}
    need(owner_router.require_colab_ownership(copy.deepcopy(original), owned) is True
         and saved == [], "actual normal ownership accepts sole task-owned allocation")
    unowned = {"phase": "runtime_ready", "key": record["provision_key"],
               "owned_runtime": False, "owned_kernel": False,
               "runtime_submit_attempts": 0, "kernel_submit_attempts": 0,
               "endpoint": "https://preflight.invalid/"}
    refused = copy.deepcopy(original)
    need(owner_router.require_colab_ownership(refused, unowned) is False
         and refused["last_error"] == "COLAB_RUNTIME_NOT_TASK_OWNED"
         and refused["state"] == "REJECTED"
         and refused["reservation_disposition"] == "released_not_dispatched",
         "actual original zero-dispatch ownership refusal preserved")
    uncertain = copy.deepcopy(original)
    need(owner_router.require_colab_ownership(uncertain, {"phase": "unknown", "key": record["provision_key"]}) is False
         and uncertain["state"] == "RECONCILIATION_REQUIRED"
         and uncertain["effects"]["allocate"]["status"] == "unknown"
         and uncertain["reservation_disposition"] == "retained_ownership_unconfirmed",
         "actual ambiguous ownership remains UNKNOWN and cannot proceed")
    wrong_key = copy.deepcopy(original)
    need(owner_router.require_colab_ownership(wrong_key, owned | {"key": "other-original-key"}) is False
         and wrong_key["state"] == "RECONCILIATION_REQUIRED",
         "actual other task allocation does not confer ownership")
    need(base.task_owned_colab_allocation(original, owned | {"runtime_submit_attempts": True}) is False,
         "actual bool is not one confirmed allocation")
    need(len(saved) == 3, "actual ownership side effects retained only in explicit fixture store")

    old_resolved = dispatcher._routing_envelope(old_map)
    new_resolved = dispatcher._routing_envelope(new_map)
    need(old_resolved[1] == "private-upload-chunk256-a467-v1"
         and new_resolved[1] == "private-owned-encoder-v1",
         "actual dispatcher validates old and prospective complete schema3 envelopes")
    need(all(new_resolved[0][key] == value for key, value in old_resolved[0].items())
         and old_resolved[4]["job_ids"] == new_resolved[4]["job_ids"]
         and old_resolved[4]["commands"] == new_resolved[4]["commands"]
         and old_resolved[4]["account"] == new_resolved[4]["account"],
         "actual dispatcher keeps every original scientific release and observation scope")
    broken_map = copy.deepcopy(new_map)
    broken_map["observation"]["job_ids"] = ["58791d8a-55ca-4bbc-b6ae-93944afde691"]
    reject("actual dispatcher rejects invented observation-scope rewrite", lambda:
           dispatcher._routing_envelope(broken_map), dispatcher.DispatchError)
    duplicate_map = copy.deepcopy(new_map)
    duplicate_map["original_routing"]["job_registry"]["releases"]["private-owned-encoder-v1"]["runner_sha256"] = \
        old_resolved[0][old_resolved[1]]["runner_sha256"]
    reject("actual dispatcher rejects duplicate or inconsistent scientific runner", lambda:
           dispatcher._routing_envelope(duplicate_map), dispatcher.DispatchError)
    for group, release in (("job", new_resolved[0][new_resolved[1]]),
                           ("control", new_resolved[3])):
        dry = copy.deepcopy(release)
        dry["directory"] = str(staged[group])
        dispatcher._verify_release(dry)
        CHECKS.append("actual whole " + group + " source/interpreter verification on directory-remapped dry run")
    actual_compute = {path.relative_to(staged["compute"]).as_posix()
                      for path in staged["compute"].rglob("*") if path.is_file()}
    need(actual_compute == set(runtime["files"]) | {"runtime-files.json", "bootstrap_fixed.py"},
         "complete actual dry-run compute namespace")
    for name, digest in runtime["files"].items():
        need(pin(read_whole(staged["compute"] / name))["sha256"] == digest,
             "actual compute runtime manifest file " + name)
    need(all(runtime["files"][name] == digest
             for name, digest in old_runtime["files"].items()
             if name not in {"resource_profiles.py", "hepta_compute_base.py", "hepta_compute_adoption.py"}),
         "actual old compute support identities retained")
    need(DENIED_EXTERNAL == [], "native preflight attempted no provider or process launch")
    check()
    return {"schema": "hepta.private600.native-functional-result.v1",
            "passed": True, "test_scope": "real Python parser/functions/SQLite on explicit isolated fixtures",
            "actual_cloud_observation": False, "actual_cloud_dispatch": False,
            "new_private600_plan_intent": record["intent"],
            "same_old_private60_intent": old_record["intent"],
            "resource_contract": c600, "source_bound_chunk_declaration": transport,
            "actual_fixture_ledger": {"one_claim": True, "submit_attempts": unknown["submit_attempts"],
                                     "final_state": unknown["state"], "real_provider_calls": 0},
            "ownership_fixture_states": saved,
            "registration_dry_run": {"old_current": old_resolved[1], "new_current": new_resolved[1],
                                     "retained_original_releases": len(old_resolved[0]),
                                     "live_configuration_changed": False,
                                     "directory_remapped_staging_only": True},
            "provider_environment_prepared": False, "scientific_VJP_executed": False}


def run_owned_functional(staged, payloads):
    """Actual Python functions, isolated explicit fixtures; no provider calls."""
    import signal
    import subprocess
    import tarfile
    import types
    base = importlib.import_module("hepta_compute_base")
    adoption = importlib.import_module("hepta_compute_adoption")
    profiles = importlib.import_module("resource_profiles")
    owned = importlib.import_module("colab_private_owned_encoder")
    private600 = importlib.import_module("colab_private_cpu600")
    adapter = importlib.import_module("hepta_colab")
    remote = import_path("_owned_remote_preflight", staged["job"] / "remote_runner.py")
    need(owned.PROCESS_PROFILE == private600.PROCESS_PROFILE
         and owned.TASK_WALL_SECONDS == 1560
         and owned.PREPARATION_CONTRACT["preparation_wall_seconds"] == 900
         and owned.PREPARATION_CONTRACT["scientific_wall_seconds"] == 600
         and owned.PREPARATION_CONTRACT["reap_and_publication_seconds"] == 60
         and owned.PREPARATION_CONTRACT["observation_seconds"] == 1980,
         "separate preparation900 science600 parent1560 observation1980")
    c_owned = profiles.contract(profiles.PRIVATE_OWNED_ENCODER)
    need(c_owned["limits"] == {"max_wall_seconds": 1560,
             "max_artifact_bytes": 96 << 20, "max_output_bytes": 2 << 20,
             "max_work_file_bytes": 4 << 20}, "actual closed owned resource tuple")
    cli = ["plan", "--request-id", "preflight-owned-encoder",
           "--source", "/tmp/not-executed.py", "--provider", "colab",
           "--account", "qiqian", "--accelerator", "cpu", "--timeout", "1560",
           "--private-input-manifest", "/tmp/not-opened.json",
           "--colab-resource-profile", profiles.PRIVATE_OWNED_ENCODER,
           "--colab-private-owned-encoder-v1"]
    for module in (base, adoption):
        args = module.parser().parse_args(cli)
        need(args.colab_private_owned_encoder_v1 is True
             and args.colab_private_inputs_v1 is False
             and args.colab_private_inputs_cpu600_v1 is False
             and args.timeout == 1560, "actual normal parser owned-only flag")
    need(profiles.validate_router_request(profiles.PRIVATE_OWNED_ENCODER, "colab",
             "fixture", False, False, True) ==
         {"colab_resource_profile": profiles.PRIVATE_OWNED_ENCODER,
          "colab_resource_contract": c_owned}, "actual profile selector dedicated pairing")
    for selector, provider, mf, old60, p600, prep in (
            (profiles.PRIVATE_OWNED_ENCODER, "colab", "x", True, False, True),
            (profiles.PRIVATE_OWNED_ENCODER, "colab", "x", False, True, True),
            (profiles.PRIVATE_OWNED_ENCODER, "colab", None, False, False, True),
            (profiles.PRIVATE_OWNED_ENCODER, "kaggle", "x", False, False, True),
            (profiles.PRIVATE_OWNED_ENCODER, "colab", "x", False, False, False),
            (profiles.PUBLIC_ML, "colab", "x", False, False, True)):
        reject("actual owned selector rejects conflicting or absent authority",
               lambda s=selector,p=provider,m=mf,a=old60,b=p600,c=prep:
               profiles.validate_router_request(s,p,m,a,b,c), profiles.ResourceProfileError)
    task = "preflight-owned-encoder"
    directory = ROOT / "fixtures" / task
    directory.mkdir(mode=0o700)
    rows = []
    for name in sorted(owned.OWNED_INPUT_NAMES):
        value = ("explicit metadata fixture, never scientific input: " + name + "\n").encode()
        row = create(directory / name, value)
        rows.append({"name": name, "path": row["path"],
                     "bytes": len(value), "sha256": row["sha256"]})
    mf = {"schema": "hepta-private-input-manifest-v1", "owning_task": task,
          "is_private": True, "license_name": "Proprietary",
          "total_bytes": sum(row["bytes"] for row in rows), "files": rows}
    mf_path = Path(create(directory / "PRIVATE_INPUTS.json", canonical(mf))["path"])
    source = ROOT / "fixtures/encoder_credit_shard.py"
    science = read_whole(source)
    need(pin(science)["sha256"] == owned.SCIENCE_SOURCE_SHA256,
         "real frozen driver whole bytes staged and compiled but never executed")
    router = make_router(adoption, ROOT / "fixture_state/owned-adoption", base)
    options = dict(provider="colab", account="qiqian", accelerator="cpu",
        wall_seconds=1560, artifacts=("FIXTURE_RESULT.json",),
        private_input_manifest=mf_path, colab_resource_profile=profiles.PRIVATE_OWNED_ENCODER,
        colab_private_owned_encoder_v1=True)
    record = router.plan(task, source, **options)
    need(record["state"] == "PLANNED" and record["effects"] == {}
         and record["receipts"] == {}
         and record["intent"]["colab_private_input_protocol"]["schema"] == owned.SCHEMA
         and record["intent"]["colab_private_input_protocol"]["preparation"] == owned.PREPARATION_CONTRACT
         and record["intent"]["timeout"] == 1560, "actual normal owned Router.plan without dispatch")
    artifact_names = ("FIXTURE_RESULT.json", owned.ATTESTATION, owned.RESOURCE_ATTESTATION,
                      *owned.PREPARATION_ARTIFACTS)
    need(set(record["intent"]["artifacts"]) == set(artifact_names)
         and profiles.router_contract(record["intent"], provider="colab") == c_owned
         and profiles.allocation_arguments(record["intent"]) ==
             ["--resource-profile", profiles.PRIVATE_OWNED_ENCODER],
         "real owned plan binds both preparation and both scientific attestations")
    need(router.plan(task, source, **options)["digest"] == record["digest"],
         "owned same-key local plan immutable")
    for timeout in (600, 1559, 1561):
        reject("actual owned plan refuses altered parent wall",
               lambda t=timeout: router.plan(task, source, **(options | {"wall_seconds": t})),
               base.RouterError)
    reject("actual owned plan forbids old60 flag mixing",
           lambda: router.plan(task, source, **(options | {"colab_private_inputs_v1": True})),
           base.RouterError)
    reject("actual owned plan forbids private600 flag mixing",
           lambda: router.plan(task, source, **(options | {"colab_private_inputs_cpu600_v1": True})),
           base.RouterError)
    wrong_source = Path(create(directory / "not-the-science.py", b"pass\n")["path"])
    reject("actual owned plan refuses arbitrary scientific caller",
           lambda: router.plan(task, wrong_source, **options), base.RouterError)
    binding = {"task_id": task, "intent_sha256": record["digest"],
               "account_identity_sha256": record["account_identity_sha256"]}
    declaration, archive = owned.snapshot(mf_path,
        record["intent"]["private_input_manifest_sha256"], binding)
    need(owned.router_contract_matches(record, declaration)
         and adapter.private_protocol_module(declaration) is owned
         and base.private_protocol_module(declaration) is owned,
         "actual complete owned archive and three-way immutable module routing")
    profile = adapter.Profile(name="owned-preflight", session_name="owned-preflight",
        state_file=str(ROOT / "fixtures/owned-auth-never-opened.json"),
        endpoint="https://preflight.invalid/", kernel_id="synthetic-owned-kernel",
        session_id="synthetic-owned-session", max_wall_seconds=1560,
        max_artifact_bytes=96 << 20, max_output_bytes=2 << 20,
        expected_account_email="preflight@example.invalid", resource_contract=c_owned)
    profiles.require_private_profile(profile, declaration)
    need(profiles.profile_resource_contract(profile) == c_owned,
         "actual owned adapter Profile dedicated tuple")
    ledger = adapter.Ledger(ROOT / "fixture_owned_ledger")
    job = ledger.submit(profile, "owned-preflight-one", science.decode(),
                        artifacts=artifact_names, wall_seconds=1560,
                        private_snapshot=(declaration, archive))
    need(job["submit_attempts"] == 0 and job["state"] == "queued"
         and job["private_input"]["contract"] == declaration,
         "actual owned ledger remains unsubmitted metadata only")
    need(ledger.claim(job["job_id"]) and not ledger.claim(job["job_id"]),
         "actual owned ledger unique claim under fixture")
    ledger.problem(job["job_id"], "explicit-fixture-unknown")
    reject("actual owned UNKNOWN blocks same-session new key",
           lambda: ledger.submit(profile, "owned-preflight-two", science.decode(),
                   artifacts=artifact_names, wall_seconds=1560,
                   private_snapshot=(declaration, archive)), adapter.SessionBusy)
    need(ledger.get(job["job_id"])["state"] == "unknown"
         and ledger.get(job["job_id"])["submit_attempts"] == 1,
         "actual owned UNKNOWN retained without reset")
    identity = adapter.identity(job)
    payload = identity | {"private_inputs": declaration, "wall_seconds": 1560,
        "max_artifact_bytes": 96 << 20, "max_output_bytes": 2 << 20,
        "max_work_file_bytes": 4 << 20, "resource_contract": c_owned,
        "phase_capture": job["private_input"]["phase_capture"],
        "code_sha256": job["code_sha256"], "code": science.decode(),
        "remote_dir": job["remote_dir"], "artifacts": list(artifact_names)}
    need(remote._hepta_validate_resources(payload) == c_owned,
         "actual remote closed1560 profile")
    need(remote._hepta_chunk_transport_context(payload, remote._hepta_phase_capture(payload))[
              "private_protocol_sha256"] == declaration["protocol_sha256"],
         "actual owned multipart source binding unchanged authenticated transport")
    need(owned.contract(payload)[0] == declaration,
         "actual owned contract six inputs code and artifacts")
    for patch in ({"wall_seconds": 600}, {"max_work_file_bytes": 1 << 30},
                  {"resource_contract": profiles.contract(profiles.PUBLIC_ML)}):
        reject("actual owned remote rejects altered numeric or public contract",
               lambda q=patch: remote._hepta_validate_resources(payload | q), ValueError)
    reject("actual owned identity requires proved ASCII domain",
           lambda: owned.contract(payload | {"endpoint": "https://nonascii.invalid/\u00e9"}), ValueError)
    reject("actual owned task path rejects traversal",
           lambda: owned.owned_environment_root("../escape"), ValueError)
    expected_root = "/content/hepta_owned_provider_v1/" + hashlib.sha256(task.encode()).hexdigest()
    need(str(owned.owned_environment_root(task)) == expected_root,
         "actual owned root derives only from exact task identity")
    before = owned.attestation(payload, Path(job["remote_dir"]) / "inputs", after=False)
    def primitive_domain(value):
        if value is None or type(value) in (bool, int):
            return True
        if isinstance(value, str):
            return value.isascii()
        if isinstance(value, list):
            return all(primitive_domain(v) for v in value)
        return isinstance(value, dict) and all(
            isinstance(k, str) and k.isascii() and primitive_domain(v)
            for k,v in value.items())
    need(primitive_domain(before), "actual fixture before-child canonical primitive domain")
    prep_bootstrap = owned.owned_preparation_bootstrap()
    science_bootstrap = owned.child_bootstrap(payload, Path(job["remote_dir"]) / "work",
                                             Path(job["remote_dir"]) / "inputs")
    compile(prep_bootstrap, "<owned-prep-bootstrap-not-run>", "exec", dont_inherit=True)
    compile(science_bootstrap, "<owned-science-bootstrap-not-run>", "exec", dont_inherit=True)
    need("resource.RLIMIT_CPU,240,250" in prep_bootstrap
         and "sys.argv=[sys.argv[1]]" in science_bootstrap
         and owned.PROCESS_PROFILE["wall_seconds"] == 600,
         "actual both generated independent child bootstraps compile")
    prep_path = ROOT / "fixtures/provider-preparation-component.py"
    create(prep_path, owned.PREPARATION_SOURCE.encode())
    compile(owned.PREPARATION_SOURCE, str(prep_path), "exec", dont_inherit=True)
    COMPILED.append({"group": "fixture-source", "relative": prep_path.name,
                     **pin(owned.PREPARATION_SOURCE.encode())})
    prep = import_path("_owned_provider_component_preflight", prep_path)
    need(pin(owned.PREPARATION_SOURCE.encode())["sha256"] ==
         owned.PREPARATION_CONTRACT["source"]["sha256"]
         and prep.RECIPE == owned.PREPARATION_RECIPE
         and hashlib.sha256(prep.canonical(prep.RECIPE)).hexdigest() ==
             owned.PREPARATION_CONTRACT["recipe_sha256"],
         "actual prep source recipe canonical full identities")
    # Exercise exact downloader/file/hash code on a tiny in-memory response.
    # No opener is allowed to contact a real endpoint and no archive is run.
    public_fixture = ROOT / "fixtures/public-payloads"
    public_fixture.mkdir(mode=0o700)
    saved_build = prep.urllib.request.build_opener
    class Response:
        status = 200
        def __init__(self, data):
            self.stream = io.BytesIO(data)
            self.headers = {}
        def __enter__(self): return self
        def __exit__(self, *args): self.stream.close()
        def read(self, n): return self.stream.read(n)
        def geturl(self): return "https://files.pythonhosted.org/explicit-fixture.bin"
    selected = [b"abc"]
    class Opener:
        def open(self, request, timeout):
            need(timeout == 20, "actual downloader retains bounded socket argument")
            return Response(selected[0])
    prep.urllib.request.build_opener = lambda *args: Opener()
    def reset_download():
        prep.STOP.clear()
        prep.DOWNLOADS.clear()
        prep.NETWORK_BYTES = 0
        prep.NETWORK_ATTEMPTS = 0
    row = {"url": "https://files.pythonhosted.org/explicit-fixture.bin",
           "bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}
    try:
        reset_download()
        observed = prep.download(row, public_fixture / "complete.bin")
        need(observed == {"bytes": 3, "sha256": row["sha256"]}
             and prep.NETWORK_BYTES == 3 and prep.NETWORK_ATTEMPTS == 1
             and prep.DOWNLOADS[0]["complete"] is True
             and read_whole(public_fixture / "complete.bin") == b"abc",
             "actual downloader complete bytes stable readback without network")
        reset_download()
        selected[0] = b"abcd"
        reject("actual downloader records and rejects one excess byte",
               lambda: prep.download(row, public_fixture / "oversize.bin"), ValueError)
        need(prep.NETWORK_BYTES == 4 and prep.DOWNLOADS[0]["bytes_received"] == 4
             and not prep.DOWNLOADS[0]["complete"] and prep.STOP.is_set(),
             "actual oversize observation counted before fail")
        reset_download()
        selected[0] = b"abd"
        reject("actual downloader rejects equal-length hash mismatch",
               lambda: prep.download(row, public_fixture / "wrong-hash.bin"), ValueError)
        need(prep.DOWNLOADS[0]["bytes_received"] == 3
             and not prep.DOWNLOADS[0]["complete"], "actual mismatch preserves observed amount")
    finally:
        prep.urllib.request.build_opener = saved_build
        reset_download()
    for url in ("http://github.com/a", "https://user:password@github.com/a",
                "https://files.pythonhosted.org.attacker.invalid/a"):
        reject("actual public payload authority rejection",
               lambda value=url: prep.download_url(value), ValueError)
    def archive_fixture(name, bad=None):
        mem = io.BytesIO()
        with tarfile.open(fileobj=mem, mode="w:gz") as tf:
            for member_name, data in (("python/bin/python3.12", b"not executable fixture"),
                                      ("python/lib/fixture.txt", b"fixture")):
                member = tarfile.TarInfo(member_name)
                member.size = len(data)
                member.mode = 0o700 if "bin/" in member_name else 0o600
                tf.addfile(member, io.BytesIO(data))
            member = tarfile.TarInfo("python/lib64" if bad is None else "python/outside")
            member.type = tarfile.SYMTYPE
            member.linkname = "lib" if bad is None else bad
            tf.addfile(member)
        return Path(create(public_fixture / (name + ".tar.gz"), mem.getvalue())["path"])
    extracted = public_fixture / "unpacked"
    details = prep.extract_python(archive_fixture("valid"), extracted)
    need(details["regular_members"] == 2 and details["declared_internal_links"] == 1
         and details["complete_unpacked_bytes"] == len(b"not executable fixturefixture")
         and (extracted / "lib64").is_symlink()
         and os.readlink(extracted / "lib64") == "lib"
         and read_whole(extracted / "bin/python3.12") == b"not executable fixture",
         "actual internal portable archive extraction without executing fixture")
    reject("actual archive escape link refused",
           lambda: prep.extract_python(archive_fixture("escape", "../../escape"),
                                       public_fixture / "unpacked-invalid"), ValueError)

    # The production runner is executed with explicit fake process primitives.
    # Each fake PID exists only in this dictionary; no OS group signal or wait
    # can escape these replacements. This is not an induced PID-reuse test.
    lifecycle = {}
    original_os = {name: getattr(os, name) for name in ("waitid", "waitpid", "killpg")}
    original_popen, original_getsignal = subprocess.Popen, signal.getsignal
    original_remote = {name: getattr(remote, name, None) for name in
        ("stage_before_child", "stage_after_child", "prepare_owned_environment",
         "child_bootstrap", "owned_science_environment")}
    missing_remote = {name for name in original_remote if not hasattr(remote, name)}
    remote.owned_science_environment = owned.owned_science_environment
    try:
        for case in ("success", "prep_failure", "handoff_failure", "cancel", "ownership_lost"):
            check()
            processes, events = {}, []
            run_root = ROOT / "fixtures" / ("lifecycle-" + case)
            native_payload = payload | {"remote_dir": str(run_root),
                                        "artifacts": ["FIXTURE_RESULT.json"]}
            def fake_waitid(kind, pid, flags):
                need(kind == os.P_PID and flags == os.WEXITED | os.WNOWAIT | os.WNOHANG,
                     "runner uses exact nonreaping observation")
                item = processes[pid]
                need(not item["reaped"], "no observation after released fake PID")
                events.append(["observe", pid])
                if case == "ownership_lost":
                    raise ChildProcessError("explicit fixture external waiter")
                return types.SimpleNamespace(si_pid=pid) if item["terminal"] else None
            def fake_waitpid(pid, flags):
                item = processes[pid]
                need(flags == 0 and item["terminal"] and not item["alive"]
                     and not item["reaped"], "one reap only after terminal quiet fake group")
                item["reaped"] = True
                events.append(["reap", pid])
                return pid, item["code"] << 8
            def fake_killpg(pid, sig):
                item = processes[pid]
                need(not item["reaped"], "no group operation after fake PID release")
                if sig == 0:
                    if item["alive"]: raise PermissionError("explicit live-group fixture")
                    raise ProcessLookupError("explicit quiet-group fixture")
                need(sig in (signal.SIGTERM, signal.SIGKILL),
                     "only fixed group shutdown signals in fixture")
                events.append(["signal", pid, sig])
                item.update(alive=False, terminal=True)
            class FakePopen:
                def __init__(self, argv, **kwargs):
                    self.pid = 700000 + len(processes)
                    self.returncode = None
                    phase = "provider_preparation" if not processes else "science"
                    need(kwargs["start_new_session"] is True
                         and kwargs["stdin"] == subprocess.DEVNULL
                         and kwargs["env"]["OMP_NUM_THREADS"] == "1",
                         "actual runner distinct session and fixed child environment")
                    processes[self.pid] = {"terminal": case != "cancel", "alive": case == "cancel",
                                           "reaped": False,
                                           "code": 7 if case == "prep_failure" else 0,
                                           "phase": phase}
                    events.append(["spawn", self.pid, phase])
                    if case == "cancel":
                        create(run_root / "cancel.request.json", canonical(
                            {k: native_payload[k] for k in identity} | {"cancel": True}))
                    if phase == "science":
                        create(Path(kwargs["cwd"]) / "FIXTURE_RESULT.json",
                               b'{"synthetic_lifecycle":true}\n')
                def poll(self): raise AssertionError("forbidden implicit reap")
                def wait(self, *args): raise AssertionError("forbidden implicit reap")
            os.waitid, os.waitpid, os.killpg = fake_waitid, fake_waitpid, fake_killpg
            subprocess.Popen = FakePopen
            signal.getsignal = lambda sig: signal.SIG_DFL
            remote.stage_before_child = lambda p,w: w.parent / "explicit-input-fixture"
            remote.stage_after_child = lambda p,w,i: None
            remote.child_bootstrap = lambda p,w,i: "explicit bootstrap fixture not executed"
            def fake_prepare(p, work, inputs, run_phase, check_parent):
                value = run_phase(["explicit-preparation-not-executed"], 900, "provider_preparation",
                                  owned.owned_science_environment(work.parent))
                need(value["wait_contract"] == "waitid-WNOWAIT-sole-owner-v1",
                     "actual phase returns explicit ownership contract")
                if value["exit_code"] != 0 or not value["stopped"] or value["reason"] is not None:
                    raise RuntimeError("explicit preflight preparation failure")
                if case == "handoff_failure":
                    raise RuntimeError("explicit post-preparation postimage failure")
                return {"python_executable": "/explicit/fixture/not-executed-python",
                        "environment_root": str(work.parent)}
            remote.prepare_owned_environment = fake_prepare
            with contextlib.redirect_stdout(io.StringIO()):
                remote._hepta_owned_main(native_payload)
            status = json.loads(read_whole(run_root / "status.json"))
            lifecycle[case] = {"status": status, "events": events,
                               "synthetic_processes": processes,
                               "no_real_processes_or_pid_reuse": True}
            need(status["state"] == ("succeeded" if case == "success" else
                 "cancelled" if case == "cancel" else "unknown" if case == "ownership_lost" else "failed"),
                 "actual runner synthetic lifecycle terminal branch " + case)
            expected_phases = 2 if case == "success" else 1
            need(len(status["phase_history"]) == expected_phases
                 and len(processes) == expected_phases,
                 "actual preparation failure never starts scientific phase")
            if case == "ownership_lost":
                need(not status["cloud_execution_stopped"]
                     and not any(event[0] in ("signal", "reap") for event in events)
                     and status["phase_history"][0]["unique_reap_count"] == 0,
                     "actual lost wait ownership cannot signal or report terminal closure")
                need(len(remote._HEPTA_OWNED_UNREAPED) == 1,
                     "actual UNKNOWN retains fake process object")
                remote._HEPTA_OWNED_UNREAPED.clear()
            else:
                need(status["cloud_execution_stopped"] is True
                     and all(item["unique_reap_count"] == 1
                             and item["leader_held_with_wnowait"] is True
                             and item["group_quiet_before_reap"] is True
                             for item in status["phase_history"])
                     and all(item["reaped"] for item in processes.values()),
                     "actual closed fixture phases each exactly one reap")
            if case == "handoff_failure":
                need(not any(event[0] == "signal" for event in events),
                     "actual postimage exception cannot signal released prior PID")
            if case == "cancel":
                need(sum(event[0] == "signal" for event in events) == 1,
                     "actual cancellation signal occurs while fake leader held")
        signal.getsignal = lambda sig: signal.SIG_IGN
        denied_root = ROOT / "fixtures/lifecycle-nondefault-sigchld"
        reject("actual nondefault SIGCHLD rejected before root or child",
               lambda: remote._hepta_owned_main(payload | {"remote_dir": str(denied_root)}), RuntimeError)
        need(not denied_root.exists(), "actual SIGCHLD refusal has no claimed task root")
    finally:
        for name, value in original_os.items(): setattr(os, name, value)
        subprocess.Popen = original_popen
        signal.getsignal = original_getsignal
        for name, value in original_remote.items():
            if name in missing_remote: delattr(remote, name)
            else: setattr(remote, name, value)
    need(DENIED_EXTERNAL == [], "owned native fixtures attempted no actual external effects")
    check()
    return {"schema": "hepta.owned-encoder.native-functional-result.v1",
            "passed": True, "actual_normal_plan": record["intent"],
            "resource_contract": c_owned, "metadata_archive": pin(archive),
            "before_child_primitive_domain": True,
            "preparation_program": pin(owned.PREPARATION_SOURCE.encode()),
            "preparation_fixture_downloads_only": True,
            "actual_public_downloads": 0, "actual_installs": 0,
            "process_lifecycle_fixtures": lifecycle,
            "actual_provider_calls": 0, "science_or_encoder_executed": False,
            "two_child_handoff_is_simulated_only": True}


def run_functional(staged, payloads, old_map, new_map, old_runtime, runtime):
    old = run_existing_functional(staged, payloads, old_map, new_map, old_runtime, runtime)
    owned = run_owned_functional(staged, payloads)
    return {"schema": "hepta.owned-encoder.native-functional-suite.v1",
            "passed": old["passed"] and owned["passed"],
            "retained_old60_and_private600": old, "owned_extension": owned,
            "no_formal_registration_or_provider_execution": True}


def postimages():
    for path, expected in tuple(READS.items()):
        read_whole(path, max(expected["bytes"], 1), expected, remember=False)
    for path in SPEC["prospective_roots"].values():
        need(not Path(path).exists() and not Path(path).is_symlink(),
             "live prospective release remains absent after dry run")
    return [{"path": path, **expected} for path, expected in sorted(READS.items())]


def main():
    os.umask(0o077)
    report = {"schema": "hepta.owned-encoder.native-preflight-result.v1",
              "passed": False, "compiled": [], "normal_registration_changed": False,
              "actual_cloud_execution": False, "science_executed": False}
    raw = sys.stdin.buffer.read((1 << 20) + 1)
    if (len(sys.argv) != 2 or not 0 < len(raw) <= 1 << 20
            or hashlib.sha256(raw).hexdigest() != sys.argv[1]):
        raise ValueError("full bounded preflight envelope")
    need(sys.platform == "linux" and sys.flags.isolated and sys.dont_write_bytecode,
         "actual Linux isolated no-bytecode interpreter")
    for kind, bound in ((resource.RLIMIT_CPU, (40, 41)),
                        (resource.RLIMIT_AS, (512 << 20, 512 << 20)),
                        (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
                        (resource.RLIMIT_NOFILE, (64, 64)), (resource.RLIMIT_CORE, (0, 0))):
        old_soft, old_hard = resource.getrlimit(kind)
        limit = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
        hard = limit(old_hard, bound[1])
        resource.setrlimit(kind, (min(limit(old_soft, bound[0]), hard), hard))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    code = 1
    try:
        envelope = json.loads(raw)
        staged, payloads, old_map, new_map, old_runtime, runtime = prepare(raw, envelope)
        executable = Path(os.path.realpath(sys.executable))
        report["interpreter"] = {"requested": sys.executable, "resolved": str(executable),
                                 "version": sys.version,
                                 "whole_executable": pin(read_whole(executable, 128 << 20))}
        report["input"] = pin(raw)
        report["functional"] = run_functional(staged, payloads, old_map, new_map, old_runtime, runtime)
        report["whole_postimages"] = postimages()
        report["passed"] = True
        code = 0
    except BaseException as error:
        report.update(error_type=type(error).__name__, error=str(error)[:2048],
                      traceback=traceback.format_exc()[-8192:])
        if CREATED:
            try:
                report["whole_postimages"] = postimages()
            except Exception as post_error:
                report["postimage_error"] = {"type": type(post_error).__name__,
                                            "message": str(post_error)[:512]}
    report.update(compiled=COMPILED, native_compiled_file_count=len(COMPILED),
                  checks=len(CHECKS), check_names=list(CHECKS), external_operations_denied=list(DENIED_EXTERNAL),
                  cpu_seconds=time.process_time() - START_CPU,
                  wall_seconds=time.monotonic() - START_WALL,
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                  actual_child_limits={"CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
                                       "AS": list(resource.getrlimit(resource.RLIMIT_AS)),
                                       "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                                       "NOFILE": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
                                       "CORE": list(resource.getrlimit(resource.RLIMIT_CORE))},
                  scope="Local native compilation and actual Python functionality on isolated fixture inputs. No installed release, actual account ownership, cloud resources, provider weights, or science is inferred.")
    if not CREATED:
        print(json.dumps({"schema": report["schema"], "passed": False,
                          "status": "PREFLIGHT_NO_FRESH_ROOT", "error_type": report.get("error_type"),
                          "error": report.get("error"), "normal_registration_changed": False},
                         sort_keys=True), flush=True)
        return 1
    check(publish=True)
    result = create(ROOT / "PREFLIGHT_RESULT.json", canonical(report), PUBLICATION_LIMIT)
    manifest = create(ROOT / "PREFLIGHT_MANIFEST.json",
        canonical({"schema": "hepta.owned-encoder.native-preflight-manifest.v1",
                   "result": result, "passed": report["passed"],
                   "normal_registration_changed": False, "actual_cloud_execution": False,
                   "all_postimages_complete": "postimage_error" not in report
                                                and "whole_postimages" in report}),
        65536)
    print(json.dumps({"schema": report["schema"], "passed": report["passed"],
                      "exit_code": code, "result": result, "manifest": manifest,
                      "complete_original_H_terminal_and_full_reception_required": True},
                     sort_keys=True), flush=True)
    check(publish=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
