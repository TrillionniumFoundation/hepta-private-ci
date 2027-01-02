"""Narrow observation/actuation bridge for the frozen private-xcalc protocol.

The three vendor modules are byte-identical old action_live files. The glyph
segmentation/calibration below is adapted from its reader.py without importing
its Controller, Executor or language parser. This is a fixed-application adapter,
not general vision. Task points come from the current Session's numeric head.
"""
from dataclasses import asdict, dataclass
import base64
import hashlib
import importlib
import json
import math
from pathlib import Path
import re
import sys
import time

from ..objects import Frame, Node

VENDOR = Path(__file__).resolve().parent / 'vendor'
sys.path.insert(0, str(VENDOR))
legacy = importlib.import_module('live')
for name in ('isolate', 'observe', 'live'):
    if Path(sys.modules[name].__file__).resolve().parent != VENDOR:
        raise ValueError('another private display adapter is already imported')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def glyphs(image):
    xs = [k for k in range(len(image[0])) if any(row[k] for row in image)]
    groups = []
    for x in xs:
        if not groups or x > groups[-1][-1] + 1:
            groups.append([])
        groups[-1].append(x)
    return tuple(tuple(row[g[0]:g[-1]+1] for row in image if any(row[g[0]:g[-1]+1])) for g in groups)


def pixels(grid):
    height, width = len(grid), len(grid[0])
    flat = [v for row in grid for v in row]
    packed = bytes(sum(flat[k+j] << j for j in range(min(8, len(flat)-k))) for k in range(0, len(flat), 8))
    return dict(width=width, height=height, encoding='row-major bits, least significant bit first',
                packed_base64=base64.b64encode(packed).decode(), sha256=digest(packed))


class LCD:
    def __init__(self, pilot, emit):
        self.code = {}
        self.reads = 0
        for digit in '0123456789':
            pilot.press('AC')
            pilot.press(digit)
            grid = pilot.capture()
            text = pilot.selection()
            cells = glyphs(grid)
            legacy.check(len(cells) == 1 and text == digit, 'digit calibration')
            self.code[cells[0]] = digit
            emit(dict(operation='calibration', label=digit, selection=text, pixels=pixels(grid)))
        for key in ('AC', '1', '-', '2', '='):
            pilot.press(key)
        grid = pilot.capture()
        text = pilot.selection()
        cells = glyphs(grid)
        legacy.check(len(cells) == 2 and text == '-1' and self.code[cells[1]] == '1', 'minus calibration')
        self.code[cells[0]] = '-'
        legacy.check(len(self.code) == 11, 'glyph collision')
        emit(dict(operation='calibration', label='-', selection=text, pixels=pixels(grid)))
        self.fingerprint = digest(canonical(sorted((v, k) for k, v in self.code.items())))

    def read(self, pilot):
        grid = pilot.capture()
        text = pilot.selection()
        decoded = ''.join(self.code.get(cell, '?') for cell in glyphs(grid))
        legacy.check(re.fullmatch('-?[0-9]+', decoded) and decoded == text, 'LCD and private selection disagree')
        self.reads += 1
        return dict(value=int(decoded), decoded=decoded, selection=text, pixels=pixels(grid))


@dataclass(frozen=True)
class Observation:
    frame: Frame
    lcd: dict
    tree_sha256: str
    completed_ns: int
    sensor_fault: dict | None

    def record(self):
        return dict(frame=asdict(self.frame), frame_sha256=digest(canonical(asdict(self.frame))),
                    lcd=self.lcd, tree_sha256=self.tree_sha256, completed_ns=self.completed_ns,
                    sensor_fault=self.sensor_fault)


class Adapter:
    def __init__(self, pilot, lcd, emit):
        self.pilot, self.lcd, self.emit = pilot, lcd, emit
        self.revision = 0
        self.actual = {self.uid(w): w for w in pilot.keys.values()}

    def uid(self, widget):
        return f'xcalc:{self.pilot.window[1]:x}:{widget[1]:x}'

    def observe(self, *, ambiguous_digit=None):
        began = time.monotonic_ns()
        screen = legacy.tree()
        legacy.check(legacy.parse(screen) == self.pilot.layout, 'actual application tree changed')
        nodes = []
        fault = None
        for label, w in sorted(self.pilot.keys.items()):
            supplied = ambiguous_digit if ambiguous_digit is not None and label == '1' else label
            if supplied != label:
                fault = dict(type='injected_label_alias', uid=self.uid(w), true_label=label, supplied_label=supplied)
            nodes.append(Node(self.uid(w), 'button', supplied, (w[4], w[5], w[4]+w[2], w[5]+w[3])))
        reading = self.lcd.read(self.pilot)
        self.revision += 1
        obs = Observation(Frame(self.revision, began, 960, 760, tuple(nodes)), reading,
                          digest(screen.encode()), time.monotonic_ns(), fault)
        self.emit(dict(operation='observation', **obs.record()))
        return obs

    def _point(self, proposal):
        legacy.private()
        p = self.pilot
        legacy.check(p.proc.poll() is None and p.d and legacy.parse(legacy.tree()) == p.layout,
                     'application or geometry changed before dispatch')
        node = proposal.node
        legacy.check(node in proposal.frame.nodes and node.uid in self.actual, 'observed widget identity')
        w = self.actual[node.uid]
        legacy.check(node.bounds == (w[4], w[5], w[4]+w[2], w[5]+w[3]), 'actual widget bounds')
        legacy.check(len(proposal.point) == 2 and all(math.isfinite(v) for v in proposal.point), 'finite point')
        x, y = map(math.floor, proposal.point)
        legacy.check(w[4] < x < w[4]+w[2] and w[5] < y < w[5]+w[3], 'strict interior raster point')
        current = p.root
        for depth in range(7):
            a, b, child = legacy.I(), legacy.I(), legacy.W()
            ok = p.where(p.d, p.root, current, x, y, legacy.ct.byref(a), legacy.ct.byref(b), legacy.ct.byref(child))
            legacy.check(ok, 'window translation')
            if depth == 0:
                legacy.check(child.value == p.window[1], 'application identity')
            if not child.value:
                legacy.check(current == w[1] and current in p.windows and 0 < a.value < w[2] and 0 < b.value < w[3], 'exact widget hit')
                return x, y
            current = child.value
        raise ValueError('unexpected widget depth')

    def dispatch(self, proposal, revalidate, *, max_age_ns, suppress=False):
        xy = self._point(proposal)
        checked_at = time.monotonic_ns()
        revalidate(checked_at)
        began = time.monotonic_ns()
        legacy.check(0 <= began-proposal.frame.observed_ns <= max_age_ns, 'expired at dispatch API boundary')
        if not suppress:
            p = self.pilot
            legacy.check(p.motion(p.d, 0, *xy, 0), 'motion')
            legacy.check(p.button(p.d, 1, 1, 0), 'press')
            legacy.check(p.button(p.d, 1, 0, 0), 'release')
            p.sync(p.d, 0)
            p.presses += 1
            time.sleep(.012)
        result = dict(proposal_ordinal=proposal.ordinal, node_uid=proposal.node.uid,
                      source_frame_revision=proposal.frame.revision, point=list(proposal.point),
                      raster_point=list(xy), revalidated_ns=checked_at, dispatch_started_ns=began,
                      dispatch_finished_ns=time.monotonic_ns(), dispatched=not suppress,
                      explicit_suppression=suppress)
        self.emit(dict(operation='dispatch', **result))
        return result
