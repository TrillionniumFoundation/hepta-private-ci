"""Original retention with finite memoization of saved immutable inputs.

Each readback audits EVERY current compressed CAS file through full SHA,
decompression EOF and raw SHA. Each logical entry is read in full, even on a
report hit. A final ordered file-token and registry check brackets the pass.
No target, model, codec, derivative or live constructor is called here.
"""
from hashlib import sha256
import json
import os
import stat
import numpy as np
from gh_retention import (Store as OriginalStore, EXTERNAL, _container,
                          _children, io, C, dense)
from hl_retention import RetainedView
from rb_cache import (ByteMemo, DenseMemo, ordered_bytes, report_bytes,
                      RAW_BYTES, RAW_ITEMS, REPORT_BYTES, REPORT_ITEMS)
from rb_graph import GraphView
from rb_dense import expand_inert


def file_token(path):
    s = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError('Current immutable regular single-link saved file')
    return (s.st_dev, s.st_ino, s.st_size, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_mtime_ns, s.st_ctime_ns)


def raw_identity(pin):
    # Descriptor key ordering is not a typed payload. Its four fields are.
    return ordered_bytes([pin['bytes'], pin['sha256'],
                          pin['compressed']['bytes'], pin['compressed']['sha256']])


def feed(digest, name, value):
    raw = ordered_bytes([name, value])
    digest.update(len(raw).to_bytes(8, 'little'))
    digest.update(raw)


class Store(OriginalStore):
    def __init__(self, root, *, run_identity, absolute_math_deadline):
        self._rb_active = self._rb_ready = False
        self._raw_memo = ByteMemo(RAW_BYTES, RAW_ITEMS, lru=True)
        self._report_memo = ByteMemo(REPORT_BYTES, REPORT_ITEMS)
        self._dense_memo = DenseMemo()
        self._audit_counts = dict(passes_started=0, passes_completed=0,
            compressed_files_fully_read=0, compressed_bytes_fully_read=0,
            raw_bytes_fully_verified=0, logical_entries_fully_read=0,
            graph_closures_computed=0, graph_closures_reused=0,
            view_word_proofs_computed=0, view_word_proofs_reused=0,
            invalidated_passes=0)
        super().__init__(root, run_identity=run_identity,
                         absolute_math_deadline=absolute_math_deadline)

    def _clear_memos(self):
        self._raw_memo.clear()
        self._report_memo.clear()
        self._dense_memo.clear()

    def _write(self, name, raw, *, final=False):
        if self._rb_active:
            raise RuntimeError('No writer interleaving inside a complete saved-only readback')
        return super()._write(name, raw, final=final)

    def blob(self, raw):
        if self._rb_active:
            raise RuntimeError('No new CAS capture inside a complete saved-only readback')
        return super().blob(raw)

    def raw(self, pin):
        # All live snapshot/compare paths retain their original physical read.
        # Memo hits are possible only after this pass's complete CAS audit.
        if not self._rb_ready:
            return RetainedView.raw(self, pin)
        self.gate()
        if (type(pin) is not dict or set(pin) != {'bytes', 'sha256', 'compressed'}
                or type(pin['bytes']) is not int or not 0 <= pin['bytes'] <= C.FILE_CAP
                or self.blobs.get(pin['sha256']) != pin):
            raise ValueError('Exact current registered content descriptor')
        key = raw_identity(pin)
        cached = self._raw_memo.get(key)
        if cached is not None:
            return cached
        raw = RetainedView.raw(self, pin)
        self._raw_memo.put(key, raw)
        return raw

    def load_part(self, pin):
        if not self._rb_ready:
            return RetainedView.load_part(self, pin)
        saved = json.loads(self.raw(pin))
        arrays = tuple(np.frombuffer(self.raw(a['raw']), dtype=a['dtype']).reshape(a['shape'])
                       for a in saved['arrays'])
        # CAS may share backing words, never independent logical bytes nodes.
        # One fresh bytes object per pool slot; GraphView retains each slot so
        # repeated refs still share it. Array nodes already get distinct views.
        return {'schema': saved['schema'], 'logical_id': saved['logical_id'],
                'part': saved['part'], 'nodes_jsonl': self.raw(saved['nodes_jsonl']),
                'arrays': arrays,
                'byte_values': tuple(memoryview(self.raw(x)).tobytes() for x in saved['byte_values'])}

    def _close_view(self, view):
        self._audit_counts['view_word_proofs_computed'] += view.word_proofs_computed
        self._audit_counts['view_word_proofs_reused'] += view.word_proofs_reused
        view.close()

    def _compare(self, graph, value):
        # Same original live-word comparison on EVERY capture, including
        # repeated candidates and repeated stencils. Only this view's own
        # immutable saved pool word proof is reused between its methods.
        view = GraphView(graph, self.load_part)
        try:
            return {'typed': view.validate(),
                    'original': view.compare_original(value, self.classes)}
        finally:
            self._close_view(view)

    def _registry_identity(self):
        h = sha256()
        feed(h, 'run_identity', self.run_identity)
        for name, catalog in (('blobs', self.blobs), ('dense', self.dense_tuples),
                              ('stencils', self.stencils)):
            feed(h, name + '.count', len(catalog))
            for key, value in sorted(catalog.items()):
                self.gate()
                feed(h, name, [key, value])
        feed(h, 'entry_count', len(self.entries))
        for entry in self.entries:
            self.gate()
            feed(h, 'entry', entry)
        return h.digest()

    def _audit_all_blobs(self):
        h = sha256()
        for digest, pin in sorted(self.blobs.items()):
            self.gate()
            if pin.get('sha256') != digest:
                raise ValueError('Exact complete CAS catalog key')
            path = self.root / 'blobs' / (digest + '.zlib')
            before = file_token(path)
            # The unmodified reader, never a cache-hit shortcut.
            raw = RetainedView.raw(self, pin)
            if file_token(path) != before:
                raise ValueError('CAS file changed during full byte audit')
            key = raw_identity(pin)
            cached = self._raw_memo.values.get(key)
            if cached is not None and cached[0] != raw:
                raise ValueError('Fresh complete CAS bytes differ from an old memo')
            if (cached is None and len(self._raw_memo.values) < RAW_ITEMS
                    and self._raw_memo.charged + self._raw_memo.charge(key, raw) <= RAW_BYTES):
                # Warm only spare capacity. The all-CAS audit cannot evict a
                # retained working set merely by walking unrelated hashes.
                self._raw_memo.put(key, raw)
            feed(h, 'blob', [digest, before])
            self._audit_counts['compressed_files_fully_read'] += 1
            self._audit_counts['compressed_bytes_fully_read'] += pin['compressed']['bytes']
            self._audit_counts['raw_bytes_fully_verified'] += len(raw)
            del raw
        return h

    def _final_file_tokens(self):
        h = sha256()
        for digest in sorted(self.blobs):
            self.gate()
            feed(h, 'blob', [digest, file_token(self.root / 'blobs' / (digest + '.zlib'))])
        for entry in self.entries:
            self.gate()
            feed(h, 'entry', [entry['name'], file_token(self.root / 'entries' / entry['name'])])
        return h.digest()

    def _dense_value(self, key, item):
        identity = ordered_bytes(['dense-value', key, item])
        value = self._dense_memo.get(identity)
        if value is None:
            value = dense.load_item(key, item, self.raw)
            self._dense_memo.put(identity, value)
        return value

    def _dense_instance(self, key, item):
        # tuple(existing_tuple) would return the same container. An iterator
        # creates a distinct logical tuple, retaining every scalar word.
        return tuple(x for x in self._dense_value(key, item))

    def _dense_report(self, key, item):
        identity = ordered_bytes(['dense-report', key, item])
        raw = self._report_memo.get(identity)
        if raw is not None:
            return json.loads(raw)
        value = self._dense_value(key, item)
        report = {'dense_tuple': key, 'kind': item['kind'], 'count': len(value),
                  'raw_bytes': item['raw']['bytes'], 'complete_word_readback': True}
        self._report_memo.put(identity, report_bytes(report))
        return report

    def _stencil_report(self, key, stencil):
        identity = ordered_bytes(['stencil-report', key, stencil['graph']])
        raw = self._report_memo.get(identity)
        if raw is not None:
            self._audit_counts['graph_closures_reused'] += 1
            return json.loads(raw)
        view = GraphView(stencil['graph'], self.load_part)
        try:
            report = view.validate()
        finally:
            self._close_view(view)
        self._report_memo.put(identity, report_bytes(report))
        self._audit_counts['graph_closures_computed'] += 1
        return report

    def _entry_report(self, record):
        graph = dict(record['graph'])
        graph['parts'] = tuple(graph['parts'])
        stencils = [(r, self.stencils[r['key']]) for r in record['stencil_instances']]
        packed = [(r, self.dense_tuples[r['key']]) for r in record['dense_instances']]
        identity = ordered_bytes(['entry-report', graph, stencils, packed])
        raw = self._report_memo.get(identity)
        if raw is not None:
            self._audit_counts['graph_closures_reused'] += 1
            return json.loads(raw)
        view = GraphView(graph, self.load_part)
        try:
            report = view.validate()
            value = view.materialize()
            value, dense_report = expand_inert(value, self.dense_tuples,
                                               self._dense_instance, record['dense_instances'])
            seen = set()
            found = {}
            stack = [value]
            visits = 0
            while stack:
                visits += 1
                if visits % 1024 == 0:
                    self.gate()
                x = stack.pop()
                if not _container(x) or id(x) in seen:
                    continue
                seen.add(id(x))
                if type(x) is dict and EXTERNAL in x:
                    if (set(x) != {EXTERNAL, 'instance'} or x[EXTERNAL] not in self.stencils
                            or type(x['instance']) is not int):
                        raise ValueError('Exact common-stencil reference closure')
                    if x['instance'] in found and found[x['instance']] != x[EXTERNAL]:
                        raise ValueError('One logical instance has two sources')
                    found[x['instance']] = x[EXTERNAL]
                else:
                    stack.extend(_children(x))
            expected = {r['instance']: r['key'] for r in record['stencil_instances']}
            if found != expected or set(found) != set(range(len(found))):
                raise ValueError('Every original reference accounted once')
            result = {'typed': report, 'stencil_instances': len(found),
                      'dense_tuple_expansion': dense_report}
        finally:
            self._close_view(view)
        self._report_memo.put(identity, report_bytes(result))
        self._audit_counts['graph_closures_computed'] += 1
        return result

    def readback_all(self):
        if self._rb_active:
            raise RuntimeError('No recursive or overlapping complete readback')
        self._rb_active = True
        self._audit_counts['passes_started'] += 1
        try:
            self.gate()
            registry = self._registry_identity()
            tokens = self._audit_all_blobs()
            self._rb_ready = True
            reports = []
            for key, item in sorted(self.dense_tuples.items()):
                self.gate()
                reports.append(self._dense_report(key, item))
            for key, stencil in sorted(self.stencils.items()):
                self.gate()
                reports.append({'stencil': key, 'typed': self._stencil_report(key, stencil)})
            for entry in self.entries:
                self.gate()
                path = self.root / 'entries' / entry['name']
                before = file_token(path)
                raw = io.read_file(path, C.FILE_CAP, entry)
                if file_token(path) != before:
                    raise ValueError('Logical entry changed during complete byte readback')
                record = json.loads(raw)
                feed(tokens, 'entry', [entry['name'], before])
                self._audit_counts['logical_entries_fully_read'] += 1
                reports.append({'entry': entry['sequence'], **self._entry_report(record)})
            if registry != self._registry_identity() or tokens.digest() != self._final_file_tokens():
                raise ValueError('Complete immutable catalog and entry prefix changed during readback')
            self.gate()
            self._audit_counts['passes_completed'] += 1
            return {'passed': True, 'reports': tuple(reports),
                    'complete_external_graphs': len(self.stencils),
                    'complete_dense_tuple_contents': len(self.dense_tuples),
                    'logical_captures': len(self.entries),
                    'model_or_codec_replays': 0, 'live_constructors': 0}
        except BaseException:
            self.failed = True
            self._audit_counts['invalidated_passes'] += 1
            self._clear_memos()
            raise
        finally:
            self._rb_ready = self._rb_active = False

    def close(self):
        try:
            return super().close()
        finally:
            self._clear_memos()

    def cache_diagnostics(self):
        return {'schema': 'ndu.saved-readback.immutable-memo.v1',
                'counters': dict(self._audit_counts), 'raw': self._raw_memo.record(),
                'reports': self._report_memo.record(), 'dense': self._dense_memo.record(),
                'all_successful_passes_full_CAS_and_entry_EOF': True,
                'live_original_comparison_skips': 0, 'whole_materialized_graphs_cached': 0,
                'diagnostic_only_not_independent_reader_approval': True}
