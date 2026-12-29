"""Immutable original archive admission and bounded retained-value readback I/O."""
import array,hashlib,json,math,os,pathlib,struct,sys,time,zipfile
EXPECTED_ARCHIVE_SHA="54c76c5e3281db5b28e55901f91ad87737c58bb1df18cabfa810e272f118d8fc"
EXPECTED_ARCHIVE_BYTES=17271878
EXPECTED_SOURCE_SHA="cc23dda8858cf16e2ab7d1179b49d824d366c19bcd09fea3a6716c9c68167047"
EXPECTED_COMMIT="1449b6fe1fe9b5497fbf9b1e7d96af7dad158486"
EXPECTED_RESULT_SHA="09b5568a25609d8510a57d9333d54de7ed651a749da151bc0550fc908b3a32c0"
NAMES=("encoder","drift","sigma","reward","head","policy")
KINDS=("ndu","external")
GRIDS=(16,32,64,128)
THETA=(.25,-.35,.2,.15,-.2,.3)
STEPS=(2e-5,1e-5)
WORK={"forward_calls":56,"tangent_calls":8,"adjoint_calls":20,"reference_calls":11,
      "coefficient_evaluations":56,"stencil_cells":397824,"tangent_cells":1797120,
      "adjoint_cells":324096,"terminal_points":2016,"readout_points":2016,"math_calls":40096}
def sha(data):return hashlib.sha256(data).hexdigest()
def require(ok,message):
    if not ok:raise AssertionError(message)
def strict_json(data):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    return json.loads(data,object_pairs_hook=pairs,
                      parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def bits(x):return struct.pack("<d",float(x))
def same(x,y,label):
    require(math.isfinite(x) and math.isfinite(y),label+": nonfinite")
    require(bits(x)==bits(y),label+": retained F64 words differ; actual="+float(x).hex()+" expected="+float(y).hex())
def err(x,y):return abs(x-y)/max(1.0,abs(x),abs(y))
def bound(x,y,tolerance,label):
    e=err(x,y);require(math.isfinite(e) and e<=tolerance,label);return e
def vec_same(a,b,label):
    require(len(a)==len(b),label+": shape")
    for x,y in zip(a,b):same(x,y,label)
def scalar_tree(value):
    if isinstance(value,float):require(math.isfinite(value),"nonfinite JSON float")
    elif isinstance(value,dict):
        for v in value.values():scalar_tree(v)
    elif isinstance(value,list):
        for v in value:scalar_tree(v)
class Report:
    def __init__(self,root,seconds=50):
        self.root=pathlib.Path(root);self.root.mkdir(parents=True,exist_ok=False)
        self.deadline=time.monotonic()+seconds;self.sequence=0;self.bytes=0
        self.journal=(self.root/"journal.jsonl").open("xb",buffering=0)
    def check(self):
        if time.monotonic()>=self.deadline:raise TimeoutError("reader cooperative deadline")
    def _write(self,handle,data):
        offset=0
        while offset<len(data):
            n=handle.write(memoryview(data)[offset:])
            if isinstance(n,bool) or not isinstance(n,int) or n<=0 or n>len(data)-offset:
                raise OSError("reader write has no valid progress")
            offset+=n;self.bytes+=n
        os.fsync(handle.fileno())
    def event(self,event,**fields):
        self.check();data=(json.dumps({"sequence":self.sequence,"event":event,**fields},
             sort_keys=True,allow_nan=False)+"\n").encode()
        require(self.bytes+len(data)<=2*1024*1024,"reader report byte cap")
        self._write(self.journal,data);self.sequence+=1
    def json(self,name,obj):
        data=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        require("/" not in name and self.bytes+len(data)<=2*1024*1024,"reader output cap/path")
        path=self.root/name
        with path.open("xb",buffering=0) as f:self._write(f,data)
        require(path.read_bytes()==data,"reader report readback")
    def close(self):
        if not self.journal.closed:os.fsync(self.journal.fileno());self.journal.close()
class Original:
    def __init__(self,archive,original_root,report):
        self.report=report;self.root=pathlib.Path(original_root)
        path=pathlib.Path(archive);raw=path.read_bytes()
        report.event("archive_identity_attempt",path=str(path),bytes=len(raw),sha256=sha(raw))
        require(len(raw)==EXPECTED_ARCHIVE_BYTES and sha(raw)==EXPECTED_ARCHIVE_SHA,
                "frozen original archive identity")
        self.data={};seen=set()
        with zipfile.ZipFile(path) as z:
            infos=z.infolist()
            require(len(infos)==723 and sum(x.file_size for x in infos)<=128*1024*1024,
                    "original archive entry/byte contract")
            for info in infos:
                report.check();name=info.filename;p=pathlib.PurePosixPath(name)
                require(name not in seen and not p.is_absolute() and ".." not in p.parts and
                        not info.is_dir(),"original archive path/duplicate")
                seen.add(name)
                data=z.read(info)  # ZipFile verifies CRC for each complete member.
                actual=self.root.joinpath(*p.parts)
                require(not actual.is_symlink() and actual.is_file(),"original regular file")
                require(actual.read_bytes()==data,"archive/local byte identity: "+name)
                self.data[name]=data
        manifest=self.json("FILE_MANIFEST.json")
        rows=manifest["files"];require(len(rows)==722,"outer payload count")
        require(len({r["path"] for r in rows})==722,"duplicate payload manifest")
        require(set(self.data)=={r["path"] for r in rows}|{"FILE_MANIFEST.json"},
                "complete original manifest closure")
        for row in rows:
            data=self.data[row["path"]]
            require(len(data)==row["bytes"] and sha(data)==row["sha256"],"payload SHA/bytes")
        require(manifest["payload_count"]==722 and
                manifest["total_payload_bytes"]==sum(r["bytes"] for r in rows),"payload totals")
        source=self.data["source/SOURCE_MANIFEST.json"]
        require(sha(source)==EXPECTED_SOURCE_SHA,"scientific source manifest")
        sm=strict_json(source);members=sm["members"]
        require(len(members)==16 and {n for n in self.data if n.startswith("source/")}==
                {"source/"+r["path"] for r in members}|{"source/SOURCE_MANIFEST.json"},
                "scientific source set")
        for row in members:
            data=self.data["source/"+row["path"]]
            require(len(data)==row["bytes"] and sha(data)==row["sha256"],"scientific source member")
        require(sha(self.data["science/data/RESULT.json"])==EXPECTED_RESULT_SHA,"result identity")
        self.result=self.json("science/data/RESULT.json")
        env=self.json("science/ADMISSION.json")["environment"]
        require(env["source_manifest_sha256"]==EXPECTED_SOURCE_SHA and
                env["published_commit"]==EXPECTED_COMMIT,"original scientific admission")
        require(env["cpu_limit"]==[100,105] and env["address_space_limit"]==[805306368]*2 and
                env["file_size_limit"]==[67108864]*2,"original actual limits")
        require(env["python_version"]==sys.version and
                env["python_sha256"]==sha(pathlib.Path(sys.executable).resolve().read_bytes()),
                "reader same actual Python executable/version")
        execution=self.json("EXECUTION.json")
        require(execution["exit_code"]==0 and execution["termination_confirmed"] and
                execution["child_launch_attempts"]==execution["child_launches"]==1 and
                execution["automatic_retries"]==0 and not execution["timed_out"],"first execution")
        report.event("all_original_bytes_verified",payloads=722,entries=723,
             payload_bytes=manifest["total_payload_bytes"],source_members=16,
             archive_sha256=EXPECTED_ARCHIVE_SHA,result_sha256=EXPECTED_RESULT_SHA)
    def json(self,name):
        value=strict_json(self.data[name]);scalar_tree(value);return value
    def j(self,name):return self.json("science/data/"+name)
    def f64(self,name,count):
        data=self.data["science/data/"+name]
        require(len(data)==8*count,"F64 byte/shape: "+name)
        values=array.array("d");values.frombytes(data)
        if sys.byteorder!="little":values.byteswap()
        require(all(math.isfinite(x) for x in values),"F64 nonfinite: "+name)
        return values
