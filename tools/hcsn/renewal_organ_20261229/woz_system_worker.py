"""Offline numeric worker. Never parses language, reference data or commands."""
import sys
import json
from hashlib import sha256
import hia_q38 as h
import woz_system_core as core


def consume_stream(engine,source,sink):
    seen=sha256()
    made=sha256()
    n=0
    before=engine.calls
    while True:
        packet=source.read(9)
        if not packet:
            break
        if len(packet)!=9:
            raise ValueError('truncated numeric frame')
        out=core.consume(engine,packet[:5],packet[5:])
        sink.write(out)
        seen.update(packet)
        made.update(out)
        n+=1
    sink.flush()
    return dict(backend=engine.backend,n=n,h_calls=engine.calls-before,
                weights=core.WEIGHT_SHA256,input_sha256=seen.hexdigest(),
                output_sha256=made.hexdigest(),text_adapter_loaded='woz_system' in sys.modules,
                source_model_loaded='woz_cell' in sys.modules,service_actions=0)


if __name__=='__main__':
    stat=consume_stream(h.CarryNative(),sys.stdin.buffer,sys.stdout.buffer)
    print(json.dumps(stat,sort_keys=True),file=sys.stderr)
