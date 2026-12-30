"""Sparse integer readout. No corpus, optimizer, clock or permission inputs."""
from pathlib import Path
import json

COLUMNS = ('date', 'time', 'anchor', 'alarm', 'recurrence', 'protected')
# Base score in one of the first two columns. Context columns add to that score.
# A value of zero in the first two columns is a structural zero.
ROWS = {
    'relative_day':   [13,  0, 0, 0, -16, -16],
    'weekday':        [14,  0, 0, 0, -16, -16],
    'calendar_unit':  [12,  0, 0, 0, -16, -16],
    'month':          [ 9,  0, 3, 0, -16, -16],
    'day_number':     [10,  0, 2, 0, -16, -16],
    'ordinal':        [ 7,  0, 4, 0, -16, -16],
    'numeric_date':   [16,  0, 0, 0, -16, -16],
    'calendar_date':  [16,  0, 0, 0, -16, -16],
    'period':         [13,  0, 0, 0, -16, -16],
    'spoken_date':    [16,  0, 0, 0, -16, -16],
    'bare_hour':      [ 0,  6, 5, 4, -16, -16],
    'clock':          [ 0, 13, 0, 0, -16, -16],
    'spoken_clock':   [ 0, 14, 0, 0, -16, -16],
    'clock_range':    [ 0, 16, 0, 0, -16, -16],
    'duration':       [ 0, 13, 0, 0, -16, -16],
    'relative_time':  [ 0, 15, 0, 0, -16, -16],
}
THRESHOLD = 10


def canonical():
    return json.dumps(dict(schema='hepta.clock-spans.weights.v1', columns=COLUMNS,
                           rows=ROWS, threshold=THRESHOLD), sort_keys=True, indent=1) + '\n'


def load(edits=None):
    raw = Path(__file__).with_name('WEIGHTS.json').read_text(encoding='utf8')
    if raw != canonical():
        raise ValueError('unexpected weight file')
    rows = json.loads(raw)['rows']
    if edits is not None:
        if type(edits) is not dict:
            raise ValueError('edits must be a dict')
        for pair, v in edits.items():
            if not (type(pair) is tuple and len(pair) == 2 and pair[0] in rows and pair[1] in COLUMNS
                    and type(v) is int and -16 <= v <= 16):
                raise ValueError('bad direct edit')
            row, column = pair
            i = COLUMNS.index(column)
            if i < 2 and (not rows[row][i] or v < 0):
                raise ValueError('cannot change span type')
            rows[row][i] = v
    return {k: tuple(v) for k, v in rows.items()}


if __name__ == '__main__':
    print(canonical(), end='')
