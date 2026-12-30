import pathlib
import sys


def transport_main():
    receipt_path = pathlib.Path.cwd() / 'gate_compact_transport.json'
    transport_require(not receipt_path.exists(), 'compact receipt already exists')
    verification_only = '--compact-verify-only' in sys.argv[1:]
    original_verify = '--verify-only' in sys.argv[1:]
    receipt = dict(
        schema='hepta.r18.gate-compact-transport-receipt.v1',
        compact_verification_only=verification_only,
        original_verify_only_requested=original_verify,
        original_benchmark_requested=not verification_only and not original_verify,
        original_executed=False, original_completed=False, reconstruction_complete=False,
        clock_scope='Observed from first wrapper clock to before final receipt serialization; '
                    'excludes interpreter startup/source compilation and final receipt write; '
                    'self CPU excludes child CPU. Provider process duration is separate.',
        benchmark_completion_source='gate_perf_execution.json and its artifact, when present')
    try:
        packed = base64.b85decode(TRANSPORT_MODEL_B85)
        pack, original, identities = transport_restore(
            packed, TRANSPORT_PACKED_SHA, TRANSPORT_MODEL_SIZE, TRANSPORT_MODEL_SHA,
            TRANSPORT_PACK_SHA, TRANSPORT_HEADER_SHA, TRANSPORT_COMPRESSED_SHA,
            TRANSPORT_ENTRY_SHA)
        receipt.update(identities)
        receipt.update(
            reconstruction_complete=True,
            reconstruction_cpu_seconds=_transport_clock.process_time()-_transport_cpu_start,
            reconstruction_wall_seconds=_transport_clock.perf_counter()-_transport_wall_start)
        if not verification_only:
            receipt['original_executed'] = True
            namespace = {'__name__': '__main__', '__file__': 'r18_gate_cloud_task.py'}
            exec(compile(original, 'r18_gate_cloud_task.py', 'exec'), namespace)
            receipt['original_completed'] = True
    except BaseException as error:
        receipt['error_type'] = type(error).__name__
        receipt['error'] = str(error)[:1000]
        if isinstance(error, SystemExit):
            receipt['original_exit_code'] = error.code
        raise
    finally:
        if 'reconstruction_wall_seconds' not in receipt:
            receipt['reconstruction_cpu_seconds'] = _transport_clock.process_time()-_transport_cpu_start
            receipt['reconstruction_wall_seconds'] = _transport_clock.perf_counter()-_transport_wall_start
        receipt['outer_self_cpu_seconds'] = _transport_clock.process_time()-_transport_cpu_start
        receipt['outer_wall_seconds'] = _transport_clock.perf_counter()-_transport_wall_start
        with receipt_path.open('x') as stream:
            json.dump(receipt, stream, indent=2, sort_keys=True)
            stream.write('\n')
        print(json.dumps({'compact_transport_receipt': str(receipt_path),
                          'reconstruction_complete': receipt['reconstruction_complete'],
                          'original_executed': receipt['original_executed'],
                          'outer_wall_seconds': receipt['outer_wall_seconds']}), flush=True)


transport_main()
