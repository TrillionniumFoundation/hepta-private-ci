"""Verify only fields present in the surviving first-run summary."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent


def get(name):
    return json.loads((HERE/(name+'.json')).read_bytes())


def compare():
    first,result=get('FIRST_SUMMARY'),get('RESULT')
    initial,final=get('GUARD_FIRST'),get('GUARD')
    assert first['numpy']==result['assets']['numpy']
    assert first['hiaMaxQ24']==[result['assets'][k]['hiaMaxQ24'] for k in ('digits','words')]
    cases={'ledger':result['ledger'],**result['extension']}
    for name,old in first['cases'].items():
        now=cases[name]
        for arm,values in old.items():
            assert values==[now['arms'][arm][k] for k in first['rowOrder']]
        assert first['languageCorrectEnEsZh'][name]==[now['language'][l]['correct'] for l in ('en','es','zh')]
    for k,values in first['singleDigits'].items():
        w=result['singleDigits'][k]
        assert values==[w['n'],w['full']['correct'],w['raw']['correct'],w['legacy']['correct'],
                        w['full']['wrong'],w['legacy']['wrong']]
    for tag,values in first['passes'].items():
        group=result['tests'][tag]
        assert group['n']==first['nPerFault']
        assert values==[sum(group['passes'][k].values()) for k in first['faultOrder']]
    assert first['exactSubstitution']==result['tests']['changed']['exactSubstitution']
    changes={k:first[k+'Q24']!=result['assets'][k]['full'] for k in ('words','digits')}
    changes['letters']=initial.pop('parameters')!=final.pop('parameters')
    assert initial==final
    return dict(countersChecked=True,wordDigitBranches=sum(len(v) for v in first['cases'].values()),
                faultBranches=len(first['passes'])*len(first['faultOrder']),
                changedFonts=sorted(k for k,v in first['fonts'].items() if v!=result['assets']['fonts'][k]),
                changedQ24=changes)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    print(json.dumps(compare(),sort_keys=True,indent=1))
