"""Run one synthetic desktop transaction from fixed physical weights. See joinrun_zh.md."""
import base64
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import select
import struct
import subprocess
import sys
import tempfile
import types

HERE = Path(__file__).resolve().parent
RECEIVER = HERE / "joinrun_receive.py"
PINS = {
    "meta_source.py": "76c27a05ef794358f248aa3327d57bfd529b98abaacc5fbd3534a7afe71b81d9",
    "kroute_hia.py": "d0a39306eb920430e86bef743c59820a582ef7f02bff521914905f51a0d23e0b",
    "hia_draft.py": "630da7566b5152bb6a2060014c3080529556114f4147d33c49974344fd80e3bf",
    "japp_sources.json": "14e9b72a0952c2f9521db8cd203a9118f4e98858fcff838b04cee8fe2f5d69ce",
    "kroute_packet.json": "947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f",
    "joinrun_receive.py": "99568f09fff872ca2d3d4354c83b7ae6fb10e9cde26995acebd527f18bef509f"
}
STAR = "520ed3068273ea9d70392969199fe0015876d1535403191bfaf293be7ac3768f"
K = "87a32361ead15c42e561464c8e41180c0dac76a4b6b5bc2e0dd0731803583c2f"
HIA = "6ceb4e600ce0332e87dccf8f0cd374fbc69f8ebda1d760b833416ce914e4e424"
WORKER = "41cd01ea340b4e0f0104122906a1651dc83e097ce13548da8267c238fb10e051"
# One biased projection, seven biased square maps, 2 rows + 7 columns into blocks.1.out.
OFFSET = 4 * (1024*33 + 7*1024*1025 + 2*1024 + 7)


def need(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compact(x, order=True):
    return json.dumps(x, separators=(",", ":"), sort_keys=order, allow_nan=False).encode("ascii")


def sources():
    for k, pin in PINS.items():
        need(digest((HERE / k).read_bytes()) == pin, "source "+k)
    spec = json.loads((HERE / "japp_sources.json").read_bytes())
    members = list(spec)[:8]
    def unique(pairs):
        need(len(pairs) == len(dict(pairs)), "duplicate member")
        return dict(pairs)
    raw = sys.stdin.buffer.read(140001)
    need(len(raw) <= 140000, "input")
    folder = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    need(type(folder) is dict and set(folder) == set(members), "eight sources")
    for k in members:
        need(digest(folder[k].encode("utf-8")) == spec[k]["sha256"], k)
    worker = "\n".join(folder[k] for k in members[:7])
    need(digest(worker.encode("utf-8")) == WORKER, "worker")
    need(not any(k.startswith("HEPTA_HIA_") for k in os.environ), "use clean environment")
    publisher = types.ModuleType("artifact_publication")
    exec(compile(folder["artifact_publication.py"], "artifact_publication.py", "exec"), publisher.__dict__)
    return worker, publisher


def physical(path):
    # Read only the selected rows for computation. Recheck the full file before returning.
    with path.open("rb") as f:
        need(os.fstat(f.fileno()).st_size == 403296368, "size")
        need(hashlib.file_digest(f, "sha256").hexdigest() == STAR, "model")
        stripes = []
        for j in range(27):
            f.seek(OFFSET+4096*j)
            stripes.append(f.read(1017*4))
        f.seek(0)
        need(hashlib.file_digest(f, "sha256").hexdigest() == STAR, "changed model")
    packed = b"".join(b[4*i:4*i+4] for i in range(1017) for b in stripes)
    need(digest(packed) == K, "K partition")
    return [list(map(int, row)) for row in struct.iter_unpack("<27f", packed)]


def prepare(path, root, offer):
    sys.path.insert(0, str(HERE))
    from meta_source import SourceSet
    import kroute_hia as hia
    need(offer["schema"] == "hepta.joinrun.1" and offer["scope"] == "synthetic-xlsx-read-only-012"
         and len(offer["sid"]) == 32 and set(offer) == {"schema", "scope", "sid"}, "offer")
    rows = physical(path)
    packet = (HERE / "kroute_packet.json").read_bytes()
    need(digest(packet) == PINS["kroute_packet.json"], "packet")
    names = json.loads(packet)
    labels = {i: (kind, code) for i, kind, code in names["lex"]}
    source = SourceSet(root)
    vm = source.bind()
    graph = vm.verify_program(hia.canonical(hia.graph()))
    need(graph.sha256 == HIA, "program")
    calls = []
    trace = hashlib.sha256()
    def read(i):
        digits = rows[i-1]
        words = [digits[p] + 11*digits[p+1] + 121*digits[p+2] for p in range(0, 24, 3)]
        wire = hia.wire(i, words[1:])
        need(wire[:27] == digits and words[0] == i, "address and parity")
        j = len(calls) % 24
        wire[j] = (wire[j]+1) % 11
        args = [i, *wire]
        r = vm.execute_program(graph, "repair", args, max_steps=hia.LIMIT)
        need(r["program_sha256"] == graph.sha256 and r["function"] == "repair"
             and r["status"] == "returned" and r["values"] == [j+1, 10, *words[1:]], "VM")
        finite = r["claims"]["finite_core_execution"]
        need(r["steps"] == 420 and r["word_bits"] == 64 and finite is True, "report")
        trace.update(compact([args, r["values"]])+b"\n")
        calls.append([args, r["values"], r["steps"], r["word_bits"], finite])
        return r["values"][2:]
    def typed(i, kind):
        need(labels[i][0] == kind, "type")
        return labels[i][1]
    cities = []
    for address, city in names["queries"]:
        country = read(address)[1]
        foreign = read(country)
        cities.append([city, typed(country, "country"), typed(foreign[2], "region"), typed(foreign[3], "money")])
    body = digest(b"".join((",".join(row)+"\n").encode("ascii") for row in cities))
    codes = [r[2] for r in cities]
    plan = [[k, 100, 100+10*codes.count(k)] for k in sorted(set(codes))]
    need(len(calls) == 52 and len(plan) == 6 and len(cities) == 26, "coverage")
    loaded = len(source.check())
    header = dict(offer, model=STAR, offset=OFFSET, weight=K, packet=digest(packet), program=graph.sha256,
                  worker=WORKER, calls=len(calls), steps=sum(c[2] for c in calls),
                  body=body, trace=trace.hexdigest(), plan=digest(compact(plan)))
    return dict(header=header, calls=calls, cities=cities, plan=plan), loaded


def transaction(work, worker, publisher, path, root, proc, env):
    ledger = work / "office"
    ledger.mkdir(mode=0o700)
    target = ledger / "work.xlsx"

    def receive():
        need(select.select([proc.stdout], [], [], 90)[0], "reader timeout")
        raw = proc.stdout.readline(10000)
        need(raw.endswith(b"\n"), "reader stopped")
        msg = json.loads(raw)
        need(raw == compact(msg)+b"\n", "reply")
        return msg

    def deliver(msg):
        proc.stdin.write(compact(msg)+b"\n")
        proc.stdin.flush()
        return receive()

    def office(op, **kwargs):
        need(op in ("write", "worksheet_edit", "read"), "op")
        request = dict(op=op, roots=[str(ledger)], path=str(target), **kwargs)
        # The source worker uses the insertion order of the sheet-name object.
        result = subprocess.run([sys.executable, "-IB", "-c", worker], cwd=work, env=env,
                                input=compact(request, False), capture_output=True, timeout=90)
        if result.returncode:
            raise RuntimeError(op+" failed "+result.stderr.decode("utf-8", "replace")[-200:].replace(str(work), "<test>"))
        text = json.loads(result.stdout)
        need(len(text) == 1 and text[0]["type"] == "text", "worker reply")
        obj = json.loads(text[0]["text"])
        need(obj["path"] == str(target), "worker path")
        return obj

    offer = receive()
    msg, loaded = prepare(path, root, offer)
    head = deliver(msg)
    need(head == digest(compact([offer, msg])), "start")
    bundle = dict(offer=offer, prepare=msg, opening=head, events=[], acks=[])
    binding = [[k, str(v)] for k, v in sorted(msg["header"].items())]
    cities = [["City", "Country", "Region", "Money"], *msg["cities"]]
    base = "absent"
    archives = []
    for n in (0, 1, 2):
        rows = [[k, x, y if n == 1 else x, y-x if n == 1 else 0, n] for k, x, y in msg["plan"]]
        if n == 0:
            content = {"Inventory": [["Region", "Initial", "Stock", "Delta", "Generation"], *rows],
                       "Binding": binding, "Cities": cities}
            update = office("write", expected_sha256=base, format="xlsx", content=content)
        else:
            update = office("worksheet_edit", expected_sha256=base, sheet="Inventory", range="C2:E7",
                            values=[row[2:] for row in rows])
            need(update["range"] == "C2:E7" and update["sheet"] == "Inventory" and
                 set(update["changed_parts"]) == {"xl/workbook.xml", "xl/worksheets/sheet1.xml"} and
                 not update["removed_parts"] and not update["formulas_recalculated"], "edit")
        raw = target.read_bytes()
        current = digest(raw)
        need(update["atomic_replace"] and update["sha256"] == current, "written bytes")
        for sheet, region, wanted in (("Inventory", "A2:E7", rows), ("Cities", "A1:D27", cities),
                                      ("Binding", "A1:B"+str(len(binding)), binding)):
            obj = office("read", expected_sha256=current, sheet=sheet, range=region)
            need(obj["rows"] == wanted and obj["sha256"] == current and obj["sheet"] == sheet, "readback "+sheet)
        staged = ledger / ("source%d.xlsx" % n)
        sealed = ledger / ("shared%d.xlsx" % n)
        with staged.open("xb") as f:
            f.write(raw)
        published = publisher.publish_verified(staged, sealed, raw)
        need(published == publisher.verify_published(staged, sealed, raw)
             and published["sha256"] == current and sealed.samefile(staged), "publish")
        payload = sealed.read_bytes()
        need(payload == raw, "published bytes")
        archives.append((staged, sealed, raw))
        meta = dict(sid=offer["sid"], phase=n, previous=head, base=base, archive=current,
                    size=len(payload), rows=digest(compact(rows)))
        event = dict(meta, content=base64.b64encode(payload).decode("ascii"))
        ack = deliver(event)
        expected = dict(meta, total=sum(row[2] for row in rows), body=msg["header"]["body"])
        need(ack == expected and deliver(event) == ack, "receipt")
        bundle["events"].append(event)
        bundle["acks"].append(ack)
        head = digest(compact(ack))
        base = current
    proc.stdin.close()
    end = receive()
    need(proc.wait(timeout=90) == 0 and not proc.stdout.read(1), "receiver")
    need(end == dict(sid=offer["sid"], terminal=head, protected=9, phases=3), "terminal")
    bundle["closing"] = end
    for staged, sealed, raw in archives:
        need(publisher.verify_published(staged, sealed, raw)["sha256"] == digest(raw), "archive recheck")
        need(publisher.withdraw_own_link(staged, sealed) and not sealed.exists(), "withdraw")
    return bundle, loaded


def run(path, root):
    worker, publisher = sources()
    with tempfile.TemporaryDirectory(prefix="joinrun-", dir=HERE) as private:
        work = Path(private)
        env = dict(HOME=private, TMPDIR=private, PATH=os.environ["PATH"], LC_ALL="C.UTF-8",
                   OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        proc = subprocess.Popen([sys.executable, "-IB", str(RECEIVER), "--live"], cwd=work, env=env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            bundle, loaded = transaction(work, worker, publisher, path, root, proc, env)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        line = compact(bundle)+b"\n"
        anchor = digest(line)
        check = subprocess.run([sys.executable, "-IB", str(RECEIVER), "--test", anchor], cwd=work,
                               env=env, input=line, stdout=subprocess.PIPE, timeout=90, check=True)
        result = json.loads(check.stdout)
        need(result["anchor"] == anchor and result["acks"] == bundle["acks"] and
             result["closing"] == bundle["closing"], "replay")
    need(not work.exists(), "cleanup")
    result["producer"] = dict(loaded=loaded, writes=3, reads=9, publications=3, redeliveries=3,
                              removed=True, devices=0, apps=0, rust=False, external_grant=False,
                              versions={k:version(k) for k in ("openpyxl", "lxml")})
    sys.stderr.buffer.write(compact(result)+b"\n")
    sys.stdout.buffer.write(line)


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 3, "python -IB joinrun.py STAR VM_ROOT")
    run(Path(sys.argv[1]), Path(sys.argv[2]))
