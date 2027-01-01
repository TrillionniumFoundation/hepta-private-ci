"""Freeze one declared finite catalog; identity hashes do not verify its provenance."""
from fractions import Fraction
from hashlib import sha256
from ._types import (FrozenEpoch, MAX_CATALOG, MAX_ID, _SEAL, made,
                     ratio_record, context_record)
from ._work import operation, uint


def _identifier(value, run):
    if type(value) is not str or not 1 <= len(value) <= MAX_ID:
        raise TypeError("bounded nonempty identifier string required")
    run.work["catalog_characters_reserved"] += len(value)
    if not value.isascii() or any(not 33 <= ord(c) <= 126 for c in value):
        raise ValueError("identifiers require visible ASCII without spaces")
    return value


def _feed(hasher, payload, run):
    for block in (len(payload).to_bytes(4, "big"), payload):
        run.work["hash_update_attempts"] += 1
        run.work["hash_bytes_submitted"] += len(block)
        hasher.update(block)


def checked_epoch(epoch):
    if type(epoch) is not FrozenEpoch or getattr(epoch, "_seal", None) is not _SEAL:
        raise TypeError("validated FrozenEpoch required")
    return epoch


def bind_scope(epoch, row_index, function_index, run):
    e = checked_epoch(epoch)
    row = uint(row_index, len(e._rows) - 1, "row index", run)
    function = uint(function_index, len(e._functions) - 1, "function index", run)
    run.work["scope"] = dict(epoch_id=e._epoch_id, catalog_sha256=e._digest,
        R=len(e._rows), J=len(e._functions), alpha=ratio_record(e._alpha),
        row_index=row, function_index=function, row_id=e._rows[row],
        function_id=e._functions[function], **context_record(e._context))
    run.tick("bound_scope")
    return row, function


def freeze_epoch(*, task_id, encoder_id, model_id, objective_id, epoch_id,
                 row_ids, function_ids, alpha, work, checkpoint):
    with operation(work, checkpoint, "freeze_epoch") as run:
        identity = _identifier(epoch_id, run)
        context = tuple(_identifier(x, run) for x in
                        (task_id, encoder_id, model_id, objective_id))
        if type(alpha) is not Fraction:
            raise TypeError("exact Fraction alpha required")
        uint(alpha.numerator, (1 << 64) - 1, "alpha numerator", run)
        uint(alpha.denominator, (1 << 64) - 1, "alpha denominator", run)
        if not 0 < alpha <= 1:
            raise ValueError("alpha must belong to (0,1]")
        for axis in (row_ids, function_ids):
            if type(axis) is not tuple or not 1 <= len(axis) <= MAX_CATALOG:
                raise TypeError("complete bounded nonempty tuple catalog required")
        run.work["scope"] = dict(epoch_id=identity, R=len(row_ids),
            J=len(function_ids), alpha=ratio_record(alpha), catalog_sha256=None,
            **context_record(context))
        run.work["hash_constructions"] += 1
        hasher = sha256()
        for block in (b"hepta.two-moment.epoch.v1", identity.encode("ascii"),
                len(row_ids).to_bytes(2, "big"), len(function_ids).to_bytes(2, "big"),
                alpha.numerator.to_bytes(8, "big"), alpha.denominator.to_bytes(8, "big")):
            _feed(hasher, block, run)
        for identity_part in context:
            _feed(hasher, identity_part.encode("ascii"), run)
        for tag, axis in ((b"rows", row_ids), (b"functions", function_ids)):
            _feed(hasher, tag, run)
            seen = set()
            for name in axis:
                run.tick("catalog_entry")
                _identifier(name, run)
                if name in seen:
                    raise ValueError("duplicate identity within a catalog axis")
                seen.add(name)
                run.work["catalog_entries_checked"] += 1
                _feed(hasher, name.encode("ascii"), run)
        run.work["hash_finalizations"] += 1
        digest = hasher.hexdigest()
        run.work["scope"]["catalog_sha256"] = digest
        result = made(FrozenEpoch, _epoch_id=identity, _context=context, _rows=row_ids,
            _functions=function_ids, _alpha=alpha, _digest=digest)
        run.work["objects_created"] += 1
        return run.finish(result)
