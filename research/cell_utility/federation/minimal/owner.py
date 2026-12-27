"""Trusted Python owner. The filesystem restriction applies to its Rust children."""
from contextlib import closing
from dataclasses import asdict
import os
from pathlib import Path
import secrets
import sys

from prefix import PINS, root
from student.features import tasks
from student.retail import check, source_tools
from withdrawal.authority import Answer, Plan, Refused, Service

from ..blocks import SOURCES, digest, pack
from ..register import freeze
from ..study import numerical
from ..transport import PIN
from ..workers import corrections, verify_feedback
from .dispatch import dispatch


def make_plan(manifest, image, roster):
    def registered(name):
        model = manifest["models"][name]
        return Answer(model["heads"], model["rows"], -1)
    scope = root(["minimal-owner-v1", PIN, image, roster])
    return Plan("retail", scope, ("source-removal",),
                ((registered("corrected"), None, registered("reconstructed"), None),))


def tag(uid, order):
    return bytes.fromhex(root(["pilot-member-v1", uid, order]))


def recover(db, body):
    table = {tag(uid, oid): (uid, oid) for uid, user in db.users.items() for oid in user.orders}
    members = [table[body[i:i+32]] for i in range(0, len(body), 32)]
    check([len(members), root(members)] == freeze()["groups"]["feedback"], "wrong roster")
    return list(tasks(db, members, "feedback"))


def archive_boundary(repo, sources):
    archive = (repo / "data/tau2/results/final").resolve()
    files = {name: s for s in SOURCES for name in PINS
             if name.startswith(s + "-") and "_retail_" in name}
    audit = dict(opened=[], denied=[])

    def observe(event, args):
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            if path.parent == archive:
                name = files.get(path.name)
                if name not in sources:
                    audit["denied"].append(name)
                    raise PermissionError("removed source")
                audit["opened"].append(name)

    # This is an application-level tripwire inside this single-use trusted owner.
    sys.addaudithook(observe)
    if "claude" not in sources:
        [removed] = [k for k, v in files.items() if v == "claude"]
        try:
            with (archive / removed).open("rb"):
                raise AssertionError("removed source opened")
        except PermissionError as exc:
            check(str(exc) == "removed source" and audit["denied"] == ["claude"], "unexpected denial")
    return audit


def validate(meta, body, session, current, roster):
    check(meta["session"] == session, "old session")
    check(meta["view"] == asdict(current), "old view")
    allowed = {0: SOURCES, 2: SOURCES[:1]}.get(current.removed)
    check(allowed and tuple(meta["sources"]) == allowed, "forbidden source")
    check(digest(body) == roster, "incorrect feedback roster")
    check(type(meta["serial"]) is int and 0 <= meta["serial"] < 2**62, "serial")
    return allowed


def owner(wire, manifest, repo, binary, path):
    hello, empty = wire.receive()
    check(not empty and hello["pin"] == PIN and digest(binary.read_bytes()) == hello["image"],
          "owner profile")
    plan = make_plan(manifest, hello["image"], hello["roster"])
    with closing(Service(path, plan, expected=hello["issuer"])) as service:
        session = secrets.token_hex(32)
        wire.send(dict(session=session))
        done = False
        while True:
            request, body = wire.receive()
            if request == {"stop": True} and not body:
                return
            current = service.view()
            try:
                sources = validate(request, body, session, current, hello["roster"])
                if done:
                    raise Refused("retired job")
                serial = request["serial"]
                approved = service.commit(6, serial * 2, current)
            except ValueError as exc:
                wire.send(dict(refused=str(exc)))
                continue
            done = True
            audit = archive_boundary(repo, sources)
            tools, db = source_tools(repo)
            pilot = recover(db, body)
            check(service.view() == current, "changed before dispatch")
            total, jobs = dispatch(manifest, repo, sources, binary)
            check(tuple(audit["opened"]) == sources and service.view() == current, "source drift")
            numerical(manifest, "combined" if not current.removed else "gpt", total)
            meta, delta = corrections(tools, db, pilot, total)
            note = dict(parent=digest(pack(total)), meta=meta)
            rebuilt = total + verify_feedback(manifest, total, note, delta)
            model = numerical(manifest, "corrected" if not current.removed else "reconstructed", rebuilt)
            check(approved.heads == root(model), "wrong result")
            check(service.commit(6, serial * 2 + 1, current) == approved, "changed before release")
            wire.send(dict(archive=audit, jobs=jobs, feedback=note), pack(total) + delta)
