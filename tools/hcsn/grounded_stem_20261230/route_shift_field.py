"""A scoped 32-byte upper-window edit. Inputs are prepared binary64 (distance, old drift)."""
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
from struct import pack, unpack

from route_shift import UNIT, contains, model, number, require

# Machine-independent IEEE 754 binary64, little-endian. No input-dependent table.
FIELDS = ('reset', 'anchor_drift', 'slope', 'old_anchor')
PRIMARY = bytes.fromhex('0c678fe4e3ccf03fb2c710060273d53f00000000000020c0bac06b384ad2bc3f')


@dataclass(frozen=True)
class UpperWindow:
    field: bytes = b''

    def __post_init__(self):
        require(type(self.field) is bytes and len(self.field) in (0, 32), 'payload')
        if self.field:
            a, d0, slope, anchor = unpack('<4d', self.field)
            require(all(map(isfinite, (a, d0, slope, anchor))) and .5 <= a <= 1.25, 'weights')

    def predict(self, x, d):
        """Return (M, J) as two outward integer endpoint pairs with denominator UNIT."""
        require(type(x) is float and type(d) is float and .25 <= x <= 1.25 and
                -.6 <= d <= .6, 'context')
        if self.field:
            a, d0, slope, anchor = unpack('<4d', self.field)
            mu = d0+slope*(d-anchor)
        else:
            a, mu = .85, d
        require(0 <= mu <= .6, 'unsupported drift')
        return model(*map(number, (x, a, mu, .8, .2, 1.2)))


def check_field(doc):
    prior, edited = UpperWindow(), UpperWindow(PRIMARY)
    same = UpperWindow(prior.field)
    require(doc['methods'][0]['f64le'] == PRIMARY.hex(), 'archive field')
    require(tuple(doc['field_order']) == FIELDS, 'order')
    results = []
    for source, saved in zip(doc['inputs'], doc['methods'][0]['rows']):
        x, _, d, *_ = source['parameters']
        old, new, restored = prior.predict(x, d), edited.predict(x, d), same.predict(x, d)
        require(old == restored and old != new, 'restored upper window')
        for j in range(2):
            contains(saved['old'][j], old[j], 'old')
            contains(saved['prediction'][j], new[j], 'new')
        results.append([(x+y)/(2*UNIT) for x, y in new])
    require(len(results) == 5, 'records')
    refusals = 0
    for action in [lambda: UpperWindow(b'x'), lambda: UpperWindow(pack('<4d', 0., 1., 2., 3.)),
                   lambda: edited.predict(0., .1), lambda: edited.predict(.5, .59),
                   lambda: edited.predict(True, .2)]:
        try:
            action()
        except ValueError:
            refusals += 1
    require(refusals == 5, 'fail closed')
    return dict(weight_bytes=len(PRIMARY), contexts=len(results), rollback_equal=True,
                rejected=refusals, midpoint_displays=results)


if __name__ == '__main__':
    path = Path(__file__).resolve().with_name('route_shift.json')
    print(json.dumps(check_field(json.loads(path.read_bytes()))))
