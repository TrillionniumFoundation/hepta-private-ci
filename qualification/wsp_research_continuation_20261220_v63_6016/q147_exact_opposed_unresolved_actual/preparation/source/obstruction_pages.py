"""Create-only bounded pages; count physical writes and preserve failed prefixes."""
import hashlib
import json
import os

MIB = 1048576

def need(ok, why):
    if not ok:
        raise ValueError(why)

def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

class Store:
    def __init__(self, root):
        self.root, self.records, self.open_items = root, {}, []
        self.total, self.poisoned, self.events, self.event_count = 0, False, None, 0

    def open_file(self, name, terminal=False):
        need((terminal or not self.poisoned) and name not in self.records
             and len(self.records) < 2048 and '/' not in name and name not in ('.', '..'),
             'unique bounded flat output path')
        fd = os.open(self.root / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        rec = {'name': name, 'bytes': 0, 'sha256': None, 'complete': False, 'fsync_completed': False}
        item = {'fd': fd, 'record': rec, 'hash': hashlib.sha256(), 'terminal': terminal}
        self.records[name] = rec
        self.open_items.append(item)
        return item

    def write_piece(self, item, raw):
        need((item['terminal'] or not self.poisoned) and type(raw) is bytes
             and item['record']['bytes'] + len(raw) <= MIB
             and self.total + len(raw) <= (32 if item['terminal'] else 30) * MIB,
             'per-file and cumulative physical prefix cap')
        try:
            at = 0
            item['record']['fsync_completed'] = False
            while at < len(raw):
                n = os.write(item['fd'], raw[at:])
                need(n > 0, 'positive partial-write progress')
                item['hash'].update(raw[at:at + n])
                item['record']['bytes'] += n
                self.total += n
                at += n
        except BaseException:
            self.poisoned = True
            raise

    def close_file(self, item):
        if item['fd'] is None:
            return
        try:
            os.fsync(item['fd'])
            item['record']['fsync_completed'] = True
        except BaseException:
            self.poisoned = True
            raise
        finally:
            try:
                os.close(item['fd'])
            finally:
                item['fd'] = None
                item['record']['sha256'] = item['hash'].hexdigest()
        try:
            raw = (self.root / item['record']['name']).read_bytes()
            need(len(raw) == item['record']['bytes']
                 and hashlib.sha256(raw).hexdigest() == item['record']['sha256'],
                 'whole completed-file readback')
            item['record']['complete'] = True
        except BaseException:
            self.poisoned = True
            raise

    def raw(self, name, raw, terminal=False):
        item = self.open_file(name, terminal)
        try:
            self.write_piece(item, raw)
            self.close_file(item)
        except BaseException:
            self.poisoned = True
            if item['fd'] is not None:
                os.close(item['fd'])
                item['fd'] = None
                item['record']['sha256'] = item['hash'].hexdigest()
            raise
        return dict(item['record'])

    def json(self, name, value, terminal=False):
        return self.raw(name, encoded(value), terminal)

    def event(self, value):
        need(self.event_count < 512, 'bounded phase-event count')
        raw = encoded(value)
        need(len(raw) <= 1024, 'small phase event; full counters separately')
        if self.events is None:
            self.events = self.open_file('PHASE_EVENTS.jsonl')
        self.write_piece(self.events, raw)
        try:
            os.fsync(self.events['fd'])
            self.events['record']['fsync_completed'] = True
        except BaseException:
            self.poisoned = True
            raise
        self.event_count += 1

    def close_all(self):
        errors = []
        for item in self.open_items:
            if item['fd'] is not None:
                try:
                    self.close_file(item)
                except BaseException as exc:
                    errors.append({'file': item['record']['name'], 'type': type(exc).__name__,
                                   'message': str(exc)[:1000]})
        return errors

class Pages:
    def __init__(self, store, ordinal, n):
        need(type(ordinal) is int and 0 <= ordinal < 177 and type(n) is int and 0 < n <= 25000,
             'fixed original case axis')
        self.store, self.ordinal, self.n = store, ordinal, n
        self.next, self.item, self.rows_in_page = 0, None, 0
        self.parts = []

    def close(self):
        if self.item is not None:
            self.store.close_file(self.item)
            self.item = None
            self.rows_in_page = 0

    def append(self, row):
        need(self.next < self.n and type(row) is list and len(row) == 9 and row[0] == self.next,
             'one unique ascending original-state row')
        raw = encoded(row)
        need(len(raw) <= 65536, 'bounded complete exact state record')
        if self.item is not None and (self.rows_in_page == 256
                                     or self.item['record']['bytes'] + len(raw) > MIB // 2):
            self.close()
        if self.item is None:
            name = 'WORLD_%03d_ROWS_%03d.jsonl' % (self.ordinal, len(self.parts))
            self.item = self.store.open_file(name)
            self.item['record'].update(first_state=self.next, completed_row_writes=0)
            self.parts.append(self.item['record'])
        self.store.write_piece(self.item, raw)
        self.rows_in_page += 1
        self.next += 1
        self.item['record']['completed_row_writes'] += 1
        if self.next == self.n:
            self.close()

    def finish(self):
        need(self.next == self.n and not self.store.poisoned, 'complete fixed-world row stream')
        self.close()
        return {'state_order': 'original ascending index', 'completed_row_writes': self.next,
                'parts': self.parts, 'page_bytes_max': MIB // 2, 'page_rows_max': 256,
                'row_bytes_max': 65536, 'fsync_scope': 'every completed page'}
