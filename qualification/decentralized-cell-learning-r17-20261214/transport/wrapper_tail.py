import pathlib
import sys


def transport_main():
    receipt_path = pathlib.Path.cwd() / 'transport_receipt.json'
    transport_require(not receipt_path.exists(), 'transport receipt already exists')
    verification_only = '--transport-verify-only' in sys.argv[1:]
    receipt = dict(schema='hepta.r17.lossless-transport-receipt.v1',
                   verification_only=verification_only, original_executed=False,
                   original_completed=False, reconstruction_complete=False)
    try:
        packed = base64.b85decode(TRANSPORT_MODEL_B85)
        bundle, original, identities = transport_restore(
            packed, TRANSPORT_PACKED_SHA, TRANSPORT_MODEL_SIZE, TRANSPORT_MODEL_SHA,
            TRANSPORT_BUNDLE_SHA, TRANSPORT_ENTRY_SHA)
        receipt.update(identities)
        receipt.update(reconstruction_complete=True,
                       reconstruction_cpu_seconds=_transport_clock.process_time()-_transport_cpu_start,
                       reconstruction_wall_seconds=_transport_clock.perf_counter()-_transport_wall_start)
        if not verification_only:
            receipt['original_executed'] = True
            namespace = {'__name__': '__main__', '__file__': 'r17_direct_cloud_task.py'}
            exec(compile(original, 'r17_direct_cloud_task.py', 'exec'), namespace)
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
        print(json.dumps({'transport_receipt': str(receipt_path),
                          'reconstruction_complete': receipt['reconstruction_complete'],
                          'original_executed': receipt['original_executed'],
                          'outer_wall_seconds': receipt['outer_wall_seconds']}), flush=True)


transport_main()
