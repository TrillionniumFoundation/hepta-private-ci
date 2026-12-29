"""Build a distinct, offline scheduling experiment from pinned public artifacts."""
import ast
from base64 import b64decode,b64encode
from hashlib import sha256
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import component

HERE = Path(__file__).resolve().parent
PATH = HERE.parent/"perfpath_20261229"
OLD = "2dc22900727997967d89dcae010c09b70a6dfd0b"
PUBLIC = "ab87d5f02570dba8c1ce3901ff7e3648a93699dc"
PARENT = "1abe578fc9428aab0b28aeb5b3f8f163da712bcdd27b41c97224a6d208cdf313"
PINS = {
    "assemble.py":"27336e51a5c3e30fc6e016b4f388d0bb5e4dfe0a4d9fdf2d0945a47bf08abdb1",
    "build.py":"da807d8f893b4500ec03c130012ba090bc5abe7872f33331d70084321c4c850f",
    "seal.py":"3997c2ce910f0f6c63f4723d3cb194734f32d97508e08b6fb86bd78ba2c75071",
    "diagnostic.py":"5e295fb77338c3b92c265b5a2971cea2e1d3ebbe586bb6981531ff3f65c879a5",
}
OUTSIDE = {
    "docs/modules/MODULES.json":"be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5",
    "apps/hepta-ui-shared/chat_transport.rs":"c878e1ec581247f92c5c5db2c6ff1f4bb537b83153ed1b2dda52ca249bc282d5",
}
OWNER = "hepta-agentd/src/objective_published_commit_tests.rs"
SAMPLE = "hepta-agentd/src/objective_published_sample_tests.rs"
RUNTIME = "HEPTA_OWNER_SCHEDULER"


def check(test, msg):
    if not test:
        raise ValueError(msg)


def sha(data):
    return sha256(data).hexdigest()


def change(text,a,b):
    check(text.count(a)==1,"source drift "+a[:30])
    return text.replace(a,b)


def source_pair(owner,sample):
    task = '''        tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .enable_all()
            .build()
            .unwrap()
            .block_on(scored_sample_owner());'''
    new = '''        let mode = std::env::var("HEPTA_OWNER_SCHEDULER")
            .unwrap_or_else(|error| match error {
                std::env::VarError::NotPresent => "two".to_owned(),
                _ => panic!("invalid runtime flag"),
            });
        if std::env::var_os("HEPTA_OWNER_SCHEDULER").is_some() {
            assert!(std::env::var_os("HEPTA_REG130_RX").is_some());
            for flag in ["BLANKS", "PAIR", "TICKS"] {
                assert_eq!(std::env::var(format!("HEPTA_PUBLISHED_TEST_{flag}")).unwrap(), "1");
            }
            assert!(std::env::var_os("HEPTA_PUBLISHED_TEST_SAMPLE").is_some());
            println!("EXECUTOR {mode}");
        }
        owner_runtime(&mode).block_on(scored_sample_owner());'''
    owner = change(owner,task,new)
    entry = "async fn scored_sample_owner() {"
    owner = change(owner,entry,component.RUNTIME+"\n"+entry)
    line = '    let line = std::fs::read_to_string("/proc/self/stat").expect("test process accounting");'
    sample = change(sample,line,'    #[cfg(target_os = "linux")]\n    let cpu = runtime_ns();\n'+line)
    mark = '    println!("ACCOUNT {stage} {u} {s} {child_u} {child_s}");'
    sample = change(sample,mark,mark+'''
    #[cfg(target_os = "linux")]
    println!("CPUPOINT {stage} {cpu}");''')
    sample = sample.rstrip()+"\n\n"+component.NANO
    return owner.encode(),sample.encode()


def adapt(protocol, trial, owner_sha, sample_sha):
    def edit(name,old,new):
        protocol[name] = change(protocol[name],old,new)
    edit("peer130.py","prepare(self.mode, self.program, usage)",'prepare("T", self.program, usage)')
    edit("peer130.py","            self.post = meter.snapshot()",'''            self.post = meter.snapshot()
            os.environ["HEPTA_OWNER_SCHEDULER"] = {"R":"two","T":"current"}[self.mode]
            self.stack.callback(os.environ.pop,"HEPTA_OWNER_SCHEDULER")''')
    edit("peer130.py","for k in (TX, RX)",'for k in (TX, RX, "HEPTA_OWNER_SCHEDULER")')
    edit("review130.py","import meter\n","import meter\nimport nanos\n")
    edit("review130.py",'inspect_transport(mode, charge["template"]','inspect_transport("T", charge["template"]')
    edit("review130.py",'meter.verify(charge["process"], lanes, mode,','meter.verify(charge["process"], lanes, "T",')
    edit("review130.py",'    return dict(arm=mode, label=', '''    clock = nanos.summarize(mode, logs, STAGES, charge["process"], accounting["collected_lane_us"],
                            charge["template"]["nonce"])
    return dict(runtime=clock, arm=mode, label=''')
    # Do not allow the previous REG130 audit or original remote relay to launch
    # or report a timing gate for this separate, local-only experiment.
    protocol["review130.py"] = protocol["review130.py"].split("\ndef summarize(rows):")[0]
    protocol["controller130.py"] = protocol["controller130.py"].split("\ndef launch(")[0]
    r = protocol["relay130.py"]
    protocol["relay130.py"] = r.split("def route(")[0]+'''def route(cfg,role):
    raise RuntimeError("only the local diagnostic driver may select services")


def receive('''+r.split("def receive(",1)[1]
    edit("prepare130.py","0b0128e56b3ef8fa755382d8f5dfee0671031662b67bae96b4f2202342598396",owner_sha)
    edit("prepare130.py",'    check(git("diff", "--name-only", PINS["base_tree"], revision).splitlines()',
         f'''    sampled = "codex-rs/{SAMPLE}"
    check(revision == "{trial}" and sha(tree / sampled) == "{sample_sha}","clock overlay")
    check(git("diff", "--name-only", PINS["base_tree"], revision).splitlines()''')
    edit("prepare130.py","[HELPER, changed]","[HELPER, changed, sampled]")
    protocol["nanos.py"] = (HERE/"nanos.py").read_text()
    for name,text in protocol.items():
        compile(text,name,"exec")


def read_table(root,table,work):
    if table:
        return table
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL="/dev/null",GIT_CONFIG_NOSYSTEM="1",GIT_NO_LAZY_FETCH="1",
               GIT_ALLOW_PROTOCOL="file", GIT_OPTIONAL_LOCKS="0")
    b = subprocess.check_output(["git","-C",root,"ls-tree","-rz","--full-tree",PUBLIC],env=env)
    rows = []
    for x in b.decode().rstrip("\0").split("\0"):
        desc,name = x.split("\t",1)
        mode,kind,oid = desc.split()
        check(kind=="blob","tree")
        rows.append(f"{name}\t{mode}\t{oid}\t0\n")
    p = work/"tree.tsv"
    p.write_text("".join(rows))
    return p


def build(archive,root,dst,drivers=PATH,table=None):
    check(sha(archive.read_bytes())==PARENT,"prior restore")
    for name,pin in PINS.items():
        check(sha((drivers/name).read_bytes())==pin,"driver "+name)
    sys.path.insert(0,str(drivers))
    from assemble import inventory,tree,git
    with TemporaryDirectory() as box:
        inv = inventory(read_table(root,table,Path(box)))
    check(tree(inv)==PUBLIC,"public tree")
    original = archive.read_text()
    [payload] = [node.value.value for node in ast.parse(original).body if isinstance(node,ast.Assign)
                 and node.targets[0].id=="PAYLOAD"]
    bundle = json.loads(lzma.decompress(b64decode(payload,validate=True)))
    patch = {p:b64decode(v,validate=True) for p,v in bundle["patch"].items()}
    def put(files):
        for p,value in files.items():
            check(inv[p][0]=="100644","mode")
            inv[p] = ("100644",git("blob",value))
    put(patch)
    check(tree(inv)==OLD and len(patch)==2,"previous tree")
    sample = (root/"codex-rs"/SAMPLE).read_bytes()
    check(git("blob",sample)==inv[SAMPLE][1],"account source")
    old_owner = patch[OWNER].decode()
    patch[OWNER],patch[SAMPLE] = source_pair(old_owner,sample.decode())
    put(patch)
    trial = tree(inv)
    check(trial not in (OLD,PUBLIC),"no revision")
    enc = lambda x:b64encode(x).decode()
    bundle["patch"] = {p:enc(value) for p,value in patch.items()}
    more = bundle["extra"]
    protocol = {key[9:]:b64decode(value[1],validate=True).decode() for key,value in more.items()
                if key.startswith("protocol/") and key.endswith(".py")}
    adapt(protocol,trial,sha(patch[OWNER]),sha(patch[SAMPLE]))
    for name,text in protocol.items():
        more["protocol/"+name]=[0o600,enc(text.encode())]
    for name,pin in OUTSIDE.items():
        value = (root/name).read_bytes()
        check(sha(value)==pin,"supplement "+name)
        more[name] = [0o600,enc(value)]
    newer = change(original,OLD,trial)
    newer = change(newer,"len(patch) == 2","len(patch) == 3")
    newer = change(newer,'"protocol"), "extra")','"protocol") or p in '+repr(tuple(OUTSIDE))+', "extra")')
    blob = enc(lzma.compress(json.dumps(bundle,sort_keys=True,separators=(",",":")).encode()))
    newer = change(newer,payload,blob)
    diag = change((drivers/"diagnostic.py").read_text(),OLD,trial)
    diag = change(diag,'    binary = load(root, pin)','''    require(op=="local" and not args, "runtime experiment is local only")
    binary = load(root, pin)''')
    diag = change(diag,'    emit(folder / (name+".checked"), obj)','''    prior = [json.loads((folder/(label(kind,i)+".checked")).read_bytes())
             for i in range(slot)]
    templates = [r["runtime"]["template_id"] for r in [*prior,obj]]
    require(len(set(templates)) == slot+1, "template reuse")
    emit(folder / (name+".checked"), obj)''')
    builder = change((drivers/"build.py").read_text(),OLD,trial)
    builder = change(builder,"EXPECTED = {","EXPECTED = {**"+repr(OUTSIDE)+",")
    output = {"restore.py":newer,"build.py":builder,"diagnostic.py":diag,
              "seal.py":(drivers/"seal.py").read_text()}
    for path,script in output.items():
        compile(script,path,"exec")
    dst.mkdir(mode=0o700)
    for name,script in output.items():
        with (dst/name).open("xb") as f:
            f.write(script.encode())
    return dict(previous=OLD,public=PUBLIC,trial=trial,
                rust={p:sha(v) for p,v in patch.items()}, extra=OUTSIDE,
                files={name:sha(script.encode()) for name,script in output.items()},
                restore_bytes=len(newer.encode()),
                scripts_sha=sha((json.dumps({k[9:]:sha(b64decode(v[1],validate=True))
                    for k,v in more.items() if k.startswith("protocol/")},
                    sort_keys=True,separators=(",",":"))+"\n").encode()),
                changed_rust_files=len(patch), qualification=False, agentd_measurements=0)


if __name__=="__main__":
    restore,public,out,*extra = [Path(x).resolve() for x in sys.argv[1:]]
    print(json.dumps(build(restore,public,out,*extra),indent=2,sort_keys=True))
