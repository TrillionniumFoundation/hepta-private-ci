"""Separate structural link checks from independently frozen evidence identities."""
from copy import deepcopy
import argparse
import json
from pathlib import Path
from normalize import SIZES,FRAMES,validate,canonical,sha,checked,need


def run(repo):
    names=('input_q24','drive_q24','prediction_q24','forecast_q24','scores_q24')
    expected=total=structural=normalized=0
    for size in SIZES:
        raw=checked(repo/f'research/hcsn_physical_frames_20261229/{size}.json',FRAMES[size])
        row=json.loads(raw)
        initial=canonical(validate(repo,row))
        for k in range(2):
            for i in range(2):
                for key in names:
                    for j in range(len(row['generations'][k]['steps'][i][key])):
                        altered=deepcopy(row)
                        altered['generations'][k]['steps'][i][key][j]^=1
                        total+=1
                        need(sha(canonical(altered)+b'\n')!=FRAMES[size],'frozen source missed an edit')
                        unbound=key=='scores_q24' and j>=12
                        expected+=int(unbound)
                        try:
                            result=canonical(validate(repo,altered))
                        except ValueError:
                            need(not unbound,'unexpected observation')
                            structural+=1
                        else:
                            need(unbound and sha(result)!=sha(initial),'wrong unsupported channel')
                            normalized+=1
    need(normalized==expected==192 and structural==816 and total==1008,'probe count')
    return dict(one_bit_cases=total,structurally_rejected=structural,
                beyond_drive_and_forecast=normalized,external_digest_rejections=total,
                unbound_physical_heads=['CTRL','VERIFY','ACT','LEARN'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    print(json.dumps(run(p.parse_args().repo),indent=2))
