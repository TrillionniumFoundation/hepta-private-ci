"""Read unmodified local service archives. No invocation, settlement or lease mutation."""
import json
import sqlite3
from types import SimpleNamespace
from contextlib import closing

from ..restart.run import OWNER, DIRECTIONS, binding
from ..run import (INSTALL, PINS, SLOT, WRITER, prepare, encode, recover, require, pin, expected)


class Store:
    def __init__(self,base,con):
        self.root = base/"artifacts"
        self.con = con

    def get(self,ref,kind):
        require(set(ref)=={"id","uri","sha256"},"record")
        hit, = self.con.execute("SELECT sha256,metadata FROM artifacts WHERE kind=? AND id=? AND uri=?",
                                (kind,ref["id"],ref["uri"])).fetchall()
        key = hit[0]
        require(key==ref["sha256"] and len(key)==64 and bytes.fromhex(key).hex()==key,"blob name")
        buf = (self.root/key).read_bytes()
        require(pin(buf)["sha256"]==key,"content")
        return buf,json.loads(hit[1])


def project(base,x,y):
    uri = (base/"state.sqlite3").resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as con:
        con.row_factory = sqlite3.Row
        con.execute("BEGIN")
        def only(table):
            row, = con.execute("SELECT * FROM "+table).fetchall()
            return row
        owner = only("hia_owned_lease_owners_v1")
        acquisition = only("hia_owned_leases_v1")
        current = only("leases")
        lease = json.loads(acquisition["lease"])
        artifact = lease["artifact"]
        require(artifact["sha256"]==PINS[WRITER][3] and lease["generation"]=="1" and
                lease["slot"]==SLOT and current["id"]==lease["id"]==acquisition["lease_id"] and
                current["slot"]==SLOT and current["generation"]=="1" and
                json.loads(current["artifact"])==artifact,"service identity")
        require(owner["owner"]==acquisition["owner"]==OWNER and acquisition["request_id"]=="lease"
                and json.loads(acquisition["request"])==dict(target_slot=SLOT,expected_generation="1",
                    expected_artifact=artifact),"request")
        require(json.loads(owner["binding"])==dict(schema="hepta.hia.owned-slot-leases.v1",
                owner=OWNER,session=binding(x,y,artifact),implementation=INSTALL),"session")
        service = SimpleNamespace(store=Store(base,con))
        rows = con.execute("SELECT * FROM hia_owned_lease_calls_v1").fetchall()
        table = {r["request_id"]:r for r in rows}
        require(1<=len(rows)==len(table)<=2 and set(table)==set(DIRECTIONS[:len(rows)]),"prefix")
        actual,ops,pending = x,[],None
        for i,key in enumerate(DIRECTIONS[:len(rows)]):
            goal = (y,x)[i]
            parts = prepare(actual,goal)
            r = table[key]
            require(r["owner"]==OWNER and r["acquire_request_id"]=="lease" and
                    json.loads(r["request"])==dict(acquire_request_id="lease",function=WRITER,
                    arguments=encode(parts),lease=lease),"original operation")
            if r["state"]=="pending":
                require(i+1==len(rows) and r["result"] is None and r["completed_ns"] is None,"pending")
                pending = key
                break
            require(r["state"]=="complete" and 0<int(r["started_ns"])<=int(r["completed_ns"]),"completion")
            buf,_ = recover(service,lease,json.loads(r["result"]),expected(parts),[])
            require(buf==goal,"target")
            ref = pin(json.dumps([OWNER,lease,key,r["request"],r["result"]],separators=(",",":"),
                                 sort_keys=True).encode())["sha256"]
            ops.append(dict(before=actual.hex(),after=buf.hex(),version=i,origin=ref))
            actual = buf
        state = owner["state"],acquisition["state"],current["active"]
        require((state==("open","active",1) and pending is not None) or
                (state==("closed","released",0) and len(ops)==2),"terminal")
        return ops,pending
