"""Finite integer edge priors and context offsets. No observations are loaded."""
from pathlib import Path
import json

PARAMETERS = {
    'weekday_on_period': 1,
    'weekend_on_period': 3,
    'cluster_date': 16,
    'calendar_position': 16,
    'range_direct': 16,
    'range_conjunction': 10,
    'range_context': 6,
    'date_child_cap': 10,
    'time_child_cap': 11,
    'distinct_clock_floor': 14,
}


def canonical():
    return json.dumps(dict(schema='hepta.loop-action.edge.v1',values=PARAMETERS),
                      sort_keys=True,indent=1)+'\n'


def load():
    raw = Path(__file__).with_name('WEIGHTS.json').read_text(encoding='utf8')
    if raw != canonical():
        raise ValueError('context weight drift')
    return json.loads(raw)['values']


if __name__ == '__main__':
    print(canonical(),end='')
