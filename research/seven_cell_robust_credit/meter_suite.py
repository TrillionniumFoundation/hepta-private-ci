"""Construct the metered experiment beside the historical indexed suite."""
import json
from pathlib import Path
import re
import sys

from indexed_suite import PINS,check,sha,write

EXTRA = {
    "fremont_setup.py": "f28249acb9f6a6e10c128d5aa6014169e832b7b01fc0803145614bc673de83bd",
    "fremont_timing_report.py": "c96cd66ab13fd968b76ffda9b9eba22910c3251159bcd2a3b17680675925beda",
    "indexed_build.json": "33617b56ca5ba8ce7e2a89b39811c5b40f9c7ad0a9706526bdae34f21a662c85",
    "indexed_suite.py": "18759f6d409d4a61f79be46ae78ed903cff883d69f1f1f6aa8b667d35b33b019",
    "meter_peer.py": "924f8ec02d4e61b3a89941b51685a24bf855e742582a716a250f98733077842f",
    "meter_reader.py": "fc03f25973e1ef83429ebf1df612b0a71eeb6683c648b72ce843a108c34a20ce",
    "peer_controller.py": "4ed5b3cdb5e6e1266334269cfe7c3349a8d4bb41fd33bf87306af3a3f0730c84",
    "peer_fremont.py": "f64999fee58830c40e7cad8b50edabc0c5a67702e50331b07e993519fc1d47a9",
    "settle_chain.py": "92a8d61ea9e4e5687bf3d3f0fb1403727da62d804c1fae6a43891cd665fecfae",
    "settle_chain_socket.py": "46cc3c3c524851b17fd497ee96cf6a7c13b4870d5efbca56a26152d335515a1f",
    "settle_group.py": "04c2abb287e42048b3be95cb7f4924d4aa65e9b15d22a96d076640738cb3468b",
    "settle_journal.py": "0b685f0521f140347694d17bb46b9c75e1452c4bb427721caea92c27c424702f",
    "settle_observed.py": "698d8ca3a739d0c2dc4f85155a504a1ddd3f84178f8fdeb3b18b88bf819a8671",
    "settle_observed_build.json": "489d68d03cd3fdac0cec5982549e49225d52d9338c3dfb35b44fa4de48403f71",
    "settle_split.py": "8956792302eef9dfb3e858dae2aad0c2f3deb79ba271fc94c270fc2d55e97105",
    "settle_timing.py": "c8b40ff9ba349154e1cb3b623317e54331a3e3875a9dd40022679d9db519356f"
}
LOCK = "7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a"
PEER = EXTRA["meter_peer.py"]
FILES = ("meter_reader.py","meter_peer.py","settle_group.py","settle_journal.py",
         "settle_chain.py","settle_chain_socket.py","settle_split.py","settle_observed.py",
         "peer_fremont.py","fremont_setup.py","meter_build.json")


def render(here):
    files = {}
    for k,digest in {**PINS,**EXTRA}.items():
        p = here/k
        check(not p.is_symlink() and p.is_file())
        raw = p.read_bytes()
        check(sha(raw)==digest)
        files[k] = raw.decode()
    return files


def controller(files,binary):
    check(re.fullmatch("learning_runtime-[0-9a-f]{16}",binary))
    text = files["peer_controller.py"]
    for old,new,n in (
        (PINS["peer_fremont.py"],PEER,1),
        ("peer_fremont","meter_peer",3),
        ('base/"selectorRemote1"','base/"meterTrial1"',1),
        ('base/("candidate" if role=="AC" else "repo")/"research"/"seven_cell_robust_credit"',
         'base/"meterHarness"',1),
        ('base/"metroSupport"/"debug"/"codex"','base/"sevenMeterPinned"/"debug"/"codex"',1),
        ('base/"metroSupport"/"ngram1.verified"/"learning_runtime-043126f0c137eb47"',
         'base/"sevenMeterPinned"/"signedcheck"/"deps"/"'+binary+'"',1)):
        check(text.count(old)==n)
        text = text.replace(old,new)
    compile(text,"meter_controller.py","exec")
    return text


def patch(files,pin):
    check(re.fullmatch("[0-9a-f]{64}",pin))
    def replace(name,old,new,n=1):
        check(files[name+".py"].count(old)==n)
        files[name+".py"] = files[name+".py"].replace(old,new)
    replace("settle_observed_check","    if probe is None:",'''    if probe=="metered":
        raw = (HERE/"meter_build.json").read_bytes()
        check(digest(raw)=="'''+pin+'''")
        meta = json.loads(raw)
        check(canonical(meta["cli"]) and canonical(meta["change"]["sha"]))
        return meta["change"]["sha"]
    if probe is None:''')
    replace("fremont_series",'(None,"reference","selector")','(None,"reference","selector","metered")')
    replace("fremont_evidence",'("reference","selector")','("reference","selector","metered")')
    replace("fremont_evidence",'        return wire([role,mode,build,',
            '        if build=="metered":\n            names += '+repr(FILES)+'\n        return wire([role,mode,build,')
    replace("peer_report",PINS["peer_fremont.py"],PEER)
    replace("peer_report",'"peer_fremont.py"','"meter_peer.py"')
    replace("peer_report",'build="selector"','build="metered"',2)
    replace("peer_report",'f"peer_{role}_early.json"','f"meter_{role}_early.json"')
    replace("peer_report",'f"peer_{role}_late.json"','f"meter_{role}_late.json"')
    replace("peer_report",'"peer_relay.json"','"meter_relay.json"')
    for name in files:
        if name.endswith(".py"):
            compile(files[name],name,"exec")


def install(here,dest,build):
    files = render(here)
    raw = (here/"meter_build.json").read_bytes()
    check(sha(raw)==build)
    book = json.loads(raw)
    indexed = json.loads(files["indexed_build.json"])
    observed = json.loads(files["settle_observed_build.json"])
    check(book["source"]=={**indexed["source"],**observed["source"]} and book["lock"]==LOCK)
    check(book["change"]["profile"]==indexed["change"]["profile"] and book["frozen"])
    action = controller(files,book["change"]["binary"])
    patch(files,build)
    files["meter_controller.py"] = action
    dest.mkdir(mode=0o700)
    for p in here.iterdir():
        if p.suffix in (".py",".json",".hepta") and p.name not in files and p.is_file() and not p.is_symlink():
            write(dest/p.name,p.read_bytes())
    for name,text in files.items():
        write(dest/name,text.encode())
    return dict(peer=PEER,build=build,controller=sha(action.encode()),
                code={k:sha(v.encode()) for k,v in sorted(files.items())})


if __name__=="__main__":
    root = Path(__file__).resolve().parent
    if sys.argv[1:]==["check"]:
        files = render(root)
        script = controller(files,json.loads(files["indexed_build.json"])["change"]["binary"])
        patch(files,EXTRA["indexed_build.json"])
        print(sha(script.encode()),PEER)
    else:
        print(json.dumps(install(root,Path(sys.argv[1]),sys.argv[2]),indent=2,sort_keys=True))
