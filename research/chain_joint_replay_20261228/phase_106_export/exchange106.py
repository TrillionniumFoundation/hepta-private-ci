"""Disposable local NPQ6 exchange for the frozen b04_ordinary test. No external callback or signer."""
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256
import json
import os
import re
import stat
import subprocess

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixture"
CLI = HERE / "build/debug/trnm-pon-node"
HELPER = HERE / "open106"
CLI_PIN = "fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9"
HELPER_PIN = "ce568c4523acab53b4233253a4af01a9b92280ee7d0e40e303b57bfb676c9950"
INPUTS = {
    "manifest.json": (1507, "27e8ba3ab2127eb9f930dcb853a63daa407033842a51d686b6f64abd3770eb5a"),
    "application.json": (28629, "dbd443386fbca14b87fdc6408f26292b653ea4d38f8b256d7e2cef75c87afbed"),
    "task/packet.bin": (57412, "971ac11074a13fd95476adec932807a7eebf488071775b6c1e479dacccdfb993"),
    "prefix.bin": (53571, "fb613277d304025d64b04ddc22977c43b75e980fc00a63955d7c84f76c5f112b"),
}
INITIAL = (
    (1663, "049976550de0a13fedf791c85bab0e27423153b8c2a10f287a476de575392e87"),
    (1719, "740f6549159f2ca51a3c53b0a57c098f9d3724f8683d6ee60d06818d2aca7e0b"),
    (1904, "f8889d9dc79392b4a64044eb641018b551533b7b669b39026a72db49025e7f51"),
    (1663, "bc014b83e21284bf3175e0d19855494be17dd70eaa5a5ceffee2b9527e798634"),
)
CHAIN = "878b8f9bbdd03b642ff9745283126232fa83210e"
FIXTURE_CHAIN = "878b8f9bbdd03b642ff9745283126232fa83210e"
PREFIX = "7ea84b134eec264cf23582f3f9ef5c4c235ea456322af90a2b82a4a108eaed46"
BLOCK = "40ad963127e512303afb7dcbdf2b1f33cf4fa20ad86c3d25e54d3029c187c767"
ACTIONS = ("packet-status", "submit") + ("packet-status",) * 5


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return sha256(raw).hexdigest()


def checked(path, expected, length=None):
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and path.resolve(strict=True) == path and
         (length is None or st.st_size == length), "regular fixed file")
    raw = path.read_bytes()
    need(sha(raw) == expected, "pinned file " + path.name)
    return raw


def source(name, pin):
    b = checked(HERE / name, pin)
    mod = {}
    exec(compile(b, name, "exec"), mod)
    return SimpleNamespace(**mod)


bridge = source("relay106.py", "d896ddd0292545eff3b7eb2b2066f33ca10fbf1a7d4cef5ec38c4053087ca83b")
original = source("prime14.py", "8086c388a45878a23a9b1c799fc9c67622fd0240f8b66086a319a357a1eaa83d")


def save(root, name, data):
    if not isinstance(data, bytes):
        data = (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()
    bridge._d13_new(root, name, data)


def run(root, program, args, payload, name):
    cmd = [str(program), *args]
    proc = subprocess.run(cmd, cwd=root, input=payload, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=15,
                          env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "TMPDIR": str(root)})
    command = args[0] if args else "bootstrap"
    save(root.parent / "process", name + ".json", dict(
        program_sha256=HELPER_PIN if program == HELPER else CLI_PIN, command=command,
        input_bytes=len(payload), input_sha256=sha(payload), output_bytes=len(proc.stdout),
        output_sha256=sha(proc.stdout), exit=proc.returncode, development="--development" in args,
        receiver_source=CHAIN, fixture_source=FIXTURE_CHAIN, production=False))
    if proc.returncode:
        save(root, name + ".failure.json", dict(exit=proc.returncode, stderr_sha256=sha(proc.stderr),
                                               stdout_sha256=sha(proc.stdout)))
    need(proc.returncode == 0, name + " CLI failure")
    return proc.stdout


def call(s, action, use_prefix, name, height, active, expected):
    need(action in ("packet-status", "submit"), "local action")
    checked(CLI, CLI_PIN, 44897912)
    conf = s.prime / "application.json"
    checked(conf, *INPUTS["application.json"][::-1])
    pkt = "prefix.bin" if use_prefix else "task.bin"
    n, h = INPUTS["prefix.bin" if use_prefix else "task/packet.bin"]
    payload = checked(s.prime / pkt, h, n)
    store = s.prime / "receiver"
    need(store.resolve(strict=True) == store and
         stat.S_ISREG((store / "native.sqlite").lstat().st_mode), "existing receiver")
    args = [action, "--development", "--store", str(store), "--workers", "1", "--packet-stdin",
            "--pq-application-config", str(conf), "--pq-application-config-sha256", INPUTS["application.json"][1]]
    out = run(s.prime, CLI, args, payload, name)
    save(s.prime if name.startswith("init") else s.normal, name + ".json", out)
    need((len(out), sha(out)) == expected, "exact stdout " + name)
    m = s.manifest
    context = {k: m[k] for k in ("network", "parameters", "genesis", "configuration_sha256", "network_policy")}
    context.update(schema="native-pq-application-local-observation-v1", profile=m["application_profile"],
                   owner_profile="network_v2", packet_sha256=h, block=PREFIX if use_prefix else BLOCK)
    tip = original._v14status(out, context, action, height, active)
    need(tip == (m["genesis"], PREFIX, BLOCK)[height], "observed tip")
    return out


def provision(run_id):
    """Create a new H0 receiver, then admit H1 exactly once with the real binary."""
    need(type(run_id) is str and re.fullmatch("[a-z][a-z0-9_-]{0,47}", run_id), "new run name")
    top = HERE / "runs"
    top.mkdir(mode=0o700, exist_ok=True)
    bridge._d13_dir(top)
    root = top / run_id
    root.mkdir(mode=0o700)
    s = SimpleNamespace(root=root, prime=root / "prime", normal=root / "normal", actions=[])
    s.prime.mkdir(mode=0o700)
    s.normal.mkdir(mode=0o700)
    (root / "process").mkdir(mode=0o700)
    for name, (n, pin) in INPUTS.items():
        raw = checked(FIXTURE / name, pin, n)
        save(s.prime, "task.bin" if name == "task/packet.bin" else name, raw)
    s.manifest = m = json.loads((s.prime / "manifest.json").read_bytes())
    need(m["chain_source"] == FIXTURE_CHAIN and m["public_test_material"] is True and
         m["production_activation"] is False and m["target_admitted"] is False and
         m["cases"][0]["name"] == "task" and m["cases"][0]["target_block"] == BLOCK, "fixture")
    checked(HELPER, HELPER_PIN)
    raw = run(s.prime, HELPER, [], b"", "bootstrap")
    save(s.prime, "bootstrap.json", raw)
    x = json.loads(raw)
    need(x["fresh_tip"] == m["genesis"] and x["admissions_by_helper"] == x["receiver_height"] == 0 and
         x["decoded_prefix_height"] == 1 and x["production"] is False and x["source"] == CHAIN and
         x["fixture_source"] == FIXTURE_CHAIN and
         x["task_block"] == BLOCK and x["prefix_block"] == PREFIX and
         x["manifest_sha256"] == INPUTS["manifest.json"][1] and
         x["task_sha256"] == INPUTS["task/packet.bin"][1] and
         x["prefix_sha256"] == INPUTS["prefix.bin"][1] and x["prefix_bytes"] == 53571, "fresh owner")
    outputs = []
    for i, (action, height, active) in enumerate([("packet-status", 0, False), ("submit", 1, True),
                                                   ("packet-status", 1, True), ("packet-status", 1, False)]):
        raw = call(s, action, i < 3, "init-" + str(i), height, active, INITIAL[i])
        outputs.append(dict(action=action, index=i, bytes=len(raw), sha256=sha(raw)))
    save(s.prime, "prime.json", dict(bootstrap=x, helper_binary_sha256=HELPER_PIN,
                                    prefix_submits=1, task_submits=0, cli_sha256=CLI_PIN, outputs=outputs,
                                    target_owner_copied=False, template_copied_for_readback=False,
                                    input_mode="fixed-public-packets", production=False))
    return s


def next_call(s, action):
    i = len(s.actions)
    need(i < 7 and action == ACTIONS[i], "single task submit sequence")
    s.actions.append(action)
    return call(s, action, False, "task-" + str(i), 1 if i == 0 else 2, i > 0, bridge._D13_EXPECT[min(i, 4)])


def prepare(tmp, run_id):
    """Call BEFORE starting the selected Rust test. Pass its exact owner-private TMPDIR."""
    tmp = Path(tmp)
    bridge._d13_dir(tmp)
    need(not (tmp / "b04-chain-v1").exists(), "new exchange required")
    s = provision(run_id)
    s.channel = bridge.prepare(tmp, FIXTURE, CLI)
    return s


def relay(session, alive):
    """Run immediately AFTER starting the test. alive must track the actual child."""
    need(callable(alive) and not session.actions, "one test")
    report = bridge.relay(session.channel, lambda action: next_call(session, action), alive)
    need(tuple(session.actions) == ACTIONS and report["submit_calls"] == 1 and
         report["production"] is False and len(report["outputs"]) == 7, "one submit + six reads")
    save(session.normal, "report.json", report)
    return report


def after(session):
    """Use only after the real test has returned. Leaves previous records intact."""
    need(tuple(session.actions) == ACTIONS and (session.normal / "report.json").is_file(), "finished relay")
    values = []
    for prefix, label, exp in ((True, "prefix", None), (False, "task", bridge._D13_EXPECT[4])):
        if prefix:
            raw = prefix_status(session, label)
        else:
            raw = call(session, "packet-status", False, "after-" + label, 2, True, exp)
        values.append(dict(name=label, bytes=len(raw), sha256=sha(raw),
                           active_depth=json.loads(raw)["result"]["active_depth"]))
    need([q["active_depth"] for q in values] == [1, 0], "prefix and task active")
    save(session.normal, "after.json", values)
    return values


def prefix_status(s, label):
    checked(CLI, CLI_PIN, 44897912)
    conf = s.prime / "application.json"
    checked(conf, *INPUTS["application.json"][::-1])
    pkt = checked(s.prime / "prefix.bin", *INPUTS["prefix.bin"][::-1])
    args = ["packet-status", "--development", "--store", str(s.prime / "receiver"), "--workers", "1",
            "--packet-stdin", "--pq-application-config", str(conf),
            "--pq-application-config-sha256", INPUTS["application.json"][1]]
    raw = run(s.prime, CLI, args, pkt, "after-prefix")
    save(s.normal, "after-" + label + ".json", raw)
    data = json.loads(raw)
    r = data["result"]
    need(data["local_owner_only"] is True and data["production_activation"] is False and
         data["pq_application_context"]["packet_sha256"] == INPUTS["prefix.bin"][1] and
         r["block"] == PREFIX and r["active_tip"] == BLOCK and r["active_depth"] == 1 and
         r["block_height"] == 1 and r["active_tip_height"] == r["generation"] == 2 and
         r["active_chain_member"] is True and r["stored_exact"] is True and
         all(r[k] is False for k in ("confirmation_authority", "execution_authority", "finality_authority",
                                     "global_absence_authority", "production_activation")), "prefix at depth 1")
    return raw


def calibrate(run_id):
    """Separate CLI-only qualification. Never creates an Exchange or simulated caller."""
    s = provision(run_id)
    records = []
    for action in ACTIONS:
        raw = next_call(s, action)
        records.append(dict(action=action, bytes=len(raw), sha256=sha(raw)))
    first = prefix_status(s, "prefix")
    again = call(s, "packet-status", False, "after-task", 2, True, bridge._D13_EXPECT[4])
    record = dict(after_task_sha256=sha(again), after_task_bytes=len(again), fixture_source=FIXTURE_CHAIN,
                  calibration=True, hepta_test=False, deliveries=0, source=CHAIN,
                  outputs=records, cli_sha256=CLI_PIN, production=False,
                  after_prefix_sha256=sha(first), after_prefix_bytes=len(first))
    save(s.normal, "calibration.json", record)
    return record
