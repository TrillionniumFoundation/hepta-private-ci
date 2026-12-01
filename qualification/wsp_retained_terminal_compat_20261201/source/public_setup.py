"""Offline wheel and public capsule, sealed before any private numerical decode."""
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import platform
import stat
import sys
import sysconfig
import time
import zipfile
from qualification_io import checked, encoded, pin, Store

WHEEL = dict(bytes=16597430,sha256="11e06aa0af8c0f05104d56450d6093ee639e15f24ecf62d417329d06e522e017")
READER = dict(bytes=15024,sha256="1d1a3b0b1f702e2959483055e4a91ec4c52a401a2a59ceebb00a9d5afce364ec")
POLICY = dict(implementation="CPython",major=3,minor=13,soabi="cpython-313-x86_64-linux-gnu",
    machine="x86_64",byteorder="little",glibc_minimum=[2,28],free_threaded=False,
    numpy_version="2.3.5",round_to_nearest=True,gradual_underflow=True,
    dispatch="unchanged default automatic selection; record all before private arrays",
    affinity="minimum inherited allowed CPU, set once by owner",
    setup_cpu_seconds=15,setup_wall_seconds=20,
    wheel_members_max=2048,wheel_total_bytes_max=80<<20,
    wheel_member_bytes_max=32<<20,wheel_allocated_bytes_max=96<<20)

def create(path,raw):
    path=Path(path)
    with path.open("xb") as f:
        if f.write(raw)!=len(raw):raise OSError("short public asset write")
        f.flush();os.fsync(f.fileno())
    Store._sync(path.parent)
    if path.read_bytes()!=raw:raise ValueError("public asset whole-byte readback")
    return pin(raw)

def no_overrides():
    forbidden=[k for k in os.environ if k.startswith(("LD_","NPY_"))
        or k in ("PYTHONPATH","PYTHONSTARTUP","PYTHONHOME","PYTHONUSERBASE")]
    if forbidden:raise ValueError("no dynamic-linker/Python/NumPy dispatch overrides")
    if any(os.environ.get(k)!="1" for k in
        ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")):
        raise ValueError("four fixed native pool environments")

def platform_observe():
    return dict(python=sys.version,soabi=sysconfig.get_config_var("SOABI"),
        libc=os.confstr("CS_GNU_LIBC_VERSION"),cpu_affinity=sorted(os.sched_getaffinity(0)),
        policy=POLICY,isolated=bool(sys.flags.isolated),no_site=bool(sys.flags.no_site),
        dont_write_bytecode=bool(sys.dont_write_bytecode),
        implementation=platform.python_implementation(),major=sys.version_info.major,
        minor=sys.version_info.minor,free_threaded=bool(sysconfig.get_config_var("Py_GIL_DISABLED")),
        byteorder=sys.byteorder,machine=platform.machine())

def platform_gate(observed):
    no_overrides()
    if (not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
        or platform.python_implementation()!="CPython" or sys.version_info[:2]!=(3,13)
        or sysconfig.get_config_var("SOABI")!="cpython-313-x86_64-linux-gnu"
        or bool(sysconfig.get_config_var("Py_GIL_DISABLED"))
        or sys.byteorder!="little" or platform.machine()!="x86_64"):
        raise ValueError("predeclared isolated non-free-threaded cp313 platform")
    libc=observed["libc"]
    if not isinstance(libc,str) or not libc.startswith("glibc "):
        raise ValueError("observed GNU libc required")
    version=libc.split(" ",1)[1].split(".")
    if len(version)<2 or not all(x.isdecimal() for x in version) or tuple(map(int,version[:2]))<(2,28):
        raise ValueError("wheel requires glibc at least 2.28")
    if len(os.sched_getaffinity(0))!=1:raise ValueError("one preselected CPU")

def unpack_wheel(raw,site,budget,progress):
    checked(raw,WHEEL);site.mkdir(mode=0o700,exist_ok=False);Store._sync(site.parent)
    members={};directories={site};allocated=0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if not 0<len(infos)<=2048 or len({i.filename for i in infos})!=len(infos):
            raise ValueError("bounded unique whole wheel members")
        if sum(i.file_size for i in infos)>80<<20:raise ValueError("wheel total unpacked cap")
        for info in infos:
            budget();name=info.filename;relative=PurePosixPath(name)
            if (not name or name.startswith("/") or "\\" in name or ".." in relative.parts
                or str(relative)!=name.rstrip("/") or info.flag_bits&1
                or info.file_size>32<<20 or stat.S_ISLNK(info.external_attr>>16)):
                raise ValueError("wheel path/type/encryption/member cap")
            target=site.joinpath(*relative.parts)
            if info.is_dir():
                target.mkdir(mode=0o700,parents=True,exist_ok=True)
                directories.update((target,*[x for x in target.parents if x==site or site in x.parents]))
                continue
            target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            directories.update(x for x in target.parents if x==site or site in x.parents)
            body=z.read(info) # full original member CRC, no installer/script execution
            members[name]=create(target,body)
            allocated+=target.stat().st_blocks*512
            if allocated>96<<20:raise ValueError("wheel physical allocation cap")
            progress.update(wheel_members_returned=len(members),wheel_bytes_returned=sum(v["bytes"] for v in members.values()))
    for directory in sorted(directories,key=lambda x:len(x.parts),reverse=True):Store._sync(directory)
    allocated+=sum(x.stat().st_blocks*512 for x in directories)
    if allocated>96<<20:raise ValueError("wheel complete physical allocation cap")
    required=("numpy/__init__.py","numpy-2.3.5.dist-info/METADATA","numpy-2.3.5.dist-info/WHEEL")
    if any(name not in members for name in required):raise ValueError("whole original numpy235 wheel layout")
    return dict(wheel=WHEEL,members=members,allocated_bytes=allocated)

def extract_public_reader(raw,expected_outer,target):
    checked(raw,expected_outer)
    found=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)!=97 or len({i.filename for i in infos})!=97:
            raise ValueError("exact original97 container before public reader extraction")
        # Read only possible public-reader leaves, never NPY/model/graph frames.
        for info in infos:
            if not info.is_dir() and not info.flag_bits&1 and info.file_size==READER["bytes"]:
                body=z.read(info)
                if pin(body)==READER:found.append((info.filename,body))
    if not found or any(body!=found[0][1] for _,body in found):
        raise ValueError("original pinned public reader leaf")
    create(target,found[0][1])
    return [name for name,_ in found]

def prepare(raw_inputs,p,assets,store,body_budget,progress):
    begin_cpu,begin_wall=time.process_time(),time.monotonic()
    def budget():
        body_budget()
        if time.process_time()-begin_cpu>15 or time.monotonic()-begin_wall>20:
            raise TimeoutError("public setup15CPU/20wall within body300CPU/360wall")
    if p["public_setup_policy"]!=POLICY or p["public_wheel"]!=WHEEL:
        raise ValueError("fixed pre-array public setup policy")
    if any(name=="numpy" or name.startswith("numpy.") for name in sys.modules):
        raise ValueError("NumPy must not be preloaded before fixed offline wheel")
    observed_platform=platform_observe()
    store.json("PUBLIC_PLATFORM_BEFORE.json",observed_platform)
    platform_gate(observed_platform)
    assets=Path(assets);assets.mkdir(mode=0o700,exist_ok=False);Store._sync(assets.parent)
    site=assets/"site"
    wheel=unpack_wheel(raw_inputs["numpy_wheel"],site,budget,progress)
    wheel_pin=store.json("PUBLIC_WHEEL_MEMBERS.json",wheel)
    reader=assets/"mxcsr.original.so"
    aliases=extract_public_reader(raw_inputs["fixed48_package"],p["whole_inputs"]["fixed48_package"],reader)
    store.json("PUBLIC_READER_ORIGIN.json",dict(pin=READER,outer=p["whole_inputs"]["fixed48_package"],
        original_member_aliases=aliases,private_numerical_arrays_decoded=0))
    budget();sys.path.insert(0,str(site))
    import numeric_capsule as F
    if Path(F.__file__).resolve()!=Path(__file__).resolve().parent/"numeric_capsule.py":
        raise ValueError("public capsule source origin")
    observed=F.capture(reader,READER,site,wheel["members"])
    # Save the complete observed profile before testing its acceptance conditions.
    profile_pin=store.json("PUBLIC_PROFILE_BEFORE_PRIVATE.json",observed)
    progress.update(public_profile_returned=profile_pin,private_arrays_decoded=0)
    F.admit_public(observed,POLICY,site)
    budget()
    seal=dict(schema="hepta-fresh5-before-private-profile-seal-v1",complete=True,
        profile=profile_pin,wheel_manifest=wheel_pin,source_protocol_sha256=p["_actual_protocol_sha256"],
        source_files=p["source_files"],public_setup_policy=POLICY,private_arrays_decoded=0,
        profile_chosen_after_private_words=False,numeric_qualification_passed=False,
        cpu_seconds=time.process_time()-begin_cpu,wall_seconds=time.monotonic()-begin_wall)
    seal_pin=store.json("PUBLIC_PROFILE_SEAL.json",seal)
    return F,observed,reader,site,wheel["members"],seal_pin
