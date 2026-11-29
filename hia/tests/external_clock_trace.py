"""Independently read every original/current external-clock observation."""
import io
import struct

from datetime_calendar_oracle.custody import require

MAGIC = b'CODEX_EXTERNAL_CLOCK_OBSERVATIONS_V1\0'
DURATION_ERROR = 'external sleep duration is outside the supported range'
DATE_ERROR = 'external sleep deadline is outside the supported range'
RESPONSE_ERROR = 'current-time response is outside the supported range'
CAUSE = 'Source duration value is out of range for the target type'


def exact(stream, size):
    data = stream.read(size)
    require(len(data) == size, "external-clock transcript is truncated")
    return data


def text(stream):
    size, = struct.unpack('<I', exact(stream, 4))
    require(size <= 2048, "external-clock error text exceeds its complete bound")
    return exact(stream, size).decode()


def pair(stream, response_seconds=None):
    values = []
    for _ in range(2):
        size, = struct.unpack('<I', exact(stream, 4))
        require(size <= 4096, "external-clock observation exceeds its complete bound")
        values.append(exact(stream, size))
    require(values[0] == values[1], "actual original/current clock observations differ")
    value = values[0]
    require(value and value[0] in (0, 1), "clock observation tag differs")
    if value[0] == 1:
        require(len(value) == 13, "clock DateTime observation is not complete")
        seconds, nanos = struct.unpack('<qI', value[1:])
        if response_seconds is not None:
            require((seconds, nanos) == (response_seconds, 0), "seconds-only response value differs")
        return None
    data = io.BytesIO(value[1:])
    flags = exact(data, 2)
    display, alternate, debug = text(data), text(data), text(data)
    count, = struct.unpack('<I', exact(data, 4))
    require(count in (1, 2), "original error chain count differs")
    causes = [text(data) for _ in range(count)]
    require(data.read(1) == b'', "clock error has trailing unobserved fields")
    if response_seconds is not None:
        require(display == RESPONSE_ERROR, "response error category differs")
    else:
        require(display in (DURATION_ERROR, DATE_ERROR), "deadline error category differs")
    if display == DURATION_ERROR:
        require(flags == b'\x01\x01' and causes == [DURATION_ERROR, CAUSE],
                "original concrete duration error or source chain differs")
        require(alternate == DURATION_ERROR + ': ' + CAUSE
                and debug == DURATION_ERROR + '\n\nCaused by:\n    ' + CAUSE,
                "duration error formatting differs")
    else:
        require(flags == b'\0\0' and causes == [display]
                and alternate == debug == display, "original range error formatting differs")
    return display


def audit_trace(trace, inputs):
    counts = dict(input_cases=0, deadlines=0, duration_errors=0, date_errors=0,
                  responses=0, response_errors=0, outside_typed_domain=0)
    comparisons = 0
    with trace.open('rb') as stream, inputs.open('rb') as source:
        require(exact(stream, len(MAGIC)) == MAGIC, "clock transcript version differs")
        while frame := source.read(40):
            require(len(frame) == 40 and exact(stream, 40) == frame, "complete clock input sequence differs")
            kind, seconds, _, _, _ = struct.unpack('<Qq3Q', frame)
            require(kind <= 3, "clock input category differs")
            counts['input_cases'] += 1
            result = pair(stream, seconds)
            counts['responses'] += 1
            counts['response_errors'] += int(result is not None)
            comparisons += 1
            typed = exact(stream, 1)
            require(typed in (b'\0', b'\x01'), "clock typed-admission flag differs")
            if typed == b'\x01':
                result = pair(stream)
                counts['deadlines'] += 1
                counts['duration_errors'] += int(result == DURATION_ERROR)
                counts['date_errors'] += int(result == DATE_ERROR)
                comparisons += 1
            else:
                counts['outside_typed_domain'] += 1
        require(stream.read(1) == b'', "clock transcript has unaccounted trailing bytes")
    return counts, comparisons
