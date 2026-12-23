"""Independent full-bank identities and split-first typed reads; no ML imports."""
import math
import os
from pathlib import Path
import re
import stat
import struct

from audit_bundle import canonical, digest, need, parse, sha, stamp
from audit_codec import decode, MODES

BANK_SHA = 'c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc'
RESULT_SHA = 'bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3'
IDENTITY_SHA = 'ae5eff9d3f0be8ec807b51943249938aaedfa6fce66a9c6dd457efb808bfdc3b'
TOTAL_BYTES = 2766359
FILE_CAP = 262144
EXPECTED_SPLITS = ('eval',)*8+('train',)*8


def name_check(name):
    need(type(name) is str and name.isascii() and 0 < len(name) <= 192
         and not name.startswith('/') and '\\' not in name and '\x00' not in name
         and all(part not in ('','.','..') for part in name.split('/')),
         'Canonical bounded original bank name')
    return name


def file_descriptor(row):
    need(type(row) is dict and set(row) == {'name','bytes','sha256'}
         and type(row['bytes']) is int and 0 <= row['bytes'] <= FILE_CAP
         and digest(row['sha256']), 'Exact bounded original bank file descriptor')
    name_check(row['name'])
    return row


def original_bytes(path, cap):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, 'Canonical original private file path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_uid == os.geteuid() and not before.st_mode & 0o077
         and 0 <= before.st_size <= cap, 'Bounded private single-link original file')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Opened original file identity')
        raw = stream.read(cap+1)
        need(len(raw) == before.st_size and stamp(os.fstat(stream.fileno())) == stamp(before),
             'Original file unchanged during complete bounded read')
    need(stamp(path.lstat()) == stamp(before), 'Original file path unchanged')
    return raw


def walk_error(error):
    raise error


def namespace(root):
    files, directories = [], []
    for parent, children, names in os.walk(root, followlinks=False, onerror=walk_error):
        parent = Path(parent)
        info = parent.lstat()
        need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
             and not info.st_mode & 0o077, 'Private original directory without symlink')
        directories.append(parent.relative_to(root).as_posix())
        need(len(directories) <= 600 and len(files)+len(names) <= 295,
             'Bounded complete bank directory traversal')
        for child in children:
            need(stat.S_ISDIR((parent/child).lstat().st_mode), 'No directory symlink or special entry')
        files.extend(name_check((parent/name).relative_to(root).as_posix()) for name in names)
    need(len(set(files)) == len(files), 'Unique original bank namespace')
    return sorted(files), sorted(directories)


def expected_files(raw):
    need(len(raw) == 51949 and sha(raw) == RESULT_SHA, 'Pinned complete original E64 result bytes')
    result = parse(raw)
    rows = result['completed_files']
    need(type(rows) is list and len(rows) == 294 and result['complete'] is True
         and type(result['exit_code']) is int and result['exit_code'] == 0,
         'Completed original 294-member E64 result')
    files = {file_descriptor(row)['name']:dict(row) for row in rows}
    need(len(files) == 294 and 'result.json' not in files, 'Original result has no duplicate/self members')
    files['result.json'] = dict(name='result.json',bytes=len(raw),sha256=RESULT_SHA)
    files = dict(sorted(files.items()))
    need(type(result['completed_file_bytes']) is int
         and result['completed_file_bytes'] == sum(row['bytes'] for row in rows)
         and len(files) == 295 and sum(row['bytes'] for row in files.values()) == TOTAL_BYTES
         and files.get('BANK_MANIFEST.json') == dict(name='BANK_MANIFEST.json',bytes=61803,sha256=BANK_SHA)
         and sha(canonical(files)) == IDENTITY_SHA, 'Pinned complete file count, bytes and identity map')
    return files


class BankAudit:
    """Hash all 295 originals before any target/input/vector semantic decoding."""
    def __init__(self, root, mode='pilot'):
        need(mode in ('pilot','train'), 'Explicit pilot or four-round training reader mode')
        self.mode, self.root = mode, Path(root).absolute()
        need(self.root.resolve() == self.root and self.root.is_dir(), 'Canonical original bank directory')
        self.expected = expected_files(original_bytes(self.root/'result.json',FILE_CAP))
        self.accesses, self.identities, self.loaded = [], {}, []
        self._all_hashes()
        raw = self._raw('BANK_MANIFEST.json',FILE_CAP)
        self.manifest = parse(raw)
        value = self.manifest
        need(value['schema'] == 'epic16-neural-media-bank-v1'
             and type(value['actual_forward_count']) is int and value['actual_forward_count'] == 64
             and type(value['first12_synthetic_rows_used']) is int and value['first12_synthetic_rows_used'] == 0
             and value['model_parameters_changed'] is False
             and type(value['packets']) is list and len(value['packets']) == 16,
             'Original completed four-modality bank manifest')
        videos, participants = set(), {'train':set(), 'eval':set()}
        for packet,split in zip(value['packets'],EXPECTED_SPLITS):
            video = packet['video_id']
            need(type(video) is str and len(video) <= 32
                 and re.fullmatch(r'P[0-9]{2}_[0-9]+',video) is not None
                 and video not in videos and packet['split'] == split
                 and packet['participant_id'] == video.split('_')[0]
                 and packet['mask'] == [1,1,1,1]
                 and all(type(v) is int for v in packet['mask']),
                 'Exact original context order, participant, split and present mask')
            videos.add(video)
            participants[split].add(packet['participant_id'])
        need(participants['train'].isdisjoint(participants['eval']),
             'Original manifest participants do not cross the two splits')
        self.admission = dict(files=295,original_bytes=TOTAL_BYTES,
            bank_manifest_sha256=BANK_SHA,original_result_sha256=RESULT_SHA,
            full_identity_sha256=IDENTITY_SHA,all_original_hashes_before_semantic_reads=True)

    def _raw(self, name, cap):
        need(name in self.expected and self.expected[name]['bytes'] <= cap, 'Admitted bounded bank member')
        raw = original_bytes(self.root/name,cap)
        need(dict(name=name,bytes=len(raw),sha256=sha(raw)) == self.expected[name],
             'Every opened original bank member retains its exact byte identity')
        return raw

    def _all_hashes(self):
        before = namespace(self.root)
        need(before[0] == list(self.expected), 'No extra or missing original bank files')
        for name in self.expected:
            self._raw(name,FILE_CAP)
        need(namespace(self.root) == before, 'Original bank namespace unchanged during complete hashing')
        need(sha(canonical(self.expected)) == IDENTITY_SHA, 'Unchanged pinned full-bank identity map')

    def _take(self, record, cap, split, kind):
        file_descriptor(record)
        need(self.expected.get(record['name']) == record, 'Manifest descriptor bound to full original file map')
        raw = self._raw(record['name'],cap)
        previous = self.identities.setdefault(record['name'],dict(record))
        need(previous == record, 'One original byte identity for each semantic input path')
        self.accesses.append(dict(split=split,kind=kind,name=record['name']))
        return raw

    def load(self, split):
        # No file, including any target, is opened before this explicit split guard.
        need(split in ('train','eval') and (split == 'train' or self.mode == 'train'),
             'Pilot cannot decode evaluation targets, inputs or vectors')
        need((split == 'train' and not self.loaded) or (split == 'eval' and self.loaded == ['train']),
             'One training load followed only by an authorized evaluation load')
        selected = [(index,packet) for index,packet in enumerate(self.manifest['packets'])
                    if packet['split'] == split]
        need(len(selected) == 8, 'Exactly eight preselected original contexts')
        packets = []
        for index,packet in selected:
            need(all(type(packet[key]) is list and len(packet[key]) == 4
                     for key in ('targets','inputs','encoder_rows')), 'Four typed modalities per selected context')
            targets_raw = [self._take(row,32768,split,'target') for row in packet['targets']]
            inputs_raw = [self._take(row,32768,split,'input') for row in packet['inputs']]
            targets = [decode(mode,raw) for mode,raw in enumerate(targets_raw)]
            inputs = [decode(mode,raw) for mode,raw in enumerate(inputs_raw)]
            need(all(item[0] for item in targets+inputs), 'Every fixed target and damaged input decodes validly')
            text = ''.join(c if c.isspace() or index % 2 == 0 else '_'
                           for index,c in enumerate(targets_raw[0].decode('utf-8')))
            need(inputs_raw[0] == text.encode('utf-8'), 'Exact character-index text corruption')
            for mode in (1,2,3):
                wanted = list(targets[mode][1])
                if mode == 1:
                    for y in range(8,24):
                        for x in range(8,24):
                            wanted[96*y+3*x:96*y+3*x+3] = [128]*3
                elif mode == 2:
                    wanted[4000:12000] = [0]*8000
                else:
                    wanted[3072:9216] = [128]*6144
                need(tuple(wanted) == inputs[mode][1], 'Exact numeric fixed corruption')
            words = self._take(packet['embedding'],12288,split,'embedding')
            need(len(words) == 12288, 'Concatenated four by 768 F32LE vector shape')
            values = struct.unpack('<3072f',words)
            need(all(math.isfinite(v) for v in values), 'Finite stored F32 embedding words')
            modes = tuple(tuple(values[768*m:768*(m+1)]) for m in range(4))
            for mode,row in enumerate(packet['encoder_rows']):
                chunk = words[3072*mode:3072*(mode+1)]
                need(row['modality'] == MODES[mode] and row['input_sha256'] == sha(inputs_raw[mode])
                     and row['unit_f32_sha256'] == sha(chunk)
                     and abs(math.fsum(v*v for v in modes[mode])-1) <= 1e-4,
                     'Damaged input to mode-vector identity and original unit-norm tolerance')
            packets.append(dict(index=index,split=split,mask_f32=struct.pack('<4f',1,1,1,1),
                targets=targets,target_sha256=[sha(raw) for raw in targets_raw],
                embedding_f32=modes,embedding_sha256=sha(words),embedding_bytes=len(words)))
        self.loaded.append(split)
        return packets

    def verify_accesses(self, original_record, mode):
        need(mode == self.mode and self.loaded == (['train'] if mode == 'pilot' else ['train','eval']),
             'Complete exact semantic split access schedule')
        wanted, identities = [], {}
        for split in self.loaded:
            for packet in self.manifest['packets']:
                if packet['split'] != split:
                    continue
                for key,kind in (('targets','target'),('inputs','input'),('embedding','embedding')):
                    rows = [packet[key]] if key == 'embedding' else packet[key]
                    for row in rows:
                        file_descriptor(row)
                        need(self.expected.get(row['name']) == row, 'Accessed path descriptor belongs to original bank')
                        wanted.append(dict(split=split,kind=kind,name=row['name']))
                        need(identities.setdefault(row['name'],dict(row)) == row, 'Stable path identity in access sequence')
        need(len(wanted) == (72 if mode == 'pilot' else 144) and self.accesses == wanted
             and self.identities == identities, 'Independent exact target4/input4/embedding1 sequence')
        need(type(original_record) is dict and set(original_record) == {'records','identities'}
             and original_record['records'] == wanted and original_record['identities'] == identities,
             'Original producer access record equals the independently derived sequence and file identities')
        return dict(mode=mode,semantic_accesses=len(wanted),unique_original_files=len(identities),
            training_accesses=72,evaluation_accesses=0 if mode == 'pilot' else 72,
            exact_original_access_order=True,full_bank_hash_admission=dict(self.admission),
            encoder_forward_replayed=False,targets_and_vectors_public=False)

    def postcheck(self):
        before = len(self.accesses)
        self._all_hashes()
        need(len(self.accesses) == before, 'Final full-bank rehash performs no new semantic reads')
        return dict(self.admission,after_semantic_reads_all_original_hashes_equal=True,
                    new_semantic_decodes=0)
