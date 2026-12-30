"""Generate a local, bounded V11 entry point around the pinned Full166 row loop.

External calls own distinct input, output and private scratch roots. No arbitrary
caller checkpoint is imported. HCSG011 is an experimental host wire revision.
"""
from hashlib import sha256
import struct
from time import perf_counter_ns as now

SOURCE_SHA = "5174c5ac16826397e67f704aba52413002cbaae8f19267cf7b7f1b354564c719"
TAG = b"HCSG011\0"
PAUSE = 14
BAD_SEGMENT = 13
COUNT = 4064


def check(ok, why):
    if not ok:
        raise ValueError(why)


def derived_source(source):
    check(sha256(source).hexdigest() == SOURCE_SHA, "unexpected v11 source")
    first, tail = source.decode().split("\nfn q_cache(", 1)

    def replace(a, b):
        nonlocal first
        check(first.count(a) == 1, "unexpected f0 anchor")
        first = first.replace(a, b)

    replace("13846357266875208", str(int.from_bytes(TAG, "little")))
    replace('  v50:bool = compare.eq(v49,v44)', '''  v283:usize = const() {"value":16}
  v284:usize = int.add.checked(v44,v283)
  v50:bool = compare.eq(v49,v284)''')
    replace('  branch v72 b_initialize(v65,v66,v67,v68,v69) b_nonfinite_parameter()',
            '''  branch v72 b_segment(v65,v66,v67,v68,v69) b_nonfinite_parameter()
block b_segment(v285:readbuf,v286:mutbuf,v287:mutbuf,v288:usize,v289:usize)
  v290:usize = buffer.len(v285)
  v291:usize = const() {"value":16}
  v292:usize = int.sub.checked(v290,v291)
  v293:u64 = buffer.load.u64.le(v285,v292)
  v294:usize = const() {"value":8}
  v295:usize = int.sub.checked(v290,v294)
  v296:u64 = buffer.load.u64.le(v285,v295)
  v297:usize = const() {"value":4064}
  v298:u64 = buffer.load.u64.le(v287,v297)
  v299:bool = compare.eq(v298,v293)
  v300:u64 = int.cast(v288) {"mode":"checked"}
  v301:bool = compare.lt(v293,v296)
  v302:bool = compare.le(v296,v300)
  v303:bool = bool.and(v301,v302)
  v304:bool = bool.and(v299,v303)
  branch v304 b_span(v285,v286,v287,v288,v289,v293,v296) b_bad_segment()
block b_span(v305:readbuf,v306:mutbuf,v307:mutbuf,v308:usize,v309:usize,v310:u64,v311:u64)
  v312:u64 = int.sub.checked(v311,v310)
  v313:u64 = const() {"value":3}
  v314:bool = compare.le(v312,v313)
  branch v314 b_choose(v305,v306,v307,v308,v309,v310) b_bad_segment()
block b_choose(v315:readbuf,v316:mutbuf,v317:mutbuf,v318:usize,v319:usize,v320:u64)
  v321:u64 = const() {"value":0}
  v322:bool = compare.eq(v320,v321)
  v323:usize = int.cast(v320) {"mode":"checked"}
  branch v322 b_initialize(v315,v316,v317,v318,v319) b_loop(v315,v316,v317,v318,v319,v323)
block b_bad_segment()
  v324:u32 = const() {"value":13}
  ret(v324)''')
    replace('  jump b_loop(v238,v239,v240,v241,v242,v248)',
            '''  v325:usize = buffer.len(v238)
  v326:usize = const() {"value":8}
  v327:usize = int.sub.checked(v325,v326)
  v328:u64 = buffer.load.u64.le(v238,v327)
  v329:u64 = int.cast(v248) {"mode":"checked"}
  v330:bool = compare.eq(v329,v328)
  v331:bool = compare.lt(v248,v241)
  v332:bool = bool.and(v330,v331)
  branch v332 b_pause() b_loop(v238,v239,v240,v241,v242,v248)
block b_pause()
  v333:u32 = const() {"value":14}
  ret(v333)''')
    return (first + "\nfn q_cache(" + tail).encode()


def borrowed(machine, roots):
    from hepta.hia_program_runtime import _View
    return machine.invoke(machine.functions["f0"], [_View(r, j != 0) for j, r in enumerate(roots)])[0]


def machine(checked):
    from hepta.hia_program_runtime import _Machine
    from tests.test_hia_hcsn_full166_sequence import VM_STEPS, VM_HEAP, VM_DEPTH
    check((VM_STEPS, VM_HEAP, VM_DEPTH) == (1_000_000, 16_384, 8), "budget drift")
    return _Machine(checked, VM_STEPS, VM_HEAP, None, VM_DEPTH)


def owners(raw, out_size, work_size):
    from hepta.hia_program_runtime import _Owner
    return [_Owner(-1, bytearray(TAG + raw[8:] + bytes(16))),
            _Owner(-2, bytearray(b"\xa5"*out_size)), _Owner(-3, bytearray(work_size))]


def stamp(roots):
    h = sha256()
    # Private, fixed extents. Hash all three buffers in order for continuity.
    for r in roots:
        h.update(r.data)
    return h.digest()


def resume(checked, packet, schedule):
    """No external resumption handle. Every invocation has a fresh, bounded VM."""
    from tools.hia_hcsn_sequence_reference import sizes
    begin = now()
    check(packet[:8] == b"HCSF011\0" and len(packet) >= 32, "frame")
    version, n, t = struct.unpack_from("<QQQ", packet, 8)
    check(version == 1 and t <= 1, "frame")
    expected, out_n, work_n = sizes(n, bool(t))
    check(len(packet) == expected and max(expected+16, out_n, work_n) <= 1 << 20, "extent")
    check(all(type(x) is int and 1 <= x <= 3 for x in schedule) and sum(schedule) == n, "schedule")
    roots = owners(packet, out_n, work_n)
    start, ticks, seal, states, final = 0, [], None, [], False
    src, dst, work = (r.data for r in roots)
    prefix = memoryview(src)[:-16]
    input_pin = sha256(prefix).digest()
    initial_out = sha256(dst).digest()
    created = allocations = peak = 0
    make_time = run_time = 0
    for length in schedule:
        if seal is not None:
            check(stamp(roots) == seal, "interrupted or altered continuation")
        stop = start + length
        struct.pack_into("<QQ", src, expected, start, stop)
        t0 = now()
        vm = machine(checked)
        t1 = now()
        status = borrowed(vm, roots)
        t2 = now()
        make_time += t1-t0
        run_time += t2-t1
        check(sha256(prefix).digest() == input_pin and struct.unpack_from("<QQ", src, expected) ==
              (start, stop), "input changed")
        check(status == (0 if stop == n else PAUSE), "segment status " + str(status))
        check(struct.unpack_from("<Q", work, COUNT)[0] == stop, "lost prefix statistics")
        r = vm.resources()
        check(r["live_owners"] == r["live_bytes"] == r["live_local_loans"] == 0 and
              r["owners_created"] == r["owners_dropped"] and r["allocations"] == r["frees"],
              "resource leak")
        ticks.append(vm.steps)
        peak = max(peak, r["peak_bytes"])
        created += r["owners_created"]
        allocations += r["allocations"]
        # Same State400, cache, gains, and statistics across trace modes.
        states.append(sha256(memoryview(work)[:4184]).digest())
        if stop < n:
            check(sha256(dst).digest() == initial_out, "early publication")
            seal = stamp(roots)
        else:
            final = True
        start = stop
    check(final and created == 12+15*n and allocations == 11+15*n, "completion or allocations")
    output = bytes(dst)
    elapsed = now()-begin
    hashed = ((len(prefix)+len(dst)) + len(schedule)*(len(prefix)+4184)
              + (len(schedule)-1)*(len(dst)+2*sum(len(root.data) for root in roots)))
    return output, states, dict(vm_steps=ticks, peak_owner_bytes=peak, owners=created,
                                allocations=allocations, external_bytes=[len(r.data) for r in roots],
                                hash_input_bytes=hashed, trailer_writes=16*len(schedule),
                                total_ns=elapsed, create_vm_ns=make_time, invoke_ns=run_time,
                                other_host_ns=elapsed-make_time-run_time)
