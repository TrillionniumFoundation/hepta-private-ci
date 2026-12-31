"""Read-only witness for the fixed synthetic JoinRun. No producer, VM, office package or device imports."""
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import secrets
import struct
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
PACKET = "947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f"
MODEL = "520ed3068273ea9d70392969199fe0015876d1535403191bfaf293be7ac3768f"
WEIGHT = "87a32361ead15c42e561464c8e41180c0dac76a4b6b5bc2e0dd0731803583c2f"
PROGRAM = "6ceb4e600ce0332e87dccf8f0cd374fbc69f8ebda1d760b833416ce914e4e424"
WORKER = "41cd01ea340b4e0f0104122906a1651dc83e097ce13548da8267c238fb10e051"
SCHEMA = "hepta.joinrun.1"
SCOPE = "synthetic-xlsx-read-only-012"
MAX = 160000
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
FILES = ["xl/worksheets/sheet%d.xml" % i for i in (1, 2, 3)]
PARTS = FILES + ["[Content_Types].xml", "_rels/.rels", "xl/styles.xml", "xl/theme/theme1.xml",
                 "docProps/app.xml", "docProps/core.xml", "xl/workbook.xml", "xl/_rels/workbook.xml.rels"]


def need(condition, label):
    if not condition:
        raise ValueError(label)


def key(x):
    return json.dumps(x, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("ascii")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_line():
    raw = sys.stdin.buffer.readline(MAX + 1)
    need(1 < len(raw) <= MAX and raw.endswith(b"\n"), "frame")
    x = json.loads(raw.decode("ascii"))
    need(key(x) + b"\n" == raw, "canonical")
    return x


def emit(x):
    sys.stdout.buffer.write(key(x) + b"\n")
    sys.stdout.buffer.flush()


def expected(sid):
    raw = (HERE / "kroute_packet.json").read_bytes()
    need(sha(raw) == PACKET, "source")
    obj = json.loads(raw)
    addresses = bytearray(base64.b64decode(obj["old"], validate=True))
    diff = base64.b64decode(obj["patch"], validate=True)
    for i, d in struct.iter_unpack("<H12s", diff):
        addresses[12 * (i-1):12*i] = d
    rows = {}
    weight = hashlib.sha256()
    for i in range(1, 1018):
        n = int.from_bytes(addresses[12 * (i-1):12*i], "little")
        digits = [(n // (11**p)) % 11 for p in range(27)]
        words = [(n // (1331**p)) % 1331 for p in range(8)]
        x = [p % 11 for p in range(1, 25)]
        y = [p // 11 for p in range(1, 25)]
        def dot(a):
            return sum(u*v for u, v in zip(a, digits[:24], strict=True)) % 11
        a, b, c = sum(digits[:24]) % 11, dot(x), dot(y)
        need(n < 11**27 and words[0] == i and digits[24:] == [a, b, c], "parity")
        weight.update(struct.pack("<27f", *digits))
        fourth = dot([u*u+v*v for u, v in zip(x, y, strict=True)])
        rows[i] = (words[1:], digits + [fourth, (b+c) % 11])
    need(weight.hexdigest() == WEIGHT, "K")
    labels = {i: (kind, code) for i, kind, code in obj["lex"]}
    calls = []
    cities = []
    counts = {}
    def label(i, kind):
        need(labels[i][0] == kind, "label")
        return labels[i][1]
    def hop(i):
        words, wire = rows[i]
        j = len(calls) % 24
        bad = wire.copy()
        bad[j] = (bad[j]+1) % 11
        calls.append([[i, *bad], [j+1, 10, *words], 420, 64, True])
        return words
    for i, name in obj["queries"]:
        country = hop(i)[1]
        foreign = hop(country)
        region = label(foreign[2], "region")
        cities.append([name, label(country, "country"), region, label(foreign[3], "money")])
        counts[region] = counts.get(region, 0) + 1
    plan = [[r, 100, 100 + 10*counts[r]] for r in sorted(counts)]
    body = sha("".join(",".join(row)+"\n" for row in cities).encode("ascii"))
    trace = sha(b"".join(key(row[:2])+b"\n" for row in calls))
    header = dict(schema=SCHEMA, scope=SCOPE, sid=sid, model=MODEL, offset=29532188,
                  weight=WEIGHT, packet=PACKET, program=PROGRAM, worker=WORKER,
                  calls=len(calls), steps=420*len(calls), body=body, trace=trace, plan=sha(key(plan)))
    return dict(header=header, calls=calls, cities=cities, plan=plan)


def parse_xml(z, name):
    b = z.read(name)
    need(b"<!DOCTYPE" not in b and b"<!ENTITY" not in b, "declaration")
    return ET.fromstring(b)


def table(xml, shape):
    blocks = xml.findall(NS+"sheetData")
    h, w = shape
    need(xml.tag == NS+"worksheet" and len(blocks) == 1 and len(blocks[0]) == h and
         xml.find(".//"+NS+"f") is None, "sheet")
    result = []
    for r, node in enumerate(blocks[0], 1):
        need(node.tag == NS+"row" and node.get("r") == str(r) and len(node) == w, "row")
        line = []
        for c, cell in enumerate(node):
            need(cell.tag == NS+"c" and cell.get("r") == chr(c+65)+str(r) and len(cell) == 1, "cell")
            value = cell[0]
            if cell.get("t") == "inlineStr":
                need(value.tag == NS+"is" and len(value) == 1 and value[0].tag == NS+"t"
                     and len(value[0]) == 0 and value[0].text is not None, "text")
                line.append(value[0].text)
            else:
                need(cell.get("t", "n") == "n" and value.tag == NS+"v" and len(value) == 0 and
                     re.fullmatch(r"0|[1-9][0-9]{0,3}", value.text or ""), "number")
                line.append(int(value.text))
        result.append(line)
    return result


def inspect(blob, common, cities, expected_rows):
    bindings = [[k, str(v)] for k, v in sorted(common.items())]
    with ZipFile(io.BytesIO(blob)) as z:
        need(sorted(z.namelist()) == sorted(PARTS) and
             sum(f.file_size for f in z.infolist()) <= 250000 and
             all(f.compress_type == ZIP_DEFLATED for f in z.infolist()) and z.testzip() is None, "ZIP")
        wb = parse_xml(z, "xl/workbook.xml")
        sheets = wb.findall(NS+"sheets")
        need(len(sheets) == 1 and len(sheets[0]) == 3, "sheets")
        rels = parse_xml(z, "xl/_rels/workbook.xml.rels")
        need(all(r.get("TargetMode") != "External" for r in rels) and
             len(set(r.get("Id") for r in rels)) == len(rels), "links")
        for i, (sheet, name) in enumerate(zip(sheets[0], ["Inventory", "Binding", "Cities"], strict=True)):
            rel = [r for r in rels if r.get("Id") == sheet.get("{"+REL+"}id")]
            need(sheet.tag == NS+"sheet" and sheet.get("name") == name and
                 sheet.get("state", "visible") == "visible" and len(rel) == 1 and
                 rel[0].get("Type") == REL+"/worksheet" and
                 rel[0].get("Target") in ("/"+FILES[i], FILES[i][3:]), "mapping")
        inventory = table(parse_xml(z, FILES[0]), (7, 5))
        need(inventory[0] == ["Region", "Initial", "Stock", "Delta", "Generation"] and
             inventory[1:] == expected_rows, "inventory")
        need(table(parse_xml(z, FILES[1]), (len(bindings), 2)) == bindings, "binding")
        city = table(parse_xml(z, FILES[2]), (27, 4))
        need(city == [["City", "Country", "Region", "Money"], *cities], "city")
        protected = {p: sha(z.read(p)) for p in PARTS if p not in (FILES[0], "xl/workbook.xml")}
    return protected, inventory[1:]


class Reader:
    def __init__(self, offer, prepare):
        sid = offer["sid"]
        need(type(sid) is str and re.fullmatch("[0-9a-f]{32}", sid) and
             offer == dict(schema=SCHEMA, scope=SCOPE, sid=sid), "offer")
        ref = expected(sid)
        need(key(prepare.get("header")) == key(ref["header"]), "identity")
        need(key(prepare.get("calls")) == key(ref["calls"]), "VM")
        need(key(prepare.get("cities")) == key(ref["cities"]), "routes")
        need(key(prepare) == key(ref), "plan")
        self.sid = sid
        self.ref = ref
        self.head = sha(key([offer, prepare]))
        self.base = "absent"
        self.acks = []
        self.history = []
        self.protected = None

    def accept(self, row):
        n = row["phase"]
        need(type(n) is int and 0 <= n <= 2 and n <= len(self.acks), "order")
        if n < len(self.acks):
            need(key(row) == self.history[n], "conflict")
            return self.acks[n]
        need(row.get("sid") == self.sid, "sid")
        need(row.get("previous") == self.head, "previous")
        need(row.get("base") == self.base, "base")
        content = row["content"]
        need(type(content) is str and 0 < len(content) <= 45000, "size")
        b = base64.b64decode(content, validate=True)
        need(base64.b64encode(b).decode("ascii") == content and sha(b) == row["archive"], "bytes")
        desired = [[k, x, y if n == 1 else x, y-x if n == 1 else 0, n] for k, x, y in self.ref["plan"]]
        parts, actual = inspect(b, self.ref["header"], self.ref["cities"], desired)
        need(self.protected is None or self.protected == parts, "protected")
        meta = dict(sid=self.sid, phase=n, previous=self.head, base=self.base, archive=sha(b),
                    size=len(b), rows=sha(key(actual)))
        need(key(row) == key(dict(meta, content=content)), "metadata")
        ack = dict(meta, total=sum(r[2] for r in actual), body=self.ref["header"]["body"])
        self.protected = parts
        self.history.append(key(row))
        self.acks.append(ack)
        self.head = sha(key(ack))
        self.base = sha(b)
        return ack

    def close(self):
        need(len(self.acks) == 3, "incomplete")
        return dict(sid=self.sid, terminal=self.head, protected=len(self.protected), phases=3)


def live():
    # A fresh local nonce is a correlation id. It grants no external action.
    offer = dict(schema=SCHEMA, scope=SCOPE, sid=secrets.token_hex(16))
    emit(offer)
    reader = Reader(offer, read_line())
    emit(reader.head)
    for n in range(3):
        field = read_line()
        need(field["phase"] == n, "generation")
        ack = reader.accept(field)
        emit(ack)
        # A delivery is repeated, never the worksheet operation.
        repeat = read_line()
        need(key(field) == key(repeat) and reader.accept(repeat) == ack, "lost acknowledgement")
        emit(ack)
    need(not sys.stdin.buffer.read(1), "end")
    emit(reader.close())


def replay(bundle):
    need(set(bundle) == {"offer", "prepare", "opening", "events", "acks", "closing"}, "fields")
    reader = Reader(bundle["offer"], bundle["prepare"])
    need(bundle["opening"] == reader.head, "opening")
    need(len(bundle["events"]) == len(bundle["acks"]) == 3, "incomplete")
    for n, (row, ack) in enumerate(zip(bundle["events"], bundle["acks"], strict=True)):
        need(row["phase"] == n, "generation")
        need(key(reader.accept(row)) == key(ack), "receipt")
    need(key(reader.close()) == key(bundle["closing"]), "closing")
    for n in (1, 0, 2):
        need(key(reader.accept(bundle["events"][n])) == key(bundle["acks"][n]), "repeat")
    return reader


def controls(bundle, reader):
    from copy import deepcopy
    results = {}

    def must_fail(name, reason, op):
        try:
            op()
        except ValueError as exc:
            need(str(exc) == reason, name+" rejected at unexpected check")
            results[name] = reason
        else:
            raise ValueError(name+" accepted")

    def alternate(name, reason, change):
        trial = deepcopy(bundle)
        change(trial)
        must_fail(name, reason, lambda: replay(trial))

    def exchange(lines, left, right, slots):
        for p in slots:
            lines[left][p], lines[right][p] = lines[right][p], lines[left][p]

    def rewrite(trial, num, part, change):
        event = trial["events"][num]
        old = base64.b64decode(event["content"])
        out = io.BytesIO()
        with ZipFile(io.BytesIO(old)) as src, ZipFile(out, "w", compression=ZIP_DEFLATED) as dst:
            for name in src.namelist():
                if name == part:
                    xml = parse_xml(src, name)
                    change(xml)
                    dst.writestr(name, ET.tostring(xml))
                else:
                    dst.writestr(name, src.read(name))
        data = out.getvalue()
        event.update(content=base64.b64encode(data).decode("ascii"), archive=sha(data), size=len(data))

    def swap_cities(xml):
        d = xml.find(NS+"sheetData")
        for c in (1, 2, 3):
            a, b = d[1][c][0][0], d[2][c][0][0]
            need(a.text != b.text, "different cities")
            a.text, b.text = b.text, a.text

    def swap_stock(xml):
        d = xml.find(NS+"sheetData")
        for c in (2, 3):
            a, b = d[1][c][0], d[3][c][0]
            need(a.text != b.text, "different totals")
            a.text, b.text = b.text, a.text

    def replace_sid(xml):
        d = xml.find(NS+"sheetData")
        cell = next(row[1][0][0] for row in d if row[0][0][0].text == "sid")
        cell.text = other

    def comment(trial):
        row = trial["events"][0]
        work = io.BytesIO(base64.b64decode(row["content"]))
        with ZipFile(work, "a") as z:
            z.comment = b"only metadata changed"
        row["content"] = base64.b64encode(work.getvalue()).decode("ascii")

    other = format(int(reader.sid, 16) ^ 1, "032x")
    for k in ("model", "weight", "packet", "program", "body", "trace", "worker"):
        alternate(k, "identity", lambda t: t["prepare"]["header"].update({k: "0"*64}))
    alternate("scope", "offer", lambda t: t["offer"].update(scope="unlisted"))
    alternate("bad_hia_return", "VM", lambda t: t["prepare"]["calls"][0][1].__setitem__(3, 0))
    alternate("bad_hia_step", "VM", lambda t: t["prepare"]["calls"][1].__setitem__(2, 419))
    alternate("same_plan_different_cities", "routes", lambda t: exchange(t["prepare"]["cities"], 0, 1, (1, 2, 3)))
    alternate("same_total_different_plan", "plan", lambda t: exchange(t["prepare"]["plan"], 0, 2, (2,)))
    alternate("missing_stage", "incomplete", lambda t: t["events"].pop(1))
    alternate("duplicate_stage", "generation", lambda t: t["events"].__setitem__(2, t["events"][0]))
    alternate("unbound", "sid", lambda t: t["events"][1].update(sid=other))
    alternate("wrong_ack", "receipt", lambda t: t["acks"][2].update(total=860))
    alternate("bad_predecessor", "previous", lambda t: t["events"][2].update(previous=t["opening"]))
    alternate("bad_base", "base", lambda t: t["events"][2].update(base=t["events"][0]["archive"]))
    alternate("zero_as_undo", "inventory",
              lambda t: t["events"][2].update({k:t["events"][0][k] for k in ("size", "content", "archive", "rows")}))
    alternate("archive_only", "bytes", comment)
    alternate("city_inside_xlsx", "city", lambda t: rewrite(t, 1, FILES[2], swap_cities))
    alternate("stock_inside_xlsx", "inventory", lambda t: rewrite(t, 1, FILES[0], swap_stock))
    alternate("sid_inside_xlsx", "binding", lambda t: rewrite(t, 0, FILES[1], replace_sid))
    alternate("bad_final", "closing", lambda t: t["closing"].update(terminal=t["opening"]))
    before = key(reader.close())
    must_fail("fork", "conflict", lambda: reader.accept(dict(bundle["events"][1], sid=other)))
    need(key(reader.close()) == before, "changed witness after fork")
    return results


def main(args):
    need(sys.flags.isolated and sys.dont_write_bytecode, "use -IB")
    if args == ["--live"]:
        live()
        return
    need(len(args) == 2 and args[0] in ("--verify", "--test"), "mode")
    bundle = read_line()
    need(not sys.stdin.buffer.read(1), "trailing")
    anchor = sha(key(bundle)+b"\n")
    need(args[1] == anchor, "anchor")
    reader = replay(bundle)
    result = dict(anchor=anchor, header=reader.ref["header"], opening=bundle["opening"],
                  cityRows=sha(key(reader.ref["cities"])), request=reader.ref["plan"], acks=reader.acks,
                  closing=reader.close(), same_receipt_redeliveries=3)
    if args[0] == "--test":
        result["rejected"] = controls(bundle, reader)
    emit(result)


if __name__ == "__main__":
    main(sys.argv[1:])
