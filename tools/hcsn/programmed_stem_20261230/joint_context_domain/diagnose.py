"""Post-registration failure audit from aggregate histories. No fitting or candidate replacement."""
import json
from pathlib import Path
D=Path(__file__).resolve().parent
def audit():
    cold=json.loads((D/'COLD.json').read_bytes())['streams']
    report={}
    for name,entry in cold.items():
        pieces=json.loads((D/f'PARTS_{name}.json').read_bytes())['piece']
        arms={}
        for policy in entry['ledger']:
            h=16
            path=[]
            exhausted=None
            for piece in pieces:
                row=piece['arms']
                change=round(row[policy][0]*row[policy][3])-round(row['share10'][0]*row['share10'][3])
                h+=change
                assert h>=0
                if exhausted is not None:assert h==0 and change==0
                if h==0 and exhausted is None:
                    exhausted=[piece['t']+1,piece['t']+row[policy][0]]
                path.append(h)
            assert h==16+entry['ledger'][policy]['totals'][2]
            arms[policy]=dict(balance_after_pieces=path,first_empty_interval=exhausted)
        # Each row retains the signed winner-minus-incumbent update for every eligible j,
        # including abstentions. These totals are unconditional on whether we actually switched.
        gross={}
        for k in range(2,4):
            for single in (0,1):
                for low in (0,1):
                    index=k*8+4+2*single+low
                    gross[f'votes{k}_single{single}_belowThird{low}']=entry['cells'][index]
        count=sum(v[0] for v in gross.values())
        assert count==entry['ledger']['majority']['eligible']
        report[name]=dict(arms=arms,eligible_strata=gross,all_majority_opportunities=count,
                    signed_margin_all_majority=sum(v[1] for v in gross.values()))
    return report
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(audit(),sort_keys=True,indent=1))
