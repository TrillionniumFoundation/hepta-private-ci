"""Own-process crash injection at declared transaction/acknowledgment boundaries."""

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path

from fixture import GROUP, inference_steps, open_qualified
from hepta_cells.component_types import digest
from hepta_cells.lifecycle import CellOwner


def write(path, record):
    with Path(path).open("x") as stream:
        json.dump(record, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("mode", choices=("adopt_after_member", "adopt_before_commit", "adopt_after_commit", "consume_complete", "consume_after_first", "consume_before_settle"))
    args = parser.parse_args()
    owner, source, candidates, report = open_qualified(args.root)
    if args.mode.startswith("adopt"):
        updates = 0

        def trace(statement):
            nonlocal updates
            if statement.startswith("UPDATE cells SET identity="):
                updates += 1
                if args.mode == "adopt_after_member" and updates == 2:
                    os._exit(71)
            if args.mode == "adopt_before_commit" and statement == "COMMIT":
                os._exit(72)

        owner.db.set_trace_callback(trace)
        owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report))
        if args.mode == "adopt_after_commit":
            os._exit(73)
        raise AssertionError("expected adoption fault boundary was not reached")
    accepted = owner.transition_receipt("joint:adopt")["accepted_snapshot"]
    if args.mode == "consume_after_first":
        original_step = CellOwner.step

        def interrupted(self, *args, **kwargs):
            original_step(self, *args, **kwargs)
            os._exit(74)

        CellOwner.step = interrupted
    elif args.mode == "consume_before_settle":
        def interrupted_settle(self, part, request_id, identity, result, elapsed_ns):
            intent = self.db.execute("SELECT fingerprint FROM intents WHERE partition=? AND request=?", (part.digest, request_id)).fetchone()
            write(args.root / "host-readback.json", {"partition_digest": part.digest, "request_id": request_id, "identity_digest": identity.digest, "request_digest": intent["fingerprint"], "result": asdict(result), "elapsed_ns": elapsed_ns, "pid": os.getpid()})
            os._exit(75)

        CellOwner._settle = interrupted_settle
    receipt = owner.consume(GROUP, "joint:consumer", accepted, inference_steps(args.root))
    write(args.root / "consumer-process.json", {"pid": os.getpid(), "receipt": receipt})
    owner.close()


if __name__ == "__main__":
    main()
