"""Bounded original typed Stores for 36 generation and 36 scoring lanes.

No normal, target loader or candidate is launched here. Only one node Store
is live at once, alongside the main GC Store. Original alias/graph gates stay.
"""
from pathlib import Path
import hashlib
import gc_contract as C
import gh_io as io
from gh_retention import Store
from tl_readback_pages import publish

PROFILE = 'ndu.ascii94.separate-complete-node-lanes.v1'
LANES = tuple((e, r, n, s) for e in ('before', 'after')
              for r in range(2) for n in range(9) for s in ('generate', 'score'))
GLOBAL_DISK, GLOBAL_RAW, GLOBAL_FILES = 24 << 30, 23 << 30, 200000
MAIN_DISK = 3 << 30
LOCAL_DISK = {'generate': 512 << 20, 'score': 64 << 20}
LOCAL_RAW = {'generate': 512 << 20, 'score': 64 << 20}
LOCAL_ENTRIES = {'generate': 1024, 'score': 128}
LOCAL_CATALOG, CLOSE_BYTES = 256, 8 << 20


class _Capture:
    def __init__(self, store, stage):
        self.store, self.stage = store, stage

    def snapshot(self, label, value):
        if len(self.store.entries) >= LOCAL_ENTRIES[self.stage]:
            raise ValueError('Predeclared node-lane capture count')
        receipt = self.store.snapshot(label, value)
        if self.store.stencils or len(self.store.dense_tuples) > LOCAL_CATALOG:
            raise ValueError('Codec lane: no stencil; bounded complete dense catalog')
        return receipt

    def retain(self, envelope):
        if type(envelope) is not dict or set(envelope) != {'label', 'value'}:
            raise ValueError('Complete original Recorder envelope')
        return self.snapshot(envelope['label'], envelope['value'])


class Bank:
    """Complete node originals, conservative global reservations, no retry.

Hard caps imply failure boundaries, not predicted successful completion or
a portable RSS theorem. The eventual outer supplies the absolute deadline.
"""
    def __init__(self, root, main_store, *, run_identity, deadline):
        C.sha(run_identity, 'Actual new outer identity')
        if main_store.run_identity != run_identity or main_store.entries:
            raise ValueError('Attach before the first main scientific capture')
        self.root = io.directory(Path(root), exclusive=True)
        self.identity, self.deadline, self.main = run_identity, deadline, main_store
        self.bytes, self.raw_bytes, self.files = main_store.disk_bytes, main_store.raw_bytes, main_store.files
        self.finished = {}; self.active = None; self.started = set()
        self._wrap(main_store, MAIN_DISK, GLOBAL_RAW)

    def _wrap(self, store, disk_cap, raw_cap):
        if '_write' in store.__dict__ or 'blob' in store.__dict__:
            raise ValueError('The exact original Store methods, without prior wrappers')
        old_write, old_blob = store._write, store.blob
        local_reserved, local_raw = [store.disk_bytes], [store.raw_bytes]
        raw_seen = set(store.blobs)
        def write(path, raw, *, final=False):
            if type(raw) is not bytes:
                raise TypeError('Original byte write')
            reserve = 0 if final else CLOSE_BYTES
            if (local_reserved[0] + len(raw) > disk_cap - reserve
                    or self.bytes + len(raw) > GLOBAL_DISK - reserve
                    or self.files >= GLOBAL_FILES - (0 if final else 1)):
                raise ValueError('Pre-write complete global/local evidence quota')
            local_reserved[0] += len(raw); self.bytes += len(raw); self.files += 1
            return old_write(path, raw, final=final)
        def blob(raw):
            if type(raw) is not bytes:
                raise TypeError('Original raw blob')
            digest = hashlib.sha256(raw).hexdigest()
            if digest not in raw_seen:
                if local_raw[0] + len(raw) > raw_cap or self.raw_bytes + len(raw) > GLOBAL_RAW:
                    raise ValueError('Complete uncompressed evidence quota')
                raw_seen.add(digest); local_raw[0] += len(raw); self.raw_bytes += len(raw)
            return old_blob(raw)
        store._write, store.blob = write, blob

    def begin(self, endpoint, row, node, stage, packet_identity):
        key = (endpoint, row, node, stage)
        if key not in LANES or key in self.started or self.active is not None:
            raise ValueError('One fresh predetermined node lane; no retry/overlap')
        C.sha(packet_identity, 'Actual packet')
        name = '%s_r%d_n%02d_%s' % key
        identity = C.value_identity(PROFILE, (self.identity, key))
        root = io.directory(self.root / name, exclusive=True)
        store = Store(root / 'evidence', run_identity=identity,
                      absolute_math_deadline=self.deadline)
        self._wrap(store, LOCAL_DISK[stage], LOCAL_RAW[stage])
        store.set_phase(endpoint + '_' + stage, packet_identity)
        lane = _Capture(store, stage)
        self.started.add(key); self.active = (key, root, lane)
        return lane

    def complete(self, lane):
        if self.active is None or lane is not self.active[2]:
            raise ValueError('The exact current lane')
        key, root, _ = self.active; endpoint, row, node, stage = key
        store = lane.store
        store.set_phase(endpoint + '_closed', store.packet_identity)
        pages = None
        if stage == 'generate':
            original = store.readback_all()
            # Reuse the exact fixed64-page representation. Its historical
            # label is qualified by this distinct lane identity and index.
            pages = publish(original, endpoint=endpoint, capture=lane, store=store)
        closed = store.close()
        raw = io.json_bytes(closed)
        if len(raw) > CLOSE_BYTES or self.bytes + len(raw) > GLOBAL_DISK or self.files >= GLOBAL_FILES:
            raise ValueError('Whole original close return within metadata quota')
        self.bytes += len(raw); self.files += 1
        cp = io.write_file(root / 'CLOSE.original.json', raw, CLOSE_BYTES)
        if (store.failed or closed['full_readback']['passed'] is not True
                or len(store.entries) > LOCAL_ENTRIES[stage]
                or store.stencils or len(store.dense_tuples) > LOCAL_CATALOG):
            raise ValueError('Complete original typed/word/alias readback')
        result = {'schema': PROFILE, 'key': key, 'run_identity': store.run_identity,
                  'evidence_root': str(store.root), 'index': closed['index'],
                  'close_original': {'path': str(root / 'CLOSE.original.json'), **cp},
                  'captures': len(store.entries), 'dense_catalog': len(store.dense_tuples),
                  'complete_original_return_counts': dict(store.return_counts),
                  'stencil_catalog': 0, 'pre_target_page_receipt': pages,
                  'full_typed_readback_passed': True,
                  'distinct_logical_calls_not_merged': True}
        self.finished[key] = result; self.active = None
        # Remove bound-method closure cycles before the caller drops its lane
        # and recorder. Do not rely on a later generational GC for cache release.
        del store._write
        del store.blob
        return result

    def endpoint(self, endpoint, stage):
        wanted = tuple((endpoint, r, n, stage) for r in range(2) for n in range(9))
        if self.active is not None or any(k not in self.finished for k in wanted):
            raise ValueError('All eighteen exact completed lanes')
        return tuple(self.finished[k] for k in wanted)

    def record(self):
        return {'schema': PROFILE, 'run_identity': self.identity,
                'started': tuple(sorted(self.started)),
                'completed': tuple((k, self.finished[k]) for k in sorted(self.finished)),
                'active': None if self.active is None else self.active[0],
                'reserved_disk_bytes': self.bytes, 'reserved_raw_bytes': self.raw_bytes,
                'reserved_files': self.files,
                'hard_caps': (GLOBAL_DISK, GLOBAL_RAW, GLOBAL_FILES),
                'failed_reservations_not_refunded': True, 'model_replays': 0}

    def close_failed_active(self, deadline, primary):
        """Preserve an incomplete lane, never turn it into a completed family.

The outer arms its immutable hard deadline BEFORE this method. Existing
completed lanes are not reopened or replayed. Original INDEX/CLOSE shapes
remain unchanged; a separate summary marks the stage incomplete.
"""
        if self.active is None:
            return {'active_lane': None, 'previously_completed': len(self.finished),
                    'new_completed_lane_claimed': False, 'errors': []}
        key, root, lane = self.active; store = lane.store
        store.deadline = deadline; errors = []; close_ref = index_ref = None
        if not store.closed:
            try:
                closed = store.close()
                raw = io.json_bytes(closed)
                if (len(raw) > CLOSE_BYTES or self.bytes + len(raw) > GLOBAL_DISK
                        or self.files >= GLOBAL_FILES):
                    raise ValueError('Complete failed-lane close exceeds the fixed quota')
                self.bytes += len(raw); self.files += 1
                name = root / 'FAILED_CLOSE.original.json'
                close_ref = {'path': str(name), **io.write_file(name, raw, CLOSE_BYTES)}
            except BaseException as exc:
                errors.append({'phase': 'active_close', 'error': repr(exc)})
                if not store.closed:
                    try:
                        p = store.preserve_incomplete_index(exc)
                        index_ref = {'path': str(store.root / 'INCOMPLETE_INDEX.json'), **p}
                    except BaseException as secondary:
                        errors.append({'phase': 'active_incomplete_index', 'error': repr(secondary)})
        if store.closed:
            try:
                path = store.root / 'INDEX.json'; raw = io.read_file(path, 64 << 20)
                index_ref = {'path': str(path), **io.pin(raw)}
            except BaseException as exc:
                errors.append({'phase': 'active_existing_index', 'error': repr(exc)})
        return {'active_lane': key, 'run_identity': store.run_identity,
                'primary_error': repr(primary), 'close_original': close_ref,
                'existing_complete_or_incomplete_index': index_ref,
                'captures_retained': len(store.entries), 'store_closed': store.closed,
                'previously_completed': len(self.finished),
                'new_completed_lane_claimed': False, 'errors': errors}
