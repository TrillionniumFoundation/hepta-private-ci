"""G17A, fixed 257 x 3 signed i16. Local, externally pinned, offline receiver.

No network protocol, self-supplied trust root, release authority, or scoring.
The database is a disposable local cache. Selections are explicit and local.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
import re
import sqlite3
import struct
from typing import NamedTuple

TOP1, RESTORE = 'TOP1', 'RESTORE'
ROWS = 257
HEADER = struct.Struct('<4sBBHHH')
LENGTH = {'manifest': 108, 'body': 1093, 'offset': 514}
FRAME = 40


class Invalid(ValueError):
    """Invalid protocol value or inconsistent binding."""


class NotReady(RuntimeError):
    """No current selection for this external expectation or incomplete parts."""


class Stale(RuntimeError):
    """The local pointer is no longer at the supplied revision."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def _hex(s):
    require(type(s) is str and re.fullmatch('[0-9a-f]{64}', s), 'lowercase SHA-256 hex')


def _level(value):
    require(value in (TOP1, RESTORE), 'unknown level')


@dataclass(frozen=True)
class Pins:
    manifest_sha256: str
    original_sha256: str

    def __post_init__(self):
        _hex(self.manifest_sha256)
        _hex(self.original_sha256)


class Need(NamedTuple):
    kind: str
    sha256: str
    nbytes: int

    @property
    def framed_bytes(self):
        return self.nbytes + FRAME


@dataclass(frozen=True)
class Selection:
    pins: Pins
    level: str
    revision: int

    def __post_init__(self):
        require(isinstance(self.pins, Pins), 'external pins')
        _level(self.level)
        require(type(self.revision) is int and self.revision > 0, 'revision')


@dataclass(frozen=True)
class Snapshot:
    selection: Selection
    layout: int
    _differences: tuple = field(repr=False)
    _raw: bytes | None = field(repr=False)

    @property
    def original_verified(self):
        return self._raw is not None

    def original(self):
        if not self.original_verified:
            raise NotReady('RESTORE selection required')
        return self._raw

    def top1(self, row):
        require(isinstance(row, (tuple, list)) and len(row) == ROWS, 'feature width')
        require(all(type(x) is int and -8 <= x <= 8 for x in row) and row[-1] == 8, 'integral features and bias')
        # Python integers preserve the exact signed difference, including ties.
        one = sum(a * x for (a, _), x in zip(self._differences, row, strict=True))
        two = sum(b * x for (_, b), x in zip(self._differences, row, strict=True))
        return 0 if 0 >= one and 0 >= two else (1 if one >= two else 2)


def _request(pins, level):
    require(isinstance(pins, Pins), 'two external pins required')
    _level(level)


def _manifest(blob, pins):
    tag, layout, cols, rows, body_size, offset_size = HEADER.unpack_from(blob)
    require((tag, cols, rows, body_size, offset_size) == (b'G17A', 3, ROWS, 1093, 514)
            and layout in (0, 1), 'G17A header')
    require(blob[12:44].hex() == pins.original_sha256, 'original pin in manifest')
    return (layout, Need('body', blob[44:76].hex(), LENGTH['body']),
            Need('offset', blob[76:108].hex(), LENGTH['offset']))


def _differences(blob):
    # 257 consecutive 34-bit words, least significant bit first.
    packed = int.from_bytes(blob, 'little')
    out = []
    for _ in range(ROWS):
        a = (packed & 0x1ffff) - 65535
        b = ((packed >> 17) & 0x1ffff) - 65535
        # Also excludes 0x1ffff and rows with no feasible signed i16 common shift.
        require(max(0, a, b) - min(0, a, b) <= 65535, 'impossible i16 triple')
        out.append((a, b))
        packed >>= 34
    require(packed == 0, 'nonzero trailing six bits')
    return tuple(out)


def _original(layout, diffs, offset, pins):
    triples = []
    for (w,), (a, b) in zip(struct.iter_unpack('<h', offset), diffs, strict=True):
        row = (w, w + a, w + b)
        require(min(row) >= -32768 and max(row) <= 32767, 'i16 range after offset')
        triples.append(row)
    groups = triples if layout == 1 else zip(*triples, strict=True)
    raw = struct.pack('<771h', *(w for group in groups for w in group))
    require(sha256(raw).hexdigest() == pins.original_sha256, 'reconstructed original')
    return raw


def _matches(need, blob):
    return (type(blob) is bytes and len(blob) == need.nbytes
            and sha256(blob).hexdigest() == need.sha256)


def _get(conn, need):
    found = conn.execute('SELECT payload FROM parts WHERE role=? AND digest=?',
                         (need.kind, need.sha256)).fetchone()
    # A missing/truncated cache entry can be refetched by exact role and digest.
    return found[0] if found is not None and _matches(need, found[0]) else None


def _resolve(conn, pins, level):
    """Return next Need, or (layout, differences, verified bytes or None)."""
    _request(pins, level)
    header = Need('manifest', pins.manifest_sha256, LENGTH['manifest'])
    blob = _get(conn, header)
    if blob is None:
        return header
    layout, body, offset = _manifest(blob, pins)
    value = _get(conn, body)
    if value is None:
        return body
    diffs = _differences(value)
    if level == TOP1:
        return (layout, diffs, None)
    delta = _get(conn, offset)
    if delta is None:
        return offset
    return (layout, diffs, _original(layout, diffs, delta, pins))


def _pointer(conn):
    row = conn.execute('SELECT manifest, original, level, revision FROM current WHERE id=1').fetchone()
    return None if row is None else Selection(Pins(*row[:2]), *row[2:])


def _store(conn, need, blob):
    conn.execute('INSERT OR REPLACE INTO parts VALUES(?,?,?)', (need.kind, need.sha256, blob))


def _publish(conn, selection):
    pins = selection.pins
    conn.execute('INSERT OR REPLACE INTO current VALUES(1,?,?,?,?)',
                 (pins.manifest_sha256, pins.original_sha256, selection.level, selection.revision))


class Receiver:
    """One database, one current pointer. Parent directory must already exist."""
    def __init__(self, path, *, readonly=False):
        self.path = Path(path).absolute()
        self.readonly = readonly
        if not readonly:
            with self._tx(write=True) as conn:
                conn.execute('CREATE TABLE IF NOT EXISTS parts('
                             'role TEXT NOT NULL, digest TEXT NOT NULL, payload BLOB NOT NULL,'
                             'PRIMARY KEY(role,digest)) WITHOUT ROWID')
                conn.execute('CREATE TABLE IF NOT EXISTS current('
                             'id INTEGER PRIMARY KEY CHECK(id=1), manifest TEXT NOT NULL,'
                             'original TEXT NOT NULL, level TEXT NOT NULL, revision INTEGER NOT NULL)')

    @contextmanager
    def _tx(self, *, write=False):
        if write and self.readonly:
            raise PermissionError('read-only receiver')
        mode = 'rwc' if write else 'ro'
        conn = sqlite3.connect(self.path.as_uri() + '?mode=' + mode, uri=True, isolation_level=None)
        try:
            if write:
                conn.execute('PRAGMA synchronous=FULL')
                require(conn.execute('PRAGMA journal_mode').fetchone()[0] == 'delete',
                        'dedicated SQLite database with DELETE journal required')
            conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield conn
            conn.execute('COMMIT')
        finally:
            # SQLite rolls back an uncommitted transaction on close.
            conn.close()

    def next_part(self, pins, level):
        with self._tx() as conn:
            value = _resolve(conn, pins, level)
            return value if isinstance(value, Need) else None

    def accept(self, pins, kind, blob):
        """Commit exactly one verified object. Returns False for an exact cache hit."""
        _request(pins, TOP1)
        require(kind in LENGTH and type(blob) is bytes, 'role and bytes')
        with self._tx(write=True) as conn:
            header = Need('manifest', pins.manifest_sha256, LENGTH['manifest'])
            if kind == 'manifest':
                need = header
            else:
                manifest = _get(conn, header)
                if manifest is None:
                    raise NotReady('manifest first')
                _, body, offset = _manifest(manifest, pins)
                need = body if kind == 'body' else offset
            require(_matches(need, blob), 'part length or digest')
            if _get(conn, need) == blob:
                changed = False
            else:
                _store(conn, need, blob)
                changed = True
            # Check before commit, including a cache hit. A body-only consumer
            # never needs to fetch an offset. An offset is only accepted after a body.
            if kind == 'manifest':
                _manifest(blob, pins)
            elif kind == 'body':
                _differences(blob)
            elif isinstance(_resolve(conn, pins, RESTORE), Need):
                raise NotReady('verified body required before offset')
            return changed

    def select(self, pins, level, *, expected):
        """Explicit local switch. expected=None only for an unselected store."""
        _request(pins, level)
        require(expected is None or isinstance(expected, Selection), 'previous selection')
        with self._tx(write=True) as conn:
            old = _pointer(conn)
            if old != expected:
                raise Stale('local selection changed')
            resolved = _resolve(conn, pins, level)
            if isinstance(resolved, Need):
                raise NotReady('need ' + resolved.kind)
            if old and (old.pins, old.level) == (pins, level):
                return old
            selected = Selection(pins, level, 1 if old is None else old.revision + 1)
            _publish(conn, selected)
            return selected

    def open_current(self, pins, level, *, revision=None):
        """A single SQLite view, revalidated against caller-provided expectations."""
        _request(pins, level)
        with self._tx() as conn:
            selection = _pointer(conn)
            if selection is None or (selection.pins, selection.level) != (pins, level):
                raise NotReady('no matching current selection')
            if revision is not None and (type(revision) is not int or selection.revision != revision):
                raise Stale('unexpected revision')
            value = _resolve(conn, pins, level)
            if isinstance(value, Need):
                raise NotReady('refetch ' + value.kind)
            return Snapshot(selection, *value)
