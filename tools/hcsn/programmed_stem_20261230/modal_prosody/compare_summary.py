"""Compare fresh raw reports to the surviving aggregate measurement record."""
from pathlib import Path
import json

D = Path(__file__).resolve().parent


def load(name):
    return json.loads((D/name).read_bytes())


def stage(choices, report, first):
    development = load(choices)
    result = load(report)
    assert result['selected'] == development['selected']
    scenarios = {key:entry['changes'] for key, entry in result['conditions'].items()}
    options = {key:dict(eligible=entry['eligible'], ranking=entry['ranking'])
               for key, entry in development['variants'].items()}
    if first:
        tests, release = result['decision']['tests'], result['decision']['release']
    else:
        tests, release = result['gate'], result['release']
    for scenario in scenarios.values():
        for outcome in scenario.values():
            for k in ('exact', 'marker'):
                assert (outcome['new'][k]-outcome['old'][k] ==
                        outcome['gained_'+k]-outcome['lost_'+k])
    return dict(selected=result['selected'], development_ok=development['development_ok'],
                release=release, tests=tests, variants=options, conditions=scenarios)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    archive = load('SUMMARY.json')
    for key, src, result, first in [
            ('stage_one','DEVELOPMENT.json','VERIFICATION.json',True),
            ('stage_two','JOIN_DEV.json','JOIN_TEST.json',False)]:
        if stage(src, result, first) != archive[key]:
            raise ValueError(key+' aggregate mismatch')
        print(key, 'aggregate matches')
