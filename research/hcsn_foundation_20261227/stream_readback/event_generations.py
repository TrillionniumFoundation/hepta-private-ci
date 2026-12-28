"""One local host, two immutable CPU head variants and retained readers."""
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import sqlite3

from event_rows import require
from tools.hcsn.direct_stem_20261227.qualification_helpers import digest, execute, source_pins
from tools.hcsn.direct_stem_20261227.head_patch import install_cpu


@dataclass(frozen=True)
class Session:
    """Retain the selected model throughout one logical request."""
    number: int
    version: str
    _model: object

    def step(self, inputs, state=None):
        result, state, timing = execute(self._model, inputs, state=state)
        require(timing['finite'] and not timing['gradients_present'], 'inference')
        return result, state


def variants(verified_base, manifest, patch, patch_id):
    """The caller retains the base loader receipt and pins a private edit manifest.

    The upstream assignment function sees a private copy of every head.
    Nothing may train, move or mutate the shared core or either snapshot.
    """
    require(digest(Path(patch)/'head_edit.json') == patch_id, 'edit pin')
    require(not verified_base.training and not any(p.requires_grad or p.device.type != 'cpu'
                                                  for p in verified_base.parameters()), 'CPU eval')
    shared = (verified_base.input_projection, verified_base.blocks)
    edited = deepcopy(verified_base, {id(m): m for m in shared})
    require(edited.blocks is verified_base.blocks and
            edited.input_projection is verified_base.input_projection, 'body sharing')
    original = dict(verified_base.named_parameters())
    for key, value in edited.named_parameters():
        same = value.data_ptr() == original[key].data_ptr()
        require(same != key.startswith('heads.'), 'head isolation')
    outcome = install_cpu(edited, Path(patch), manifest, source_pins())
    require(outcome['head'] == 'ACT' and outcome['bytes_exact'], 'ACT assignment')
    return {manifest: verified_base, patch_id: edited}


class Generations:
    """Local pointer history. Reopen with the same two verified files and expected generation."""

    def __init__(self, location, versions, base, edit):
        self.location = Path(location)
        require(base != edit and set(versions) == {base, edit}, 'two versions')
        self.ids = (base, edit)
        self.versions = dict(versions)

    def _open(self):
        uri = self.location.absolute().as_uri() + '?mode=rw'
        db = sqlite3.connect(uri, uri=True, isolation_level=None, timeout=5)
        db.execute('PRAGMA synchronous=FULL')
        return db

    def create(self):
        with self.location.open('xb'):
            pass
        self._initialize_reserved()

    def resume_creation(self, pending_versions):
        """Finish only an externally recorded, unfinished initial creation.

        Require the same private location and a separate retained record of
        the original base and edit. Never use this to resolve a missing file,
        lost storage or a register that has already entered normal service.
        """
        require(pending_versions == self.ids, 'pending creation')
        self._initialize_reserved()

    def _initialize_reserved(self):
        db = self._open()
        try:
            db.execute('BEGIN IMMEDIATE')
            require(self.location.stat().st_size == 0 and
                    not db.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchone(),
                    'nonempty register')
            db.execute('CREATE TABLE generation_v1 '
                       '(n INTEGER PRIMARY KEY, parent TEXT, active TEXT, base TEXT, edit TEXT)')
            db.execute('INSERT INTO generation_v1 VALUES(0,NULL,?,?,?)', (self.ids[0], *self.ids))
            db.commit()
        finally:
            db.close()

    def _current(self, db):
        row = db.execute('SELECT n, active, base, edit FROM generation_v1 '
                         'ORDER BY n DESC LIMIT 1').fetchone()
        require(row and row[2:] == self.ids and row[1] == self.ids[row[0] % 2], 'version identity')
        return row[:2]

    def retain(self, expected):
        db = self._open()
        try:
            number, version = self._current(db)
            require((number, version) == expected, 'expected selection')
            return Session(number, version, self.versions[version])
        finally:
            db.close()

    def switch(self, expected, target):
        """Append once, including rollback. A competing reader sees one committed row."""
        db = self._open()
        try:
            db.execute('BEGIN IMMEDIATE')
            n, version = self._current(db)
            require((n, version) == expected and target == self.ids[(n+1) % 2], 'transition')
            db.execute('INSERT INTO generation_v1 VALUES(?,?,?,?,?)',
                       (n+1, version, target, *self.ids))
            db.commit()
            return n+1, target
        finally:
            db.close()
