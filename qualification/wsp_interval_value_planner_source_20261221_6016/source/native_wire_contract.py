"""SOURCE ONLY. Byte interface to the EXISTING seq48 head ABI, no loader/call.

New general codec is unexecuted and unqualified. The two-endpoint iid17 driver
is not reused by changing its labels/budget. A bounded general native runner,
actual fenv/memory checks and owner admission are still missing.
"""
from dataclasses import dataclass
import hashlib
import struct

import exact_words as ew
from planner_contracts import Pin, need, digest

EXPORT = "hia_saved_head_f64_seq48_v1"
KERNEL_SHA256 = "a9198b3b9a10478897af5bdf5d51de48dab1a6f176da563efef495fd65d0e49d"
HEADER, Q_BYTES, ROW_BYTES = 256,1176,424
MAX_CHUNK, MAX_TOTAL = 2048,13452
COMMITMENT_KEYS = {"owner","checkpoint","body_preprocess_profile","rows","problem"}


@dataclass(frozen=True)
class NativeWorldRows:
    world_id: str
    raw: bytes
    total: int
    source_pins: tuple
    rows_manifest: Pin


def prepare_world_rows(world, hidden_pin, hidden_raw, forward_pin, forward_raw, meter, journal):
    """Actual saved formats: H48.f64le and forward50.f64le whose first6 are
    q0..q5. Does not evaluate body, sigmoid or a continuation score.
    NativeWorldRows is admitted only after the provenance port binds BOTH
    complete artifacts to the SAME observed forward and original row axes.
    """
    n = len(world.masks)
    need(0 < n <= MAX_TOTAL, "existing native total cap")
    hidden_pin.check(hidden_raw); forward_pin.check(forward_raw)
    need(len(hidden_raw) == 384*n and len(forward_raw) == 400*n, "original complete saved row strides")
    rows = []
    for i,mask in enumerate(world.masks):
        h = hidden_raw[384*i:384*(i+1)]
        for k in range(48):
            word = ew.u64(h[8*k:8*(k+1)])
            need(ew.finite(word) and (word&ew.MAG64) <= 0x3ff0000000000000,
                 "all original H48 finite and absolute <=1")
            meter.take("native_H_domain_words")
        stop = forward_raw[400*i:400*i+8]
        call = forward_raw[400*i+32:400*i+40]
        put = forward_raw[400*i+40:400*i+48]
        need(stop == bytes(8) and ew.finite(ew.u64(call)) and ew.finite(ew.u64(put)),
             "original STOP+0 and both separately stored finite terminal words")
        need(len(mask) == 6 and all(type(x) is bool for x in mask) and any(mask), "complete original mask")
        m = sum((1<<j) for j,allowed in enumerate(mask) if allowed)
        rows.append(h+(0x3ff0000000000000).to_bytes(8,"little")+stop+call+put+m.to_bytes(8,"little"))
        meter.take("native_fixed_rows_prepared")
    raw = b"".join(rows)
    need(len(raw) == n*ROW_BYTES, "complete fixed native row payload")
    payload_pin = journal.save("native_rows/"+world.world_id+".source.json",
                               {"world_id":world.world_id,"row_bytes":ROW_BYTES,"rows":n,
                                "row_payload_sha256":hashlib.sha256(raw).hexdigest(),
                                "original_H48_sha256":hidden_pin.sha256,
                                "original_forward50_sha256":forward_pin.sha256,
                                "observation_identity_sha256":world.observation_identity.sha256,
                                "raw_world_sha256":world.raw_world.sha256,
                                "state_order":"complete original order","bias_one_added":True,
                                "new_body_or_sigmoid_calls":0})
    return NativeWorldRows(world.world_id,raw,n,(hidden_pin,forward_pin,world.observation_identity),payload_pin)


def header(first,n,total,commitments,generation):
    need(type(n) is int and 1 <= n <= MAX_CHUNK and type(first) is int and first >= 0 and
         type(total) is int and 1 <= total <= MAX_TOTAL and first+n <= total, "existing chunk/domain bounds")
    need(type(generation) is int and 0 <= generation < (1<<64) and
         set(commitments) == COMMITMENT_KEYS, "existing generation and five identity fields")
    out = bytearray(HEADER)
    out[:8] = b"HQ64HD01"
    struct.pack_into("<7Q",out,8,1,n,ROW_BYTES,147,8,first,total)
    for offset,key in ((64,"owner"),(96,"checkpoint"),(128,"body_preprocess_profile"),
                       (160,"rows"),(192,"problem")):
        out[offset:offset+32] = bytes.fromhex(digest(commitments[key]))
    struct.pack_into("<4Q",out,224,generation,1,0,0)
    return bytes(out)


def make_request(q147_actual_readback,world_rows,first,n,commitments,generation,checkpoint_pin,meter):
    """Caller must supply Q bytes projected from the actual complete gzip
    after one-coordinate/full-noncoordinate validation. The complete gzip SHA
    is required in the original checkpoint field, never a head-only digest.
    """
    need(type(q147_actual_readback) is bytes and len(q147_actual_readback) == Q_BYTES,
         "complete literal Q147 from actual model readback")
    need(commitments["checkpoint"] == checkpoint_pin.sha256 and
         commitments["rows"] == world_rows.rows_manifest.sha256,
         "complete gzip and declared complete row provenance manifest")
    bound = (1023+500)<<52
    for i in range(147):
        word = ew.u64(q147_actual_readback[8*i:8*(i+1)])
        need(ew.finite(word) and (word&ew.MAG64) <= bound, "actual native coefficient bound")
        meter.take("native_parameter_domain_words")
    expected = header(first,n,world_rows.total,commitments,generation)
    part = world_rows.raw[first*ROW_BYTES:(first+n)*ROW_BYTES]
    need(len(part) == n*ROW_BYTES, "full requested fixed rows")
    return expected+q147_actual_readback+part,expected


def parse_complete_return(raw,input_rows,n,meter):
    """Only AFTER separately accepted status0/read-only/canary/fenv receipt.
    This parsing routine itself cannot establish target execution provenance.
    """
    need(type(raw) is bytes and len(raw) == 48+56*n and raw[:8] == b"HFARGM01" and
         struct.unpack_from("<5Q",raw,8) == (1,n,6,56,0), "complete existing output ABI")
    need(len(input_rows) == ROW_BYTES*n, "same complete chunk rows")
    out = []
    for i in range(n):
        block = raw[48+56*i:48+56*(i+1)]
        row = input_rows[ROW_BYTES*i:ROW_BYTES*(i+1)]
        mask = ew.u64(block[:8])
        scores = tuple(ew.u64(block[8+8*a:16+8*a]) for a in range(6))
        need(mask == ew.u64(row[416:424]) and 1 <= mask <= 63 and all(ew.finite(x) for x in scores),
             "same masks and all six finite actual words")
        need(block[8:16] == row[392:400] and block[40:48] == row[400:408] and
             block[48:56] == row[408:416], "all STOP/Call/Put words identical")
        best = None
        for a in range(6):
            if not mask&(1<<a): continue
            if best is None: best = a
            else:
                meter.take("native_host_argmax_comparisons")
                if ew.compare(scores[a],scores[best]) > 0: best = a
        meter.take("native_host_argmax_rows")
        out.append(best)
    return tuple(out)
