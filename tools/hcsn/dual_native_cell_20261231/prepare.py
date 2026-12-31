"""Freeze exact dependencies, full genes, copied closed service states and a finite call plan."""
import argparse
import json
from pathlib import Path
import platform
import shutil
import sqlite3
import sys
from .calls import KERNELS
from .common import canonical, identity, save, sha, write_bytes
from .contract import Catalog
from .native import INSTALLATION, PIN, tree_manifest
from .plan import declaration


def prepare(root, output, mechanical):
    root, output, mechanical = Path(root), Path(output), Path(mechanical)
    output.mkdir(parents=True, exist_ok=False)
    code = Path(__file__).resolve().parents[3]
    files = tree_manifest(code)
    before = json.loads((mechanical/"PRE_RUN.json").read_bytes())
    result = json.loads((mechanical/"RESULT.json").read_bytes())
    if not result["passed"] or result["new_native_calls"] or result["new_core_vm_calls"]:
        raise ValueError("successful zero-native mechanical qualification required")
    tested = before["sources"]
    for name in ("common.py","contract.py","calls.py","owner.py","native.py","test_owner.py"):
        key="tools/hcsn/dual_native_cell_20261231/"+name
        if tested.get(key) != files.get(key):
            raise ValueError("tested source changed: "+key)
    shutil.copytree(code, output/"source")
    shutil.copytree(root/"inputs", output/"inputs")
    shutil.copytree(root/"parents", output/"services")
    shutil.copytree(mechanical, output/"mechanical")
    custody = (root/"PARENT_CUSTODY.json").read_bytes()
    write_bytes(output/"PARENT_CUSTODY.json", custody)
    catalog = Catalog((output/"inputs/MEMORY_GENE.json").read_bytes(),
        tuple((output/"inputs"/name).read_bytes() for name in ("HEAD-1-64.json","HEAD-1-37.json")))
    save(output/"GENOME.json", catalog.document)
    save(output/"EXPRESSIONS.json", {k:doc for k,(_,doc) in catalog.expressions.items()})
    slots, services = {}, {}
    for role in ("memory", "stopping"):
        state=output/"services"/role
        services[role] = tree_manifest(state)
        db=sqlite3.connect("file:"+str(state/"state.sqlite3")+"?mode=ro&immutable=1",uri=True)
        db.row_factory=sqlite3.Row
        rows=[dict(r) for r in db.execute("SELECT * FROM slots")]
        if len(rows)!=1 or rows[0]["generation"]!="1":
            raise ValueError("one fixed previously qualified image generation required")
        row=rows[0]
        ref=json.loads(db.execute("SELECT artifact FROM versions WHERE slot=? AND generation=?",
                                 (row["name"],row["generation"])).fetchone()[0])
        if ref["sha256"]!=KERNELS[role]["image"]:
            raise ValueError("image differs from qualified numerical ABI")
        if any(r[0]!="closed" for r in db.execute("SELECT state FROM hia_owned_lease_owners_v1")):
            raise ValueError("source service has an unresolved owner")
        if db.execute("SELECT count(*) FROM hia_owned_lease_calls_v1 WHERE state!='complete'").fetchone()[0]:
            raise ValueError("source service has an unresolved call")
        slots[role]=dict(name=row["name"],generation=row["generation"],artifact=ref,row=row,
            initial_owned_calls=db.execute("SELECT count(*) FROM hia_owned_lease_calls_v1").fetchone()[0])
        db.close()
    frozen_plan=declaration()
    runtime_manifest=dict(schema="hepta.dual-native-cell-runtime.v1",sources=files,
        input_files=tree_manifest(output/"inputs"), genome=catalog.identity,
        expressions={k:doc for k,(_,doc) in catalog.expressions.items()},
        retained_services=services, slots=slots, parent_custody=identity(custody),
        plan=frozen_plan, hepta_pin=PIN, installation=INSTALLATION, kernels=KERNELS,
        environment=dict(python=platform.python_version(),machine=platform.machine(),
                         implementation=platform.python_implementation(),byteorder=sys.byteorder))
    runtime=sha(canonical(runtime_manifest))
    protocol=dict(schema="hepta.dual-native-cell-freeze.v1",runtime=runtime,
        runtime_manifest=runtime_manifest,plan=frozen_plan,
        promotion="no production or quality promotion in this finite mechanical composition",
        native_status="zero new native calls before this freeze")
    save(output/"PROTOCOL.json",protocol)
    save(output/"FROZEN.json",dict(schema="hepta.dual-native-cell-file-freeze.v1",
        files=tree_manifest(output),protocol=identity((output/"PROTOCOL.json").read_bytes())))
    print(json.dumps(dict(status="frozen_zero_native",runtime=runtime,
        protocol=identity((output/"PROTOCOL.json").read_bytes()),members=len(tree_manifest(output)),
        owned_native_budget=15,new_build_native_budget=0,new_core_vm_budget=0),sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",required=True);parser.add_argument("--output",required=True)
    parser.add_argument("--mechanical",required=True)
    args=parser.parse_args()
    prepare(args.root,args.output,args.mechanical)
