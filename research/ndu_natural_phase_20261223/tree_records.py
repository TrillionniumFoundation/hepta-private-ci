"""Observe original tree calls; persist every emitted byte before decoding it."""
from fractions import Fraction as F
import time
import neural_media_tree as tree_api
from output_store import sha

CAPS = (64, 3172, 32044, 12616)
EXTENSIONS = ('.txt', '.png', '.wav', '.avi')


class RecordingCodec:
    def __init__(self, original, store):
        self.original, self.store = original, store
        self.emissions, self.qualities = [], []

    def __getattr__(self, name):
        return getattr(self.original, name)

    def emit(self, mode, values):
        raw = self.original.emit(mode, values)
        item = self.store.write('objects/%d/' % mode + sha(raw) + EXTENSIONS[mode], raw, CAPS[mode])
        self.emissions.append(item)
        return raw

    def quality(self, mode, decoded, target):
        value = self.original.quality(mode, decoded, target)
        self.qualities.append(tree_api.pair(value))
        return value


def partial_record(pending):
    if not pending:
        return None
    record = {k: pending[k] for k in ('batch', 'context_index')}
    capture, tree = pending['capture'], pending.get('tree')
    record.update(saved_emissions=list(capture.emissions), completed_qualities=list(capture.qualities))
    if tree is not None:
        record['policy_nodes'] = tree['nodes']
        record['leaves'] = [{k: tree_api.pair(v) if isinstance(v, F) else v
                            for k, v in leaf.items()} for leaf in tree['leaves']]
    return record


def metrics(trees):
    sums = {k: F(0) for k in ('G', 'fee', 'reward', 'depth', 'text_invalid', 'text_empty', 'text_bytes')}
    modal = [F(0) for _ in range(4)]
    for tree in trees:
        for leaf in tree['leaves']:
            weight = F(leaf['count'], 8192)
            for key, source in (('G', 'quality'), ('fee', 'fee'), ('reward', 'reward'), ('depth', 'depth')):
                sums[key] += weight*leaf[source]
            for mode, index in enumerate(leaf['payload_ids']):
                p = tree['payloads'][index]
                modal[mode] += weight*p['quality']
                if mode == 0:
                    sums['text_invalid'] += weight*int(not p['decoded'][0])
                    sums['text_empty'] += weight*int(p['decoded'][0] and not p['raw'])
                    sums['text_bytes'] += weight*len(p['raw'])
    return dict(exact_expectations={k: tree_api.pair(v) for k, v in sums.items()},
                exact_modal_quality=[tree_api.pair(v) for v in modal])


def batch(model, packets, store, prefix, core, progress):
    if len(packets) != 8:
        raise ValueError('Eight-context actual mixture required')
    started, before = time.monotonic(), dict(model.counts)
    trees, public = [], {}
    original_codec = tree_api.codec
    for index, packet in enumerate(packets):
        store.check()
        capture = RecordingCodec(original_codec, store)
        progress['pending'] = dict(batch=prefix, context_index=packet['index'], capture=capture, tree=None)
        tree_api.codec = capture
        try:
            tree = tree_api.build_tree(model, packet['embedding'], packet['mask'], public)
            progress['pending']['tree'] = tree
            tree_api.evaluate_tree(tree, packet['targets'])
            record = tree_api.tree_record(tree)
            if len(capture.emissions) != 76 or len(capture.qualities) != 76 or len(record['leaves']) != 73:
                raise AssertionError('Complete output/score retention count differs')
            for p, item, quality in zip(record['payloads'], capture.emissions, capture.qualities):
                if p['sha256'] != item['sha256'] or p['bytes'] != item['bytes'] or p['quality'] != quality:
                    raise AssertionError('Recorded original payload/quality binding differs')
                p['original_file'] = item
            record.update(schema='natural-phase-complete-actual-tree-v1',
                original_schema='neural-media-actual-tree-v1', payloads_fully_saved=True,
                context_index=packet['index'], target_sha256=packet['target_sha256'])
            store.json(prefix+'/tree_%02d.json' % index, record, 131072)
            trees.append(tree)
            progress['actual_trees'] += 1
            progress['pending'] = None
        finally:
            tree_api.codec = original_codec
    raw, interval = tree_api.strict_batch(core, trees)
    store.write(prefix+'/interval_input.json', raw, 192*1024)
    store.json(prefix+'/interval.json', interval, 65536)
    result = metrics(trees)
    result.update(wall_seconds=time.monotonic()-started,
                  calls={k: model.counts[k]-before[k] for k in before})
    # Included in the bounded other-metadata reserve, never used for acceptance.
    store.json(prefix+'/summary.json', result, 16384)
    progress['actual_batches'] += 1
    return trees, interval, result
