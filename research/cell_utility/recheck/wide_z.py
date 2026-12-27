"""Four-peer adapter. Only the peer packet travels in compressed form."""
if __package__:
    import base64
    from hashlib import sha256
    from time import perf_counter_ns
    import zlib
    from .wide_peer import ROW,dispatch,decode,need


def restore(packet):
    limit = 72+128*ROW.size
    z = zlib.decompressobj()
    raw = z.decompress(packet,limit+1)
    need(len(raw)<=limit and z.eof and not z.unused_data and not z.unconsumed_tail,"extent")
    return raw


def forward(request):
    p = request.copy()
    start = perf_counter_ns()
    if p["phase"]:
        for side in ("left","right"):
            p[side] = base64.b64encode(restore(decode(p[side]))).decode()
    recv = perf_counter_ns()-start
    out = dispatch(p)
    start = perf_counter_ns()
    if "send" in out:
        z = zlib.compress(decode(out["send"]),6)
        out.update(send=base64.b64encode(z).decode(),length=len(z),stream=sha256(z).hexdigest())
    out.update(io=[recv,perf_counter_ns()-start],version=zlib.ZLIB_RUNTIME_VERSION)
    return out
