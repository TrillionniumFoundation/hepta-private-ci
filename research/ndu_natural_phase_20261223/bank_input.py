"""Filter the split before opening any target, input or vector."""
import math
import struct
import torch
import neural_media_codecs as codec
import neural_media_worker as upstream

BANK_SHA = 'c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc'


class Bank:
    def __init__(self, root):
        self.root, self.identities, self.access_log = root, {}, []
        raw = upstream.read_relative(root, 'BANK_MANIFEST.json', 262144)
        if codec.digest(raw) != BANK_SHA:
            raise ValueError('Exact completed E64 bank required')
        self.manifest = upstream.parse(raw)
        b = self.manifest
        if (b['schema'] != 'epic16-neural-media-bank-v1' or b['actual_forward_count'] != 64
                or b['first12_synthetic_rows_used'] != 0 or b['model_parameters_changed'] is not False
                or len(b['packets']) != 16):
            raise ValueError('Completed real frozen bank contract')
        for p, (video, split) in zip(b['packets'], upstream.CANDIDATES):
            if (p['video_id'] != video or p['split'] != split
                    or p['participant_id'] != video.split('_')[0] or p['mask'] != [1, 1, 1, 1]):
                raise ValueError('Original cohort/split/present mask differs')

    def take(self, record, cap, split, kind):
        if set(record) != {'name', 'bytes', 'sha256'}:
            raise ValueError('Exact input descriptor required')
        raw = upstream.read_relative(self.root, record['name'], cap)
        if len(raw) != record['bytes'] or codec.digest(raw) != record['sha256']:
            raise ValueError('Input byte identity differs')
        previous = self.identities.setdefault(record['name'], dict(record))
        if previous != record or sum(r['bytes'] for r in self.identities.values()) > 8*1024**2:
            raise ValueError('One path identity / input cap')
        self.access_log.append(dict(split=split, kind=kind, name=record['name']))
        return raw

    def load(self, split):
        if split not in ('train', 'eval'):
            raise ValueError('Declared split required')
        # Crucially before the first target read, including in the cost pilot.
        selected = [(i, p) for i, p in enumerate(self.manifest['packets']) if p['split'] == split]
        if len(selected) != 8:
            raise ValueError('Eight fixed contexts per split required')
        packets = []
        for index, p in selected:
            if not all(len(p[k]) == 4 for k in ('inputs', 'targets', 'encoder_rows')):
                raise ValueError('Four actual modalities required')
            tb = [self.take(r, codec.PAYLOAD_CAP, split, 'target') for r in p['targets']]
            ib = [self.take(r, codec.PAYLOAD_CAP, split, 'input') for r in p['inputs']]
            targets = [codec.decode(m, b) for m, b in enumerate(tb)]
            inputs = [codec.decode(m, b) for m, b in enumerate(ib)]
            if not all(v[0] for v in targets+inputs):
                raise ValueError('Invalid fixed media')
            damaged = ''.join(c if c.isspace() or j % 2 == 0 else '_'
                              for j, c in enumerate(tb[0].decode('utf-8')))
            if ib[0] != damaged.encode('utf-8'):
                raise ValueError('Text corruption differs')
            for mode in (1, 2, 3):
                values = list(targets[mode][1])
                if mode == 1:
                    for y in range(8, 24):
                        for x in range(8, 24):
                            values[96*y+3*x:96*y+3*x+3] = [128]*3
                elif mode == 2:
                    values[4000:12000] = [0]*8000
                else:
                    values[3072:3*3072] = [128]*(2*3072)
                if tuple(values) != inputs[mode][1]:
                    raise ValueError('Numeric corruption differs')
            words = self.take(p['embedding'], 12288, split, 'embedding')
            if len(words) != 12288:
                raise ValueError('Four 768-wide F32 vectors required')
            numbers = struct.unpack('<3072f', words)
            if not all(math.isfinite(v) for v in numbers):
                raise ValueError('Nonfinite input vector')
            for mode, row in enumerate(p['encoder_rows']):
                part = words[3072*mode:3072*(mode+1)]
                if (row['modality'] != codec.MODES[mode]
                        or row['input_sha256'] != codec.digest(ib[mode])
                        or row['unit_f32_sha256'] != codec.digest(part)
                        or abs(sum(v*v for v in numbers[768*mode:768*(mode+1)])-1) > 1e-4):
                    raise ValueError('Encoder linkage or unit words differ')
            packets.append(dict(index=index, split=split,
                embedding=torch.tensor(numbers, dtype=torch.float32).reshape(4, 768),
                mask=torch.ones(4, dtype=torch.float32), targets=targets,
                target_sha256=[codec.digest(x) for x in tb]))
        return packets

    def postcheck(self):
        for r in self.identities.values():
            raw = upstream.read_relative(self.root, r['name'], r['bytes'])
            if codec.digest(raw) != r['sha256']:
                raise ValueError('Used input changed')
        if codec.digest(upstream.read_relative(self.root, 'BANK_MANIFEST.json', 262144)) != BANK_SHA:
            raise ValueError('Manifest changed')
