"""Two distinct 300-record/320-MiB accounts; no trace truncation or replay."""
import os
from pathlib import Path
import stat
import pc_contract as C
import pc_io as io

class Sink:
    def __init__(self, output, budget):
        self.output, self.budget = output, budget
        self.root = output / 'run'
        self.files = {}; self.attempts = {}; self.meta_bytes = 0
        io.need(output.is_absolute() and str(output) == C.OUTPUT and output.parent.resolve(strict=True) == output.parent
            and not output.exists(), 'One explicit create-only execution output')
        free = os.statvfs(output.parent)
        io.need(free.f_bavail * free.f_frsize >= C.FREE_BYTES, 'Two complete record budgets plus STORED archive space')
        output.mkdir(mode=0o700); io.sync(output.parent, budget.check)
        self.root.mkdir(mode=0o700); io.sync(output, budget.check)
        self.cut = {}
        for name in ('cut0', 'cut1'):
            (self.root / name).mkdir(mode=0o700)
            (self.root / name / 'records').mkdir(mode=0o700)
            io.sync(self.root / name, budget.check)
            self.cut[name] = {'attempts': [], 'completed': [], 'attempted_bytes': 0}
        io.sync(self.root, budget.check)

    def put(self, name, raw, cap=C.RECORD_CAP, *, account='metadata'):
        self.budget.check(); rel = io.relative(name)
        io.need(name not in self.attempts and len(self.attempts) < C.MAX_RUN_FILES, 'Create-only finite original set')
        io.need(type(raw) is bytes and len(raw) <= cap, 'Full untruncated original record')
        if account == 'metadata':
            io.need(self.meta_bytes + len(raw) <= C.META_TOTAL, 'Independent complete metadata byte budget')
            self.meta_bytes += len(raw)
        else:
            io.need(account in self.cut and len(raw) <= C.RECORD_CAP, 'One fixed cut retention account')
        self.attempts[name] = {'expected': io.pin(raw), 'completed': False, 'account': account}
        path = self.root / rel
        io.need(path.parent.is_dir() and not path.parent.is_symlink(), 'Previously created output parent')
        observed = io.write(path, raw, cap, self.budget.check)
        self.files[name] = observed; self.attempts[name]['completed'] = True
        return observed

    def retain(self, cut, sequence, label, raw):
        row = self.cut[cut]
        io.need(type(sequence) is int and sequence == len(row['attempts']) and sequence < C.MAX_RECORDS
            and type(label) is str and 0 < len(label) <= 200 and type(raw) is bytes
            and len(raw) <= C.RECORD_CAP and row['attempted_bytes'] + len(raw) <= C.RECORD_TOTAL,
            'Separate ordered 300-record/320-MiB/2-MiB gate for every cut')
        name = cut + '/records/%03d.original' % sequence
        entry = {'sequence': sequence, 'label': label, 'file': name, **io.pin(raw)}
        row['attempts'].append(entry); row['attempted_bytes'] += len(raw)
        observed = self.put(name, raw, C.RECORD_CAP, account=cut)
        row['completed'].append(entry)
        return {'sequence': sequence, **observed, 'durable': True}

    def verify_cut(self, cut, raw_input, raw_result):
        row = self.cut[cut]; index = row['completed']
        io.need(len(index) == len(row['attempts']) == 136 and index[0]['label'] == 'input.original.json'
            and index[-1]['label'] == 'result', 'Exact full original evaluator record topology')
        io.need({k: index[0][k] for k in ('bytes', 'sha256')} == io.pin(raw_input)
            and {k: index[-1][k] for k in ('bytes', 'sha256')} == io.pin(raw_result), 'Input and result raw-byte join')
        for seq, item in enumerate(index):
            self.budget.check()
            b = io.read(self.root / item['file'], C.RECORD_CAP, self.budget.check)
            io.need(io.pin(b) == {k: item[k] for k in ('bytes', 'sha256')}, 'Every complete numerical record EOF/SHA')
            if item['label'].endswith('.return'):
                v = io.parse(b); prev = index[seq - 1]
                io.need(seq > 0 and prev['label'] == item['label'][:-7] + '.request'
                    and v['request_ack'] == {'sequence': seq - 1, 'bytes': prev['bytes'],
                        'sha256': prev['sha256'], 'durable': True}
                    and v['complete_primitive_trace']['pending'] is None,
                    'Every complete return binds its actual preceding retained request and finished trace')
        return {'records': len(index), 'record_bytes': row['attempted_bytes'], 'all_records_read_back': True,
                'all_request_return_ACKs_matched': True, 'new_numeric_evaluator_calls': 1}

    def seal_prefixes(self):
        """Closing guard, not expired work guard; failed writes never receive an ACK."""
        dirs = {self.root, self.output}; observed = {}
        for parent, subdirs, names in os.walk(self.root, followlinks=False):
            self.budget.check()
            for d in subdirs:
                p = Path(parent) / d
                io.need(stat.S_ISDIR(p.lstat().st_mode), 'No output directory alias')
                dirs.add(p)
            for n in names:
                p = Path(parent) / n; name = p.relative_to(self.root).as_posix()
                io.need(name in self.attempts, 'All preserved files were actual attempted writes')
                fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
                try:
                    before = os.fstat(fd)
                    io.need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'Regular failed/successful prefix')
                    self.budget.check(); os.fsync(fd)
                finally:
                    os.close(fd)
                saved, _, after = io.scan(p, max(C.RECORD_CAP, C.SOURCE_CAP), self.budget.check)
                io.need(io.token(before) == after, 'Fsynced prefix is the identical fully hashed inode')
                if self.attempts[name]['completed']:
                    io.need(saved == self.files[name], 'Completed ACK bytes remain unchanged')
                observed[name] = saved
        for path in sorted(dirs, key=lambda p: (-len(p.parts), str(p))):
            io.sync(path, self.budget.check)
        io.need(len(observed) <= C.MAX_RUN_FILES and sum(v['bytes'] for v in observed.values()) <= (656 << 20),
                'Full actual prefix remains within both original retention budgets')
        return dict(sorted(observed.items()))

    def archive(self):
        observed = self.seal_prefixes()
        values = {name: (self.root / name, row) for name, row in observed.items()}
        return io.archive_files(self.output / 'ORIGINALS.zip', values, self.budget.check)
