"""Read every original/current result pair without trusting summary counters."""
import struct

from datetime_calendar_oracle.custody import require

MAGIC = b"codex.hia.state-timestamp-callers.v1\0"


def exact(stream, size):
    data = stream.read(size)
    require(len(data) == size, "timestamp observation stream is truncated")
    return data


def pair(stream):
    values = []
    for _ in range(2):
        size, = struct.unpack('<I', exact(stream, 4))
        require(size <= 256, "timestamp observation exceeds its complete result bound")
        values.append(exact(stream, size))
    require(values[0] == values[1], "actual original/current caller results differ")
    return values[0]


def audit_trace(trace, inputs):
    counts = dict(input_cases=0, typed_valid=0, outside_typed_domain=0,
                  seconds_valid=0, milliseconds_valid=0)
    comparisons = 0
    with trace.open('rb') as stream, inputs.open('rb') as source:
        require(exact(stream, len(MAGIC)) == MAGIC, "timestamp trace version differs")
        while frame := source.read(24):
            require(len(frame) == 24 and exact(stream, 24) == frame,
                    "timestamp input sequence differs")
            operation, argument, _ = struct.unpack('<QqQ', frame)
            require(operation <= 4, "timestamp input operation differs")
            counts['input_cases'] += 1
            for unit, field in [('seconds', 'seconds_valid'), ('millis', 'milliseconds_valid')]:
                value = pair(stream)
                comparisons += 1
                if value[:1] == b'\x01':
                    require(len(value) == 21, "successful DateTime observation differs")
                    counts[field] += 1
                else:
                    expected = b'\0' + f'invalid unix timestamp {unit}: {argument}'.encode()
                    require(value == expected, "original error text differs")
            typed = exact(stream, 1)
            require(typed in (b'\0', b'\x01'), "typed DateTime admission flag differs")
            if typed == b'\x01':
                require(operation == 0 and len(pair(stream)) == 8,
                        "typed accessor observation differs")
                counts['typed_valid'] += 1
                comparisons += 1
            else:
                counts['outside_typed_domain'] += 1
        require(stream.read(1) == b'', "timestamp trace has unaccounted trailing bytes")
    return counts, comparisons
