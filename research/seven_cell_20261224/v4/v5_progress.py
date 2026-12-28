"""Validate only aggregate directory observations. Never read any source payload."""
from pathlib import Path
from datetime import datetime,timezone
import json

HERE=Path(__file__).resolve().parent


def validate():
    launch=json.loads((HERE/"v5_launch.json").read_bytes())
    initial=launch["execution"]
    data=json.loads((HERE/"v5_progress.json").read_bytes())
    if data["source"]!=launch["source_commit"] or data["observations"][0]!=initial["inspection"]:
        raise ValueError("launch identity")
    last=initial["created_unix_ms"]
    before=[[0,0,0] for _ in range(7)]
    for item in data["observations"]:
        if item["source_payload_reads"] or item["asof_ms"]<=last or item["present"]!=initial["inspection"]["present"]:
            raise ValueError("observation")
        rows=item["active_retained_phase_dirs"]
        for row,prior in zip(rows,before,strict=True):
            a,r,k=row
            if not (0<=r<=a<=8 and k>=a and all(x>=y for x,y in zip(row,prior,strict=True))):
                raise ValueError("unexpected directory history")
        before=rows
        last=item["asof_ms"]
    return dict(asof=datetime.fromtimestamp(last/1000,tz=timezone.utc).isoformat(),
                retained_file_counts=[s[1] for s in before],observations=len(data["observations"]))


if __name__=="__main__":
    print(json.dumps(validate(),indent=2,sort_keys=True))
