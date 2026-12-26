"""A distinct third process owns the submitted input until the next admission."""
from collections import Counter
import json
import os
from struct import Struct
from time import perf_counter_ns, process_time_ns

from .....stream import require
from ..engine import CTX, SEQ, METRICS
from ..combine.sender import pair
from ..writes.instrumentation import Measured, TOTALS, process
from .storage import host_db, verify

HOST_CUTS = ("before_admission", "after_admission", "reply_received", "published")
LOWER_CUTS = ("reader_ack", "before_commit", "second_staged", "end_receipt")
CUTS = HOST_CUTS+LOWER_CUTS
DETAIL = Struct(">5I")


def serve(root, mode, fault, known, source, target, ask, receive):
    db = None if mode == "ram" else Measured(host_db(root))
    record = db.execute("SELECT i,op,result FROM last WHERE id=1").fetchone() if db else None
    cursor, prior, cached = record or (known, None, None)
    TOTALS.clear()
    before, work = process(), Counter(cpu=0, retry_cpu=0, logical=0, sent=0, returned=0, retries=0,
                                      retry_sent=0, retry_returned=0)
    target.send_bytes(b"K")
    while True:
        packet = source.recv_bytes()
        if not packet:
            if db:
                db.close()
            work.update(db_wchar=TOTALS["wchar"], db_syscw=TOTALS["syscw"], transactions=TOTALS["tx"])
            work.update({k: v-before[k] for k, v in process().items()})
            target.send_bytes(json.dumps(work, sort_keys=True).encode())
            return
        cpu = process_time_ns()
        index, = SEQ.unpack(packet[1:5])
        retry, op = packet[:1] != b"!", packet[5:]
        if packet[:1] == b"?":
            require(not op, "retry is index only")
            if index != cursor or prior is None:
                target.send_bytes(b"N")
                continue
            op = prior
        else:
            require(op and (index == cursor+1 or (db is None and prior is None and index == cursor)),
                    "host must issue in sequence")
            if db is not None:
                with db:
                    db.execute("INSERT OR REPLACE INTO last VALUES (1,?,?,NULL)", (index, op))
                    if fault == "before_admission" and index == 2:
                        os._exit(93)
                work["logical"] += len(op)
            elif fault == "before_admission" and index == 2:
                os._exit(93)
            cursor, prior, cached = index, op, None
            if fault == "after_admission" and index == 2:
                os._exit(93)
        work["retries"] += int(retry)
        sent = returned = child_sent = child_returned = duplicates = 0
        if cached is None:
            request = SEQ.pack(index)+op
            ask.send_bytes(request)
            try:
                reply = receive.recv_bytes()
            except EOFError:
                os._exit(94)
            if fault == "reply_received" and index == 2:
                os._exit(93)
            _, child_sent, child_returned, duplicates, _, _ = METRICS.unpack(reply[:METRICS.size])
            cached = reply[METRICS.size:]
            sent, returned = len(request), len(reply)
            prefix = "retry_" if retry else ""
            work[prefix+"sent"] += sent
            work[prefix+"returned"] += returned
            if mode == "output":
                with db:
                    db.execute("UPDATE last SET result=? WHERE id=1", (cached,))
                work["logical"] += len(cached)
        if fault == "published" and index == 2:
            os._exit(93)
        work["retry_cpu" if retry else "cpu"] += process_time_ns()-cpu
        target.send_bytes(b"Y"+DETAIL.pack(sent, returned, child_sent, child_returned, duplicates)+cached)


class Host:
    def __init__(self, root, mode, strategy, fault="none"):
        tick = perf_counter_ns()
        verify(root, mode)
        require(fault in ("none", *CUTS), "fault")
        self.endpoint = pair(root, strategy, fault if fault in LOWER_CUTS else "none")
        source, self.tx = CTX.Pipe(duplex=False)
        self.rx, target = CTX.Pipe(duplex=False)
        args = (root, mode, fault, self.endpoint.known, source, target, self.endpoint.to_sender, self.endpoint.from_sender)
        self.child = CTX.Process(target=serve, args=args)
        self.child.start()
        source.close()
        target.close()
        require(self.rx.recv_bytes() == b"K", "host not ready")
        self.ready_ns = perf_counter_ns()-tick
        self.failed, self.fault, self.detail = False, fault, None

    def step(self, index, op=None, *, replay=False):
        # Durable lookup accepts only a sequence number. RAM retry charges reissued source input.
        self.tx.send_bytes(b"?"+SEQ.pack(index) if op is None else (b"~" if replay else b"!")+SEQ.pack(index)+op)
        try:
            reply = self.rx.recv_bytes()
        except EOFError:
            self.failed = True
            return None
        if reply == b"N":
            self.detail = (0, 0, 0, 0, 0)
            return b""
        require(reply[:1] == b"Y", "unexpected host result")
        self.detail = DETAIL.unpack(reply[1:1+DETAIL.size])
        return reply[1+DETAIL.size:]

    def close(self):
        result = {}
        if not self.failed:
            self.tx.send_bytes(b"")
            result["host"] = json.loads(self.rx.recv_bytes())
        self.tx.close()
        self.rx.close()
        self.child.join()
        lower_failed = self.failed and self.fault in LOWER_CUTS
        expected = (94 if lower_failed else 93) if self.failed else 0
        require(self.child.exitcode == expected, "host exit code")
        self.child.close()
        self.endpoint.failed = lower_failed
        result.update(self.endpoint.close())
        return result
