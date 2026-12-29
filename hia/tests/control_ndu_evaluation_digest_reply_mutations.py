"""Corrupt actual native replies while retaining the local expected context."""
import hashlib

from control_ndu_evaluation_digest_protocol import (
    MASK64, altered, record, sample, unpack_sample, word,
)

def negative_samples(selected):
    for case_index, stage, original in selected:
        expected, written, reply, workspace = unpack_sample(original)
        label = f"case-{case_index}-stage-{stage}"
        def emit(suffix, new_reply=reply, new_workspace=workspace, new_written=written):
            return (label + "-" + suffix,
                    sample(expected, new_written, new_reply, new_workspace))
        for offset in (*range(48), *range(80, 88)):
            changed = bytearray(reply); changed[offset] ^= 1
            yield emit(f"reply-metadata-{offset}", bytes(changed))
        work_offsets = (*range(64), *range(128, 320), *range(608, 640))
        for offset in work_offsets:
            changed = bytearray(workspace); changed[offset] ^= 1
            yield emit(f"workspace-metadata-{offset}", new_workspace=bytes(changed))
        for offset in range(48, 80):
            changed = bytearray(reply); changed[offset] ^= 1
            yield emit(f"reply-digest-{offset}", bytes(changed))
        if expected[0] == 3:
            for offset in range(320, 352):
                changed = bytearray(workspace); changed[offset] ^= 1
                yield emit(f"workspace-digest-{offset}", new_workspace=bytes(changed))
        for reply_offset, work_offset, kind in ((16, 608, "total"),
                                                (24, 616, "processed"),
                                                (32, 16, "canonical-bytes"),
                                                (80, 632, "vector-index")):
            value = (word(reply, reply_offset) + 1) & MASK64
            yield emit("coordinated-" + kind, altered(reply, reply_offset, value),
                       altered(workspace, work_offset, value))
        phase = 1 if expected[0] == 3 else 2
        yield emit("coordinated-phase", altered(reply, 40, phase),
                   altered(workspace, 8, phase))
        for value in (0, 87, 89, (1 << 32) - 1):
            yield emit(f"written-{value}", new_written=value)
        for length in (0, 1, 87, 89):
            changed = (reply + bytes(max(0, length - len(reply))))[:length]
            yield emit(f"reply-extent-{length}", changed)
        for length in (0, 639, 641):
            changed = (workspace + bytes(max(0, length - len(workspace))))[:length]
            yield emit(f"workspace-extent-{length}", new_workspace=changed)

def write_admission(path, frames, selected):
    expected = bytearray()
    negative_rows = []
    with path.open("xb") as stream:
        for raw in frames:
            operation = word(raw, 0)
            stream.write(record(raw))
            expected.append(2 if operation == 3 else 1)
        for label, raw in negative_samples(selected):
            stream.write(record(raw))
            expected.append(0)
            negative_rows.append(dict(label=label, bytes=len(raw),
                                      sha256=hashlib.sha256(raw).hexdigest()))
    metadata = dict(
        cases=len(expected), positive=len(frames), negative=len(negative_rows),
        mutation_source="All replies/workspaces are captured from actual native calls and admitted first.",
        local_expected_context_unchanged=True,
        coherent_digest_and_workspace_forgery_claimed_rejected=False,
        arbitrary_external_workspace_authentication_claimed=False,
        selected_actual_frames=len(selected), negative_cases=negative_rows,
        input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        expected_result_bytes=len(expected),
        expected_result_sha256=hashlib.sha256(expected).hexdigest())
    return bytes(expected), metadata
