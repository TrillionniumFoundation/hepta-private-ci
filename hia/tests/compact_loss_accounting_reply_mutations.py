"""Probe the real typed decoder using frozen-original replies, including known-status forgeries."""
import struct
from compact_loss_accounting_protocol import REPLY, INVALID, SHORT, records, put, word

def admission_records(values, sources, replies):
    assert len(values) == len(sources) == len(replies)
    rows, metadata = [], []
    def add(index, label, source, reply, written, admitted):
        specification = source + values[index].record()[128:]
        assert len(specification) == 136 and len(source) == 128 and len(reply) == REPLY
        rows.append(records((specification, source, bytes(reply), struct.pack("<I", written),
                             bytes((int(admitted),)))))
        metadata.append(dict(index=len(metadata), whole_case=index, label=label,
                             expected_admitted=admitted))
    for index, (case, source, reply) in enumerate(zip(values, sources, replies)):
        status = word(reply, 8)
        assert status in (0, 1, 2)
        add(index, case.label + "/original", source, reply, REPLY, True)
        for forged in (0, 1, 2):
            if forged == status:
                continue
            changed = bytearray(reply)
            put(changed, 8, forged)
            add(index, case.label + "/forged-known-status-" + str(forged),
                source, changed, REPLY, False)
    for profile in (0, 1):
        index = next(i for i, case in enumerate(values)
                     if case.profile == profile and case.counts == (0,) * 14 and not case.tamper_digest)
        source, reply = sources[index], replies[index]
        for offset in (*range(8), *range(16, 160)):
            changed = bytearray(reply)
            changed[offset] ^= 1
            add(index, "framing-byte-" + str(offset), source, changed, REPLY, False)
        for status in (3, 1 << 32, (1 << 32) + 1, 1 << 63, (1 << 64) - 1):
            changed = bytearray(reply)
            put(changed, 8, status)
            add(index, "unknown-status-" + str(status), source, changed, REPLY, False)
        for written in (0, 1, REPLY - 1, REPLY + 1, SHORT, INVALID):
            add(index, "written-" + str(written), source, reply, written, False)
        for offset, value in ((0, 0), (0, 2), (0, (1 << 64) - 1),
                              (8, 2), (8, (1 << 32)), (8, (1 << 64) - 1)):
            changed_source = bytearray(source)
            put(changed_source, offset, value)
            changed_reply = bytearray(reply)
            changed_reply[16:144] = changed_source
            add(index, "coordinated-source-header-" + str(offset) + "-" + str(value),
                bytes(changed_source), changed_reply, REPLY, False)
        if profile == 0:
            for offset in range(80, 128, 8):
                changed_source = bytearray(source)
                put(changed_source, offset, 1)
                changed_reply = bytearray(reply)
                changed_reply[16:144] = changed_source
                add(index, "coordinated-legacy-inactive-" + str(offset),
                    bytes(changed_source), changed_reply, REPLY, False)
    assert sum(row["expected_admitted"] for row in metadata) == len(values)
    return records(rows), metadata
