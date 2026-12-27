"""Differences in percentage points vs 20-episode PPO, recomputed from
Raza et al., arXiv:2612.17806v1, Table II (CC BY 4.0). No robot replay.
Columns are four LLMs then PPO-200 and PPO-1000. All points are rounded.
"""
import json

DELTA=[
    [12,8,-24,7,9,12],
    [11,11,11,11,4,11],
    [4,5,11,8,8,10],
    [0,3,6,12,-3,6],
    [6,-29,-21,7,12,10],
    [7,7,4,7,6,9],
    [34,8,87,79,82,87],
    [5,4,-14,4,2,8],
    [41,19,43,41,6,28],
    [28,30,30,29,5,18],
    [7,-32,-23,7,1,8],
    [17,10,-14,25,7,12],
    [2,25,9,35,7,24],
    [10,11,10,9,9,-7],
    [18,-9,36,12,2,17],
    [4,9,17,11,5,6],
]

def compare():
    ans={}
    for j,name in enumerate(('Opus 5.5','Sonnet 5.5','Fable 5.1','Fable 5.2','per_row_best')):
        item={}
        for budget,column in ((20,None),(200,4),(1000,5)):
            d=[(row[j] if j<4 else max(row[:4]))-(row[column] if column else 0) for row in DELTA]
            item[budget]=[sum(x>0 for x in d),d.count(0),sum(x<0 for x in d)]
        ans[name]=item
    return ans

if __name__=='__main__':
    print(json.dumps(compare(),sort_keys=True))
