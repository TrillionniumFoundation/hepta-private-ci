"""Read an original bridge result without constructing or invoking a provider."""
import argparse
from pathlib import Path
import sqlite3
import sys
from . import provider as p


def read_original(path, scope, wire):
    keys={"schema","request_id","generation","encoder_digest","input_digest","input_features_q24","expected_revision"}
    if type(wire) is not dict or set(wire)!=keys or wire["schema"]!=p.BRIDGE:
        raise ValueError("invalid original bridge request")
    p.journal.counter(wire["expected_revision"],"original revision")
    p.journal.counter(wire["generation"],"original generation",1)
    p.journal.identity(wire["encoder_digest"]);p.journal.identity(wire["input_digest"])
    if type(wire["request_id"]) is not str or not 1<=len(wire["request_id"])<=256:
        raise ValueError("invalid original request identifier")
    request=dict(op="encode",request_id=wire["request_id"],expected_generation=wire["generation"],
        expected_revision=wire["expected_revision"],payload={k:wire[k] for k in ("encoder_digest","input_digest","input_features_q24")})
    request["payload"]["bridge_request_id"]=wire["request_id"]
    frozen=dict(payload=request,expected_revision=wire["expected_revision"],expected_generation=wire["generation"])
    key=p.journal.scope_key(scope);path=Path(path).absolute()
    if not path.is_file():return dict(found=False,executed=False)
    connection=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=15,isolation_level=None)
    connection.row_factory=sqlite3.Row
    try:
        if connection.execute("PRAGMA user_version").fetchone()[0]!=1:raise ValueError("unsupported original-result store")
        row=connection.execute("SELECT * FROM events WHERE scope=? AND request_id=?",(key,wire["request_id"])).fetchone()
        if row is None:return dict(found=False,executed=False)
        if len(row["record_json"].encode())>p.journal.MAX_JSON_BYTES:raise ValueError("oversized original record")
        record=p.strict_json(row["record_json"])
        if (p.journal.digest(record)!=row["record_digest"] or record["schema"]!=p.journal.SCHEMA
                or p.journal.scope_key(record["scope"])!=key or record["request_id"]!=wire["request_id"]
                or record["revision"]!=row["revision"] or p.journal.digest(record["request"])!=row["request_digest"]
                or p.journal.digest(frozen)!=row["request_digest"]
                or record["request"]!=frozen):raise ValueError("original request binding or record integrity differs")
        result=record["response"]
        if (result["revision"]!=wire["expected_revision"]+1 or result["generation"]!=wire["generation"]
                or result["model_identity"]!=wire["encoder_digest"] or result["scope"]!=scope):
            raise ValueError("original response binding differs")
        response=dict(schema=p.BRIDGE,request_id=wire["request_id"],generation=result["generation"],
            encoder_digest=wire["encoder_digest"],input_digest=wire["input_digest"],
            feature_vector_q24=result["feature_vector_q24"],provider_revision=result["revision"],
            model_identity=result["model_identity"],provider_scope=scope["run"])
        return dict(found=True,executed=False,original_response=response,record_digest=row["record_digest"])
    finally:connection.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True);parser.add_argument("--scope",required=True);args=parser.parse_args()
    try:
        raw=sys.stdin.buffer.readline(p.journal.MAX_JSON_BYTES+1)
        if not raw or len(raw)>p.journal.MAX_JSON_BYTES:raise ValueError("one bounded original request is required")
        scope=dict(principal="local-provider",run=args.scope,cell="shared")
        print(p.journal.canonical(read_original(args.db,scope,p.strict_json(raw))));return 0
    except Exception as error:
        print(p.journal.canonical(dict(found=False,error=type(error).__name__,message=str(error))));return 2


if __name__=="__main__":raise SystemExit(main())
