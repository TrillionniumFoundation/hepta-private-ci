"""Offline interop. Fixed source inputs and synthetic rows only. No production service entry."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
from pathlib import Path
from subprocess import DEVNULL, PIPE, Popen, run
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import json
import os
import select
import stat
import sys
import threading
import types

PINS={
    "file_metadata.py": "24b9df89816536db16dd35a74d6460b1a215981a00798393a00853da6077f5d3",
    "document_formats.py": "8d671c35a9669c1e6675cdbd5113e1048a3bc2a543dd3fec6739ff82d2f190d0",
    "worksheet_context.py": "92b7feda4ed02fb66bc27f5b8a5e7f7145390c3a4a32053d0df01d7188111f0f",
    "worksheet_calculation.py": "70bc62fbabca0348ddeaad0f209d65a0fc498b0424f9a0452ce70f21a92c8d1e",
    "pdf_policy.py": "dbe8e0c0ff37c9a9e2c981c7a77fccf85151d334750fdd8f6815d5ea0113bf6e",
    "pdf_security.py": "b46fb31d90eb67d2edaccd4b1909ce3ce63a22649a1c9e2ba0106899893ca7d8",
    "document_local.py": "938915ecbed3997000b3c9ad097aab3b0372d8820f2698e806ba454d3a137cca",
    "artifact_publication.py": "09e17b2982a990706e8ee2ee23d3c009b1d2753261c5da2cf76927529122360d",
    "pcast_cpu.json": "e4bf8fac1ccdbc49cb689e34fe70fb0237a04d388adbb5c2ba3505b6a6b6b386",
    "regional_hosts.json": "a3735922ea848c571d03288cd015ae0376e355ade140b5d447c504e69e4ae5c1",
    "japp.java": "970b80c7f1e03ee37946ce281c4a6e9cf6723df190348cef8b383bc36d5899ad"
}
WORKER_SHA="41cd01ea340b4e0f0104122906a1651dc83e097ce13548da8267c238fb10e051"
PLAN="e67eafa0ca1427b1b5cc37128858373a927589ddfa3d914dbfea2c07aab5a75c"
HEAD=["Region","Initial","Stock","Delta","Generation"]
TAG="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
STALE={"worksheet edit requires current XLSX/XLSM fingerprint",
       "stale document fingerprint; no write applied","document changed during read",
       "document changed before commit"}
LINKED="atomic replacement would split hard links; original remains unchanged"


def check(ok,why="invariant"):
    if not ok:
        raise ValueError(why)


def digest(b):
    return sha256(b).hexdigest()


def compact(x):
    return json.dumps(x,separators=(",",":"),allow_nan=False).encode("ascii")


def unpack():
    def unique(items):
        check(len(items)==len(dict(items)),"duplicate member")
        return dict(items)
    raw=sys.stdin.buffer.read(180001)
    check(len(raw)<=180000,"packet")
    d=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    check(type(d) is dict and set(d)==set(PINS),"member set")
    for k,v in d.items():
        check(type(v) is str and digest(v.encode("utf-8"))==PINS[k],"wrong member "+k)
    # Same inter-source LF ordering as documents::WORKER in src/mcp/runtime/documents.rs.
    s="\n".join(d[k] for k in list(PINS)[:7])
    check(digest(s.encode("utf-8"))==WORKER_SHA,"worker bytes")
    check(not os.environ.get("HEPTA_HIA_ARTIFACT_PUBLICATION_MANIFEST"),"separate clean test interpreter required")
    publisher=types.ModuleType("artifact_publication")
    exec(compile(d["artifact_publication.py"],"artifact_publication.py","exec"),publisher.__dict__)
    return s,publisher,d


def read_sheet(blob,height,width):
    # No openpyxl, lxml, Swing or worker metadata as the comparison oracle.
    xml=ET.fromstring(blob)
    rows=xml.find(TAG+"sheetData")
    check(len(rows)==height and xml.find(".//"+TAG+"f") is None,"shape/formula")
    out=[]
    for i,row in enumerate(rows,1):
        check(row.get("r")==str(i) and len(row)==width,"XML rows")
        line=[]
        for j,c in enumerate(row):
            check(c.tag==TAG+"c" and c.get("r")==chr(65+j)+str(i),"XML placement")
            if c.get("t")=="inlineStr":
                line.append(c.find(TAG+"is/"+TAG+"t").text)
            else:
                check(c.get("t","n")=="n","XML kind")
                line.append(int(c.find(TAG+"v").text))
        out.append(line)
    return out


def inspect(blob,binding):
    with ZipFile(BytesIO(blob)) as z:
        check(len(set(z.namelist()))==len(z.namelist()) and z.testzip() is None,"ZIP")
        sheets=ET.fromstring(z.read("xl/workbook.xml")).find(TAG+"sheets")
        check([x.get("name") for x in sheets]==["Inventory","Binding"],"sheet list")
        check(read_sheet(z.read("xl/worksheets/sheet2.xml"),len(binding),2)==binding,"fixed content")
        rows=read_sheet(z.read("xl/worksheets/sheet1.xml"),7,5)
        check(rows[0]==HEAD,"heading")
        untouched={p:digest(z.read(p)) for p in z.namelist()
                   if p not in ("xl/worksheets/sheet1.xml","xl/workbook.xml")}
    return rows[1:],untouched


def exchange(rows):
    return ";".join(",".join(map(str,r)) for r in rows)


def expect(msg,phase,stats):
    tag,data,*nums=msg.split(" ")
    check(tag==phase and [int(x) for x in nums]==stats,"Swing edits")
    rows=[x.split(",") for x in data.split(";")]
    return [[r[0],*map(int,r[1:])] for r in rows]


def permitted(rows,plan,phase):
    return rows==[[k,x,y if phase==1 else x,y-x if phase==1 else 0,phase] for k,x,y in plan]


def audit(worker,publisher,inputs,root):
    env=dict(PATH=os.environ["PATH"],HOME=str(root),TMPDIR=str(root),LC_ALL="C.UTF-8",
             OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
    ledger=root/"office"
    ledger.mkdir(mode=0o700)
    source=json.loads(inputs["pcast_cpu.json"])
    records=json.loads(inputs["regional_hosts.json"])
    plan=source["clean"]["rows"]
    desk=records["desktop"]["reply"]
    phone=records["android"]["reply"]
    check(source["device_operations"]==0 and source["ledger"]["all_rows_restored"] and
          source["clean"]["status"]=="pass","input status")
    check(plan==desk["request"] and digest(compact(plan))==desk["plan"]==phone["plan"]==PLAN,"input")
    binding=[["Mode","Local replay"],["Receipt",PINS["pcast_cpu.json"]],["Plan",PLAN]]
    initial=[[k,x,x,0,0] for k,x,_ in plan]
    source_path=ledger/"seed.xlsx"
    sealed=ledger/"published.xlsx"
    draft=ledger/"working.xlsx"
    staged=ledger/"checked.xlsx"
    shared=ledger/"result.xlsx"

    def call(path,op,**payload):
        check(path in (source_path,sealed,draft) and op in ("write","read","worksheet_edit"),"closed operations")
        q=dict(op=op,roots=[str(ledger)],path=str(path),**payload)
        out=run([sys.executable,"-IB","-c",worker],cwd=root,env=env,input=compact(q),
                stdout=PIPE,stderr=PIPE,timeout=90)
        if out.returncode==1:
            detail=out.stderr.decode("utf-8","replace").strip().splitlines()[-1]
            if detail.startswith("ValueError: ") and detail[12:] in STALE|{LINKED}:
                return detail[12:]
        if out.returncode:
            raise RuntimeError(op+" failed: "+out.stderr.decode("utf-8","replace")[-240:].replace(str(root),"<scratch>"))
        result=json.loads(out.stdout)
        check(len(result)==1 and result[0]["type"]=="text","worker response")
        obj=json.loads(result[0]["text"])
        check(obj["path"]==str(path),"path")
        return obj

    def opened(path,phase):
        payload=path.read_bytes()
        rows,other=inspect(payload,binding)
        check(permitted(rows,plan,phase),"independent rows")
        sha=digest(payload)
        data=call(path,"read",expected_sha256=sha,sheet="Inventory",range="A2:E7")
        check(data["rows"]==rows and data["sha256"]==sha,"independent read")
        state=digest(compact([r[:4] for r in rows]))
        check(state==phone["digests"][phase],"archived four-column state")
        return payload,rows,other

    def edit(path,last,rows):
        return call(path,"worksheet_edit",expected_sha256=last,sheet="Inventory",range="C2:E7",
                    values=[r[2:] for r in rows])

    def edited(result,payload):
        check(type(result) is dict and result["atomic_replace"] and result["sha256"]==digest(payload)
              and result["range"]=="C2:E7" and result["sheet"]=="Inventory"
              and set(result["changed_parts"])=={"xl/workbook.xml","xl/worksheets/sheet1.xml"}
              and not result["formulas_recalculated"],"range effect")

    def commit(snapshot,desired):
        current,_=inspect(snapshot,binding)
        if not permitted(current,plan,0) or not permitted(desired,plan,1):
            return "phase"
        return edit(draft,digest(snapshot),desired)

    made=call(source_path,"write",expected_sha256="absent",format="xlsx",
              content={"Inventory":[HEAD,*initial],"Binding":binding})
    seed,_,untouched=opened(source_path,0)
    first=digest(seed)
    check(made["sha256"]==first and made["atomic_replace"],"seed")
    seed_receipt=publisher.publish_verified(source_path,sealed,seed)
    check(seed_receipt==publisher.verify_published(source_path,sealed,seed)
          and seed_receipt["sha256"]==first and source_path.samefile(sealed),"publication")
    check(source_path.stat().st_nlink==2,"link count")
    # A new local draft preserves the original publication. No frozen inode is written.
    with draft.open("xb") as f:
        f.write(sealed.read_bytes())
        f.flush()
        os.fsync(f.fileno())
    draft.chmod(0o600)
    check(not source_path.samefile(draft) and draft.stat().st_nlink==1,"independent draft")
    check(not publisher.withdraw_own_link(source_path,draft),"unowned withdrawal")
    try:
        publisher.verify_published(source_path,draft,seed)
    except publisher.PublicationRejected as ex:
        check("E_PUBLISH_IDENTITY" in str(ex),"identity refusal")
    else:
        raise ValueError("separate inode accepted")
    payload,fresh,other=opened(draft,0)
    check(payload==seed and other==untouched,"copy")
    jvm=["-XX:-UsePerfData","-Djava.awt.headless=true","-Djava.io.tmpdir="+str(root),"-Duser.home="+str(root)]
    java=root/"japp.java"
    java.write_text(inputs["japp.java"],encoding="utf-8")
    run(["javac",*["-J"+x for x in jvm],"-proc:none","-classpath",str(root),"-encoding","UTF-8",
         "-d",str(root),str(java)],cwd=root,env=env,stdin=DEVNULL,timeout=60,check=True)
    with Popen(["java",*jvm,"-cp",str(root),"JApp"],cwd=root,env=env,stdin=PIPE,stdout=PIPE) as p:
        try:
            def send(line):
                p.stdin.write(line.encode("ascii")+b"\n")
                p.stdin.flush()
                check(select.select([p.stdout],[],[],30)[0],"editor response")
                return p.stdout.readline().decode("ascii").rstrip("\n")
            saved=expect(send(compact(plan).decode("ascii")+"\n"+exchange(fresh)),"saved",[18,18,6])
            check(permitted(saved,plan,1),"proposal")
            check(edit(sealed,first,saved)==LINKED,"hardlink policy")
            check(publisher.verify_published(source_path,sealed,seed)==seed_receipt,"frozen unchanged")
            # Two submissions of the identical approved local edit. No new targets.
            gate=threading.Barrier(2)
            def duplicate():
                gate.wait(timeout=10)
                return commit(payload,saved)
            with ThreadPoolExecutor(max_workers=2) as pool:
                attempts=[pool.submit(duplicate) for _ in range(2)]
                responses=[r.result() for r in attempts]
            ok=[x for x in responses if type(x) is dict]
            refused=[x for x in responses if type(x) is str]
            check(len(ok)==len(refused)==1 and refused[0] in STALE,"single durable winner")
            # Reopen using the actual file, not the winner's returned rows.
            payload,readback,other=opened(draft,1)
            edited(ok[0],payload)
            check(other==untouched and readback==saved,"saved")
            second=digest(payload)
            # The posted artifact contains the actual readback, with no link to the editable inode.
            with staged.open("xb") as copy:
                copy.write(payload)
                copy.flush()
                os.fsync(copy.fileno())
            try:
                publisher.publish_verified(staged,shared,seed)
            except publisher.PublicationRejected as ex:
                check("E_PUBLISH_BYTES" in str(ex) and not shared.exists(),"wrong publication bytes")
            else:
                raise ValueError("wrong result published")
            receipt=publisher.publish_verified(staged,shared,payload)
            check(receipt["sha256"]==second and not shared.samefile(draft),"edited publication")
            verified=inspect(shared.read_bytes(),binding)[0]
            check(verified==readback,"published data")
            wrong=json.loads(compact(verified))
            wrong[2][2:4],wrong[3][2:4]=wrong[3][2:4],wrong[2][2:4]
            check(wrong!=readback and sum(r[2] for r in wrong)==860,"wrong row control")
            check(send("confirm "+exchange(wrong))=="hold" and draft.read_bytes()==payload,"wrong readback")
            restored=expect(send("confirm "+exchange(verified)),"restored",[24,42,6])
            check(permitted(restored,plan,2),"undo proposal")
            undo=edit(draft,second,restored)
            final,terminal,other=opened(draft,2)
            edited(undo,final)
            check(other==untouched and terminal==restored and [r[:4] for r in terminal]==[r[:4] for r in fresh],
                  "restore")
            check(commit(final,saved)=="phase" and len({first,second,digest(final)})==3,"terminal state")
            check(receipt==publisher.verify_published(staged,shared,payload),"unchanged in-flight artifact")
            check(publisher.withdraw_own_link(staged,shared) and not shared.exists()
                  and not publisher.withdraw_own_link(staged,shared),"withdraw result")
            check(edit(draft,first,saved) in STALE and edit(draft,second,restored) in STALE,"stale writes")
            check(draft.read_bytes()==final and stat.S_IMODE(draft.stat().st_mode)==0o600,"stable file")
            check(send("close "+exchange(terminal))=="closed" and p.wait(timeout=20)==0,"final observation")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    publisher.verify_published(source_path,sealed,seed)
    check(publisher.withdraw_own_link(source_path,sealed) and not sealed.exists() and
          not publisher.withdraw_own_link(source_path,sealed) and source_path.read_bytes()==seed,"withdraw")
    return dict(schema="japp.v1",source=PINS["pcast_cpu.json"],plan=PLAN,worker=WORKER_SHA,
                versions={n:version(n) for n in ("openpyxl","lxml")},
                digest_states=[digest(compact([r[:4] for r in rows])) for rows in (fresh,readback,terminal)],
                totals=[sum(r[2] for r in x) for x in (fresh,readback,terminal)],
                generations=[0,1,2],swing=dict(editor_commits=24,events=42,rows_reordered=6,batch_undo=1),
                workbook=dict(archive_sha256=[first,second,digest(final)],worker_xml_reads=4,unchanged_parts=len(untouched),atomic_edit_winner=1,
                              duplicate=refused[0],stale_retries=2,wrong_readback="hold",terminal=True),
                hepta=dict(actual_result=receipt,original_preserved=True,linked_edit="refused",equal_bytes_distinct_inode="refused",
                           withdrawn=True),device_calls=0,rust_service=False,external_grant=False)


if __name__=="__main__":
    check(sys.flags.isolated and sys.dont_write_bytecode,"python3 -IB japp.py")
    with TemporaryDirectory(prefix="japp-") as work:
        root=Path(work).resolve()
        result=audit(*unpack(),root)
    check(not root.exists(),"cleanup")
    print(json.dumps(dict(result,removed=True),sort_keys=True))
