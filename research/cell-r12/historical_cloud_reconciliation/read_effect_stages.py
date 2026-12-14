"""Read complete effect stage names, preserving unknown stages instead of dropping them."""
import datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3

REQUESTS = (
    "cells9-aws-kaggle-92276e",
    "cells-r3-protect-43ddd4",
    "cells-r3-exactclock-43ddd4",
    "cells-r3-kaggleclock-43ddd4",
    "cells7-kaggle-f4ef9-92276e",
    "cells10-interval-kaggle-92276e",
    "cell11-credit-kaggle-b7480e",
)
def main():
    database=Path("/home/qian-qi/.local/state/hepta-compute/router.sqlite3")
    connection=sqlite3.connect(database.as_uri()+"?mode=ro",uri=True,timeout=15)
    connection.execute("PRAGMA query_only=ON")
    connection.execute("BEGIN")
    for request_id in REQUESTS:
        row=connection.execute("SELECT data FROM jobs WHERE request_id=?",(request_id,)).fetchone()
        if row is None:
            raise ValueError("missing original request")
        record=json.loads(row[0])
        if record.get("request_id")!=request_id:
            raise ValueError("original request identity mismatch")
        effects=record.get("effects",{})
        selected={}
        for stage,value in effects.items():
            if not re.fullmatch(r"[a-z_]{1,64}",stage) or not isinstance(value,dict):
                raise ValueError("unexpected effect stage structure")
            selected[stage]={key:value[key] for key in ("status","at","error_code","code") if key in value}
        print(json.dumps({"schema":"cell-r12-historical-effect-stages-v1",
          "request_id":request_id,"provider":record["provider"],"provider_request_id":record["provider_request_id"],
          "state":record["state"],"updated_at":record["updated_at"],
          "record_sha256":hashlib.sha256(row[0].encode()).hexdigest(),
          "observed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "database_mode":"ro","query_only":True,"provider_calls":0,
          "effect_stage_names":sorted(effects),"effects":selected,
          "receipt_names":sorted(record.get("receipts",{}))},sort_keys=True),flush=True)
    connection.rollback()
    connection.close()
if __name__=="__main__":
    main()
