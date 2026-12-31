"""Exact canonical envelope wire codec; original immutable ledger is unchanged."""
import hashlib
from binary_primitives import Reader, Writer
from affine_exact import Line, Rejected, BudgetRejected, canonical_envelope
from ledger_model import (Context, Addition, Removal, State, canonical_json, context_wire,
                          payload_bytes, validate_tag, validate_sha)
from envelope_ledger import operation, require_context, validate_addition, apply

MAGIC = b'HAC1'
ADD, REMOVE = 1, 2


def context_digest(context, work):
    work.begin('binary_context_digest')
    data = canonical_json(context_wire(context))
    work.counts['binary_context_bytes_hashed'] = work.counts.get('binary_context_bytes_hashed', 0) + len(data)
    value = hashlib.sha256(data).digest()
    work.end('binary_context_digest')
    return value


def encode_message(context, message, *, trace=None):
    def calculate(work):
        if type(message) not in (Addition, Removal):
            raise Rejected('only Addition and Removal can be encoded')
        require_context(context, message.context, work)
        if type(message) is Addition:
            validate_addition(context, message, work)
        else:
            validate_tag(message.tag, work.budget, work)
        writer = Writer(work)
        writer.block(MAGIC + bytes((ADD if type(message) is Addition else REMOVE,)))
        writer.block(context_digest(context, work))
        writer.tag(message.tag)
        if type(message) is Addition:
            writer.tag(message.origin)
            validate_sha(message.raw_sha256)
            writer.block(bytes.fromhex(message.raw_sha256))
            writer.uint(len(message.columns), work.budget.max_columns.bit_length())
            for column in message.columns:
                work.begin('binary_column_write')
                writer.uint(len(column), work.budget.max_batch_segments_per_column.bit_length())
                for segment in column:
                    work.begin('binary_line_write')
                    writer.fraction(segment.alpha)
                    writer.fraction(segment.beta)
                    work.end('binary_line_write')
                work.end('binary_column_write')
        return bytes(writer.data)
    return operation(context, trace, 'binary_encode_message', calculate)


def decode_message(context, packet, *, trace=None):
    def calculate(work):
        reader = Reader(packet, work)
        if reader.block(4) != MAGIC:
            raise Rejected('unknown binary magic/version')
        kind = reader.block(1)[0]
        if kind not in (ADD, REMOVE):
            raise Rejected('unknown binary message kind')
        if reader.block(32) != context_digest(context, work):
            raise Rejected('binary fixed-context identity mismatch')
        tag = reader.tag()
        if kind == REMOVE:
            reader.finish()
            return Removal(context, tag)
        origin = reader.tag()
        raw_sha256 = reader.block(32).hex()
        count = reader.uint(work.budget.max_columns.bit_length())
        if count != len(context.rows):
            raise Rejected('binary fixed-column count mismatch')
        columns = []
        for _ in range(count):
            work.begin('binary_column_read')
            count_lines = reader.uint(work.budget.max_batch_segments_per_column.bit_length())
            if not 1 <= count_lines <= work.budget.max_batch_segments_per_column:
                raise BudgetRejected('binary per-column active-line cap exceeded')
            lines = []
            for _ in range(count_lines):
                work.begin('binary_line_read')
                lines.append(Line(reader.fraction(), reader.fraction()))
                work.end('binary_line_read')
            work.begin('binary_envelope_rebuild')
            envelope = canonical_envelope(tuple(lines), context.domain, work,
                work.budget.max_batch_segments_per_column,
                work.budget.max_batch_segments_per_column)
            if tuple(Line(s.alpha, s.beta) for s in envelope) != tuple(lines):
                raise Rejected('binary active-line list is not canonical')
            work.end('binary_envelope_rebuild')
            columns.append(envelope)
            work.end('binary_column_read')
        reader.finish()
        addition = Addition(context, tag, origin, raw_sha256, tuple(columns))
        payload_bytes(addition, work)
        return addition
    return operation(context, trace, 'binary_decode_message', calculate)


def apply_packet(state, packet, *, trace=None):
    if trace is not None and (type(trace) is not dict or trace):
        raise Rejected('trace must be None or an empty ordinary dict')
    target = {} if trace is None else trace
    target.update(api='binary_apply_packet', status='running', completed=False,
                  decode={}, ledger_apply={})
    try:
        if type(state) is not State:
            raise Rejected('immutable ledger State required')
        message = decode_message(state.context, packet, trace=target['decode'])
        result = apply(state, message, trace=target['ledger_apply'])
        target.update(status='completed', completed=True)
        return result
    except BaseException as error:
        target.update(status='rejected', error_type=type(error).__name__, error=str(error))
        raise
