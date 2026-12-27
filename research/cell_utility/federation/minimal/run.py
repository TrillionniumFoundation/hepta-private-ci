"""Observe a real owner restart and a per-source re-extraction on the frozen pilot only."""
import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict
import json
from pathlib import Path
import tempfile

from prefix import root
from student.retail import check, source_tools
from withdrawal.authority import Service

from ..blocks import SIZE, SOURCES, digest, unpack
from ..register import panel
from ..study import numerical, reject
from ..transport import Peer, PIN, registration, traffic
from ..workers import verify_feedback
from .owner import make_plan, owner, tag


def refuse(peer, header, roster, reason):
    peer.send(header, roster)
    check(peer.receive() == (dict(refused=reason), b""), "unexpected admission")


def observe(repo, binary, path):
    manifest = registration()
    _, db = source_tools(repo)
    roster = b"".join(tag(*p) for p in panel(db, repo, "feedback"))
    image = digest(binary.read_bytes())
    plan = make_plan(manifest, image, digest(roster))
    runs, wire = [], Counter()
    with closing(Service(path, plan, initialize=True)) as service:
        hello = dict(issuer=service.issuer, pin=PIN, image=image, roster=digest(roster))
        for serial, (sources, base, trained) in enumerate(
                ((SOURCES, "combined", "corrected"), (SOURCES[:1], "gpt", "reconstructed"))):
            if serial:
                # Previous owner and all its children have exited.
                service.update(original, "claude")
            view = service.view()
            with closing(Peer(owner, repo, binary, path)) as peer:
                peer.send(hello)
                reply, blank = peer.receive()
                check(not blank, "unexpected bytes")
                request = dict(session=reply["session"], view=asdict(view), sources=list(sources),
                               serial=serial)
                if serial:
                    refuse(peer, first, roster, "old session")
                    refuse(peer, dict(first, session=reply["session"]), roster, "old view")
                    refuse(peer, dict(request, sources=list(SOURCES)), roster, "forbidden source")
                    refuse(peer, request, roster[:-1], "incorrect feedback roster")
                    refuse(peer, dict(request, serial=0), roster, "replay")
                else:
                    original, first = view, request
                peer.send(request, roster)
                payload, blocks = peer.receive()
                check(len(blocks) == 2 * SIZE, "aggregate size")
                total = unpack(blocks[:SIZE])
                delta = verify_feedback(manifest, total, payload["feedback"], blocks[SIZE:])
                if serial:
                    reject("wrong feedback lineage", verify_feedback, manifest, total, *prior)
                else:
                    prior = payload["feedback"], blocks[SIZE:]
                    refuse(peer, request, roster, "retired job")
                peer.send(dict(stop=True))
                wire.update(peer.traffic)
                runs.append(dict(archive=payload["archive"], jobs=payload["jobs"],
                                 owner_link=traffic(peer.traffic),
                                 base=root(numerical(manifest, base, total)),
                                 corrected=root(numerical(manifest, trained, total + delta)),
                                 corrections=payload["feedback"]["meta"]["rows"]))
        journal = service.db.execute("SELECT nonce,revision FROM admissions ORDER BY nonce").fetchall()
        check(journal == [(0, 0), (1, 0), (2, 1), (3, 1)], "unexpected log")
    jobs = [j for r in runs for j in r["jobs"]]
    sent, received = (sum(j[key] for j in jobs) for key in ("stdin", "stdout"))
    link = traffic(wire)
    return dict(pin=PIN, worker_source=digest(Path(__file__).with_name("worker.rs").read_bytes()),
                admitted=journal, runs=runs, rejected=["retired job", "old session", "old view",
                "forbidden source", "incorrect feedback roster", "replay", "old feedback"],
                jobs=len(jobs), fields=["64 binary features", "stage", "action"],
                costs=dict(worker_input=sent, worker_output=received, owner_links=link,
                           application_bytes=sent + received + link["bytes"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tau_root", type=Path)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result = observe(args.tau_root.resolve(), args.worker.resolve(), Path(tmp) / "owner.db")
    print(json.dumps(result, indent=2, sort_keys=True))
