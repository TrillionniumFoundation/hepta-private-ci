"""Bounded raw replay of actual learned decisions, without oracle labels."""
import struct
import numpy as np
from run import BASE, sha, write


def pack(values, valid):
    return ((int(values[0]) & 65535) | ((int(values[1]) & 65535) << 16)
            | (int(valid[0]) << 32) | (int(valid[1]) << 33))


def export_replay(profile, x, states, artifact_sha, input_identity):
    folder = BASE / 'replay'
    folder.mkdir(exist_ok=True)
    chunks, buf, records = [], bytearray(), 0
    name = profile['name']
    def flush():
        if buf:
            path = folder / (name + '.' + str(len(chunks)).zfill(3) + '.bin')
            with path.open('xb') as f:
                f.write(buf)
            chunks.append(dict(path=str(path.relative_to(BASE)), bytes=len(buf),
                               sha256=sha(path), records=len(buf) // 40))
            buf.clear()
    def append(prior, op, address, payload, after):
        nonlocal records
        buf.extend(struct.pack('<QQQqQ', prior, op, address, payload, after))
        records += 1
        if len(buf) >= 384000:
            flush()
    carry = 0
    for row in range(4):
        append(carry, 2, 0, 0, 0)
        memory, valid, carry = [0, 0], [False, False], 0
        for t in range(x.shape[1]):
            prior = carry
            if states['gates'][row, t]:
                op, address = 1, int(np.argmax(x[row, t, 1:3]))
                payload = int(round(float(x[row, t, 0]) * 4096))
                memory[address], valid[address] = payload, True
            else:
                op, address, payload = 0, 0, 0
            carry = pack(memory, valid)
            append(prior, op, address, payload, carry)
    flush()
    report = dict(schema='hepta.memory-hold.learned-native-replay.v1', profile=name,
        gate_provenance='Actual frozen learned gate decisions; oracle kinds never used.',
        model_sha256=artifact_sha, input=input_identity, selected_episode_indices=[0, 1, 2, 3],
        initial_packed_state=0, episodes=4, events_per_episode=x.shape[1], reset_records=4,
        record_format='<QQQqQ', records=records, chunks=chunks,
        reset_semantics='Explicit new episode clears the previous numeric allocation; authority is host-owned.')
    write(folder / (name + '.manifest.json'), report)
    return report
