import base64, hashlib, json, os, stat, sys, time
# Fixed byte preparation only. No scientific payload is parsed, imported or executed.
BASE = "/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1"
SOURCE_NAME = "at_hia_binding_source_v2"
OUTPUT_NAME = "at_hia_binding_run_v2"
AUTH_NAME = "AUTH_at_hia_binding_v2.json"
SPEC = json.loads("[{\"name\":\"CURRENT_PROFILE_1.json\",\"root\":\"source\",\"bytes\":64682,\"sha256\":\"76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4\"},{\"name\":\"CURRENT_RUNTIME_ROOT_REVIEW.json\",\"root\":\"source\",\"bytes\":2670,\"sha256\":\"715fa746bef60930a323a44138293576b7f2dfbf27ec9b7f270750e11465a849\"},{\"name\":\"EPOCH_BINDINGS.json\",\"root\":\"source\",\"bytes\":1323,\"sha256\":\"6b9e6b432fe619e3af95884ee3887cc2335d6f2838b5608693d595c407044f89\"},{\"name\":\"EXECUTION_PLAN.json\",\"root\":\"source\",\"bytes\":30008,\"sha256\":\"1766012e70779a16d7a092cf2e4ea2d7605fc79a345b0b086fef1af7912d06fe\"},{\"name\":\"HIA_BUILD_RECEIPT.json\",\"root\":\"source\",\"bytes\":8350,\"sha256\":\"02fa8b07d3abd581b7439325ae9f5ce40acf3a85f8a7d88345973e81b50cbb61\"},{\"name\":\"HIA_MACHINE_EVIDENCE.json\",\"root\":\"source\",\"bytes\":18425,\"sha256\":\"91ecd7a35f379441b5c458b15f13d1fe82aadde1f1449e3128f052de4a7570b5\"},{\"name\":\"INPUT_PLAN.json\",\"root\":\"source\",\"bytes\":41390,\"sha256\":\"3146c313943dfc775374695a1c74560b6716a196a4b96d489f52ba300d2f6f7f\"},{\"name\":\"RUNTIME.json\",\"root\":\"source\",\"bytes\":9668,\"sha256\":\"dde3f6042758d77479a2da875f3380564de967b1cac6ee95e2e69c4d204c4dec\"},{\"name\":\"SOURCE_FREEZE.json\",\"root\":\"source\",\"bytes\":6165,\"sha256\":\"262c12813aa9549a46c94cc2b242a6afe86e8aa5bf8098038604e70a1ccc167c\"},{\"name\":\"SOURCE_MANIFEST.json\",\"root\":\"source\",\"bytes\":23295,\"sha256\":\"b8bb911cfe0640459458cf1839f9e126775f787d06315fbc563aa47ef4dfc886\"},{\"name\":\"at_hia_checks.py\",\"root\":\"source\",\"bytes\":6061,\"sha256\":\"80e21a243248a29040aea8662202efd53978ad36546b99a31dd2ab06f0a3f388\"},{\"name\":\"at_hia_native.py\",\"root\":\"source\",\"bytes\":12190,\"sha256\":\"e00a3e07dc9b6e5959bfe50590d0335655a74c2b0d07587307be7dfa145bce13\"},{\"name\":\"at_profile_control.py\",\"root\":\"source\",\"bytes\":5414,\"sha256\":\"5f169e0446a4c21924cd9365177064d937fe44e0248f1740540f9a37214c1c63\"},{\"name\":\"at_profile_reward.py\",\"root\":\"source\",\"bytes\":11083,\"sha256\":\"960fab718d7cf5fb0dff90002c7d545b01eef0942c822fe9e285868107477855\"},{\"name\":\"at_profile_study.py\",\"root\":\"source\",\"bytes\":21061,\"sha256\":\"df9a5462c3212bc9d231224661cb6439fc309eff8b4a24ad072333f1d0c81a45\"},{\"name\":\"at_q52_control.py\",\"root\":\"source\",\"bytes\":1501,\"sha256\":\"5894a85dc999ec83210cd32e7a07c94c70e629c5798aa9b07cdd6ffc408b77ad\"},{\"name\":\"bootstrap.py\",\"root\":\"source\",\"bytes\":3560,\"sha256\":\"246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b\"},{\"name\":\"canonical_reward_compare.py\",\"root\":\"source\",\"bytes\":9228,\"sha256\":\"f73961eea5684cf6fe8894d757860209d0d90b8e9be08ffcc74e600395938260\"},{\"name\":\"canonical_reward_fold.py\",\"root\":\"source\",\"bytes\":14896,\"sha256\":\"17a337c1560f8c10afa4ea234ee7d48a01fe9f1c656a66dd009420a668497873\"},{\"name\":\"canonical_reward_math.py\",\"root\":\"source\",\"bytes\":7593,\"sha256\":\"5dc36c50b4a2f9a52c4574d42fc855e9cc16874def706891fc1a2658fea66e56\"},{\"name\":\"capture_internal_law.py\",\"root\":\"source\",\"bytes\":8093,\"sha256\":\"30eb7d7a472e51d5942e7913344a9dd1b07234b3d8f1febeddcc66fe31870aa9\"},{\"name\":\"common.py\",\"root\":\"source\",\"bytes\":7157,\"sha256\":\"17515a801cef2f56fb6a0d97f2ec737b732f335399d718314c5a836c53be5952\"},{\"name\":\"exact_law.py\",\"root\":\"source\",\"bytes\":5502,\"sha256\":\"7d55d8a2905880359ae0d736a65183cb523162fd457b22ea8fe03d79cd3fe436\"},{\"name\":\"interval_math.py\",\"root\":\"source\",\"bytes\":7826,\"sha256\":\"d676ccf409997dc7ffd40c9490a79b242c38de478416eba20105a611b1fa017d\"},{\"name\":\"law_full_metrics.py\",\"root\":\"source\",\"bytes\":6095,\"sha256\":\"3ab0890cb191f3a61379547238afe6caaeb7bab3fd8c591cc456ca9031f90bfb\"},{\"name\":\"libat_q52_control.so\",\"root\":\"source\",\"bytes\":13720,\"sha256\":\"4b4e6b21332945dc750349a3a2e37b2b98ffa46288c10f0c951aa17eeaf046f5\"},{\"name\":\"model.py\",\"root\":\"source\",\"bytes\":10136,\"sha256\":\"0bb7226a00ab257126227f1a4bbece4f33d604c3db7c15425255ea7bf4a82f16\"},{\"name\":\"path_comparison_reference.py\",\"root\":\"source\",\"bytes\":11307,\"sha256\":\"99d8c83b48a3dfb420b091077769d479b29545866cff15110a45cf02581514db\"},{\"name\":\"path_comparison_study.py\",\"root\":\"source\",\"bytes\":14780,\"sha256\":\"0a24675fcbba55629453528296aa62c734ea279cb7b777fe1607bca09c59b080\"},{\"name\":\"positive_midpoint.py\",\"root\":\"source\",\"bytes\":4051,\"sha256\":\"5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8\"},{\"name\":\"recovered_runtime.py\",\"root\":\"source\",\"bytes\":11678,\"sha256\":\"93abf140d802ba69e19d37690175f7b171811b0acb3b37582ec8f97004bf4ef6\"},{\"name\":\"rescore_arrays.py\",\"root\":\"source\",\"bytes\":7697,\"sha256\":\"571eaa2fb0031dbb345e66c9d36ef90c558278e0c4b6a5d2849bdd002108b16c\"},{\"name\":\"rescore_runtime.py\",\"root\":\"source\",\"bytes\":17066,\"sha256\":\"e93767e2bc6fcb14c643d76698f83561efe7fcdf04efae497fd61b1919e7baab\"},{\"name\":\"run_at_hia.py\",\"root\":\"source\",\"bytes\":27331,\"sha256\":\"82220bd199eb0f0d87c51fb48a12c66641a48b104020cbbf20ceabd5e8ff1bff\"},{\"name\":\"selected_metrics.py\",\"root\":\"source\",\"bytes\":17415,\"sha256\":\"1a7ac9f223fccba13d3cc7b7014f79994243c47a9876d9f5435e5ac2459069e9\"},{\"name\":\"shared_ti_catalog.py\",\"root\":\"source\",\"bytes\":10587,\"sha256\":\"f966131c849390bca96faf7afffbddea547a80540a9e38f7b44a02bd09d0e520\"},{\"name\":\"shared_ti_score.py\",\"root\":\"source\",\"bytes\":10352,\"sha256\":\"3774d1b9f15e8e1dbdb9b839902b7b216445f8468f4b2f877192ec99a21f0fab\"},{\"name\":\"shared_ti_state.py\",\"root\":\"source\",\"bytes\":12814,\"sha256\":\"3b233a2637a8ca7d451fe6950929095873f6e6758e876b1ca1007d98d97bdad6\"},{\"name\":\"single_law_graph.py\",\"root\":\"source\",\"bytes\":6618,\"sha256\":\"25f27f0d799b98d388e9452f426b851f3a313dfa787d48bdfbb6b2290cb463d0\"},{\"name\":\"single_path_cases.py\",\"root\":\"source\",\"bytes\":17303,\"sha256\":\"22c9706f79db6f03ffcb16efcb2993e33ca5ca4b558a6544bb19b7fad3b73bc9\"},{\"name\":\"single_path_generate.py\",\"root\":\"source\",\"bytes\":10671,\"sha256\":\"648e056723e1efde6fa71ad50112c0cb2b201563b9a3a7c4ea15d93689654e84\"},{\"name\":\"single_path_support.py\",\"root\":\"source\",\"bytes\":6598,\"sha256\":\"7cf7d0e2fc58926c07ec75b8b5eb9bde4da7f5fba399e20950ede6dbbdad61aa\"},{\"name\":\"train.py\",\"root\":\"source\",\"bytes\":15367,\"sha256\":\"53d3622879177e38958c963c80ee84292b8449aeb22516974d114cf8c027b808\"},{\"name\":\"training_shape.py\",\"root\":\"source\",\"bytes\":1820,\"sha256\":\"2aa3e865e5841bb7cc1e0369e2b40d72dadad9b26e40ca922c4de634cdb6d1be\"},{\"name\":\"AUTH_at_hia_binding_v2.json\",\"root\":\"base\",\"bytes\":19583,\"sha256\":\"5d6d0ede5ccf61733731c1a8398849bb91868915f03c8e4050aa1da9d8454c33\"}]")
SCIENCE = json.loads("[{\"role\":\"train\",\"path\":\"/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/study-v1/inputs/train.npz\",\"bytes\":211074,\"sha256\":\"912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5\"},{\"role\":\"cohort\",\"path\":\"/home/qian-qi/.cache/hepta-ndu-state-flag-edit-282018167c22-v1/frozen_v2/inputs/data.npz\",\"bytes\":101091,\"sha256\":\"1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47\"},{\"role\":\"initial_generator\",\"path\":\"/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/study-v1/inputs/generator_1103.npz\",\"bytes\":63135,\"sha256\":\"f3b15862b52245dc0483b4d1f1ff4cc854903200dc81e76ae24290d84dc814b5\"},{\"role\":\"initial_actor\",\"path\":\"/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/study-v1/inputs/actor_1103.npz\",\"bytes\":13456,\"sha256\":\"3bd5b97faaf6f344350d8eed2006311025500e91ba56836fee80904f73b58918\"},{\"role\":\"mean600_generator\",\"path\":\"/home/qian-qi/.cache/ndu-root-moment-eta5-paired-training-282018167c22-v1/train_run_v1/mean_utility/1103_joint/generator.npz\",\"bytes\":112482,\"sha256\":\"60d441a453a9c68b4c5f5a9016c9cd64056f336a6d7e24110355024b6887caef\"},{\"role\":\"mean600_actor\",\"path\":\"/home/qian-qi/.cache/ndu-root-moment-eta5-paired-training-282018167c22-v1/train_run_v1/mean_utility/1103_joint/actor.npz\",\"bytes\":7161,\"sha256\":\"30c9e548976938276908b8dc0e1f2e7e273f59be3e6655d3c0b411d84477f821\"},{\"role\":\"full_root600_generator\",\"path\":\"/home/qian-qi/.cache/ndu-root-moment-eta5-paired-training-282018167c22-v1/train_run_v1/root_moment_eta5/1103_joint/generator.npz\",\"bytes\":112435,\"sha256\":\"c2bc4ccf0b19bbf11fb706d0feb8343da522d5b3c21059c1fd41a01703cc5f32\"},{\"role\":\"full_root600_actor\",\"path\":\"/home/qian-qi/.cache/ndu-root-moment-eta5-paired-training-282018167c22-v1/train_run_v1/root_moment_eta5/1103_joint/actor.npz\",\"bytes\":7149,\"sha256\":\"f863bd7d0785acc540621bf77c323fd1cc0990462a2e3c187809c0bc4d71724c\"},{\"role\":\"LAW_mean600_P0.json\",\"path\":\"/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/canonical_law_pilot_v1/LAW_mean600_P0.json\",\"bytes\":1221057,\"sha256\":\"035762e6d6c03b52392d9f96acbf61636e7913bac566241e9b5690b043379e40\"},{\"role\":\"LAW_mean600_P1.json\",\"path\":\"/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/canonical_law_pilot_v1/LAW_mean600_P1.json\",\"bytes\":1221388,\"sha256\":\"dcdd8c0f86038cea532205b93961588110cc09ac82ac4c72a9dbc6042c82dbc8\"},{\"role\":\"REWARD_RESULT.json\",\"path\":\"/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/at_fixed_profile_inputs_v1/REWARD_RESULT.json\",\"bytes\":4313955,\"sha256\":\"a363004fbe84ad26d1fbc66f29ee4d7626fda76cd562b6c59a8eaecbcc3bdc49\"},{\"role\":\"canonical_result\",\"path\":\"/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/canonical_law_pilot_v1/RESULT.json\",\"bytes\":3717046,\"sha256\":\"b0b5aa1fc095c7463d976c30767e83c6afa90da41f551357e7055cce1d084974\"},{\"role\":\"canonical_manifest\",\"path\":\"/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/canonical_law_pilot_v1/MANIFEST.json\",\"bytes\":991,\"sha256\":\"d102234ceb8732d6a052b2abe0bfce4909df739e7a0542a1b70c344c74653162\"},{\"role\":\"reward_result\",\"path\":\"/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/canonical_reward_fold_v1/RESULT.json\",\"bytes\":3715345,\"sha256\":\"6484c596d42dd1d14d48a79d0822a3847c16866f576c4f00f5ebb01be7021e26\"},{\"role\":\"reward_manifest\",\"path\":\"/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/canonical_reward_fold_v1/MANIFEST.json\",\"bytes\":234,\"sha256\":\"da441efc0d5f575c2fdaedcdc3a23cbd0ed300f7768b7cae711b420c38378bd2\"}]")
STDIN_BYTES = 775847
STDIN_SHA256 = "ac5a16f5a97ab3089b39f58ea3383982d6b4ad4da9d24aafc8e05c9fbb44625b"
START = time.monotonic()
CAP = dict(opens=256, close_calls=256, stat_calls=1024, read_calls=1024,
    requested=40*1024*1024, stdin_calls=512, stdin_returned=1024*1024,
    write_attempts=45, write_calls=256, write_requested=1024*1024,
    file_fsync=45, directory_fsync=46, mkdir_calls=1, scan_calls=1,
    scan_entries=45)
C = {k:0 for k in CAP}
C.update(returned=0, written=0)
R = dict(schema="hepta.at-hia-binding.fixed-materialize.result.v1",
    passed=False, first_error=None, errors=[], cleanup_errors=[],
    preflight_complete=False, source_directory=None, roots_before={},
    roots_after={}, absence_checks=[], science_before=[], science_after=[],
    created=[], target_after=[], source_names=None, pending=None,
    counters=C, limits=CAP, model_calls=0, payload_execution=False,
    scientific_payload_parsing=False, automatic_retry=False, rollback=False)
FDS = {}
ROOTS = {}
SCIENCE_STAMPS = {}
def need(ok, reason):
    if not ok:
        raise ValueError(reason)
def tick():
    need(time.monotonic()-START <= 100, "work_deadline")
def reserve(key, amount):
    need(type(amount) is int and amount >= 0 and C[key]+amount <= CAP[key],
        "budget:"+key)
    C[key] += amount
def failure(stage, error):
    row={"stage":stage,"type":type(error).__name__,"message":str(error)[:512]}
    R["errors"].append(row)
    if R["first_error"] is None:
        R["first_error"]=row
def openfd(name, flags, mode=0o600, dir_fd=None):
    tick(); reserve("opens",1)
    fd=os.open(name,flags|os.O_CLOEXEC,mode,dir_fd=dir_fd)
    FDS[fd]=str(name)
    return fd
def closefd(fd):
    if fd in FDS:
        name=FDS.pop(fd); reserve("close_calls",1)
        try:
            os.close(fd)
        except BaseException as error:
            R["cleanup_errors"].append({"name":name,
                "type":type(error).__name__,"message":str(error)[:256]})
            raise
def st_fd(fd):
    reserve("stat_calls",1)
    return os.fstat(fd)
def st_name(fd, name):
    reserve("stat_calls",1)
    return os.stat(name,dir_fd=fd,follow_symlinks=False)
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_uid,s.st_gid,
        s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def dir_key(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid]
def directory(path):
    fd=openfd("/",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    for part in path.split("/")[1:]:
        need(part not in ("",".",".."),"fixed_directory_component")
        nxt=openfd(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
        closefd(fd); fd=nxt
    return fd
def hold_directory(path):
    if path not in ROOTS:
        fd=directory(path); s=st_fd(fd)
        need(stat.S_ISDIR(s.st_mode),"directory_type")
        ROOTS[path]=fd; R["roots_before"][path]=stamp(s)
    return ROOTS[path]
def absent(name, phase):
    row={"name":name,"phase":phase,"absent":None}
    R["absence_checks"].append(row)
    try:
        row["observed"]=stamp(st_name(ROOTS[BASE],name))
    except FileNotFoundError:
        row["absent"]=True
    else:
        row["absent"]=False
        raise ValueError("must_remain_absent:"+name)
def full_read(fd, parent, name, size, digest, row, expected=None, owned=False):
    tick(); before=stamp(st_fd(fd)); row["stamp_before"]=before
    row["name_stamp_before"]=stamp(st_name(parent,name))
    need(stat.S_ISREG(before[2]) and before[6]==size,"regular_size:"+name)
    need(row["name_stamp_before"]==before,"name_fd_before:"+name)
    if expected is not None:
        need(before==expected,"same_epoch_before:"+name)
    if owned:
        need(before[3]==1 and before[4]==os.getuid() and
            before[5]==os.getgid() and stat.S_IMODE(before[2])==0o600,
            "new_single_owned_0600:"+name)
    h=hashlib.sha256(); offset=0; row["bytes_read"]=0
    while offset < size:
        tick(); n=min(262144,size-offset)
        reserve("read_calls",1); reserve("requested",n)
        block=os.pread(fd,n,offset); C["returned"]+=len(block)
        need(0<len(block)<=n,"short_eof:"+name)
        h.update(block); offset+=len(block); row["bytes_read"]=offset
    tick(); reserve("read_calls",1); reserve("requested",1)
    tail=os.pread(fd,1,size); C["returned"]+=len(tail)
    row["sha256"]=h.hexdigest(); row["eof"]=(tail==b"")
    row["stamp_after"]=stamp(st_fd(fd))
    row["name_stamp_after"]=stamp(st_name(parent,name))
    need(row["eof"] and row["sha256"]==digest,"full_pin:"+name)
    need(row["stamp_after"]==row["name_stamp_after"]==before,"stable_read:"+name)
    row["passed"]=True
    return before
def read_file(parent, name, size, digest, rows, expected=None, owned=False):
    row={"name":name,"expected_bytes":size,"expected_sha256":digest,"passed":False}
    rows.append(row)
    fd=openfd(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent)
    try:
        return full_read(fd,parent,name,size,digest,row,expected,owned)
    except BaseException as error:
        failure("read:"+name,error); raise
    finally:
        closefd(fd)
def science_read(spec, rows, expected=None):
    parent,name=spec["path"].rsplit("/",1)
    first=len(rows)
    try:
        return read_file(ROOTS[parent],name,spec["bytes"],spec["sha256"],
            rows,expected)
    finally:
        if len(rows)>first:
            rows[-1]["role"]=spec["role"]; rows[-1]["path"]=spec["path"]
def sync(fd, directory_flag):
    tick(); reserve("directory_fsync" if directory_flag else "file_fsync",1)
    os.fsync(fd)
def unique_object(pairs):
    obj={}
    for key,value in pairs:
        need(key not in obj,"duplicate_json_key"); obj[key]=value
    return obj
def read_stdin():
    parts=[]; length=0
    while True:
        tick(); n=min(4096,1024*1024+1-length)
        need(n>0,"stdin_cap")
        reserve("stdin_calls",1); reserve("read_calls",1); reserve("requested",n)
        block=os.read(0,n); C["returned"]+=len(block)
        reserve("stdin_returned",len(block))
        if not block:
            break
        parts.append(block); length+=len(block)
    raw=b"".join(parts)
    R["stdin"]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    need(len(raw)==STDIN_BYTES and R["stdin"]["sha256"]==STDIN_SHA256,
        "whole_fixed_stdin")
    bundle=json.loads(raw,object_pairs_hook=unique_object)
    need(type(bundle) is dict and set(bundle)=={"schema","files"} and
        bundle["schema"]=="hepta.at-hia-binding.fixed-materialize.stdin.v1",
        "fixed_bundle_schema")
    need(type(bundle["files"]) is list and len(bundle["files"])==len(SPEC)==45,
        "exact_forty_five_files")
    data={}
    for spec,item in zip(SPEC,bundle["files"]):
        need(type(item) is dict and set(item)=={"relative","data_b64"} and
            item["relative"]==spec["name"] and type(item["data_b64"]) is str,
            "exact_order_and_members")
        value=base64.b64decode(item["data_b64"],validate=True)
        need(base64.b64encode(value).decode("ascii")==item["data_b64"],
            "canonical_base64:"+spec["name"])
        need(len(value)==spec["bytes"] and hashlib.sha256(value).hexdigest()==spec["sha256"],
            "payload_pin:"+spec["name"])
        data[spec["name"]]=value
    need(sum(map(len,data.values()))==580130,"exact_total_payload")
    R["payloads_verified"]=45
    return data
try:
    need(len(sys.argv)==1 and sys.executable=="/usr/bin/python3.14" and
        sys.version_info[:2]==(3,14) and sys.flags.isolated and
        sys.flags.no_site and sys.dont_write_bytecode,"fixed_interpreter_flags")
    data=read_stdin()
    base=hold_directory(BASE)
    need(st_fd(base).st_uid==os.getuid(),"owned_existing_base")
    for name in (SOURCE_NAME,AUTH_NAME,OUTPUT_NAME):
        absent(name,"before_scientific_reads")
    for spec in SCIENCE:
        hold_directory(spec["path"].rsplit("/",1)[0])
        SCIENCE_STAMPS[spec["role"]]=science_read(spec,R["science_before"])
    need(len(SCIENCE_STAMPS)==15 and
        sum(s["bytes"] for s in SCIENCE)==14817999,"all_scientific_inputs")
    for name in (SOURCE_NAME,AUTH_NAME,OUTPUT_NAME):
        absent(name,"immediately_before_mkdir")
    R["preflight_complete"]=True
    R["pending"]={"name":SOURCE_NAME,"phase":"mkdir"}
    reserve("mkdir_calls",1); tick(); os.mkdir(SOURCE_NAME,0o700,dir_fd=base)
    R["source_directory"]={"created":True,"name":SOURCE_NAME}
    source=openfd(SOURCE_NAME,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=base)
    ss=st_fd(source); R["source_directory"]["stamp"]=stamp(ss)
    need(stamp(st_name(base,SOURCE_NAME))==stamp(ss) and
        stat.S_IMODE(ss.st_mode)==0o700 and ss.st_uid==os.getuid() and
        ss.st_gid==os.getgid(),"new_source_directory_identity_mode")
    ROOTS[BASE+"/"+SOURCE_NAME]=source
    R["roots_before"][BASE+"/"+SOURCE_NAME]=stamp(ss)
    sync(base,True); R["pending"]=None
    for spec in SPEC:
        tick(); parent=source if spec["root"]=="source" else base
        value=data[spec["name"]]
        R["pending"]={"name":spec["name"],"phase":"create"}
        reserve("write_attempts",1)
        fd=openfd(spec["name"],os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,
            0o600,dir_fd=parent)
        row={"name":spec["name"],"root":spec["root"],"created":True,
            "bytes_written":0,"verified":False,"directory_synced":False}
        R["created"].append(row)
        try:
            row["created_stamp"]=stamp(st_fd(fd)); offset=0
            while offset<len(value):
                tick(); n=len(value)-offset
                reserve("write_calls",1); reserve("write_requested",n)
                R["pending"]["phase"]="write"
                written=os.write(fd,value[offset:]); need(0<written<=n,"nonzero_write")
                offset+=written; C["written"]+=written; row["bytes_written"]=offset
            R["pending"]["phase"]="file_fsync"; sync(fd,False)
            checked={"passed":False}; row["readback"]=checked
            full_read(fd,parent,spec["name"],spec["bytes"],spec["sha256"],
                checked,owned=True)
            row["verified"]=True; R["pending"]["phase"]="directory_fsync"
            sync(parent,True); row["directory_synced"]=True
        except BaseException as error:
            failure("write:"+spec["name"],error); raise
        finally:
            closefd(fd)
        R["pending"]=None
except BaseException as error:
    failure("materialize",error)
finally:
    # Read-only closure also runs after a handled partial installation failure.
    if R["preflight_complete"]:
        for spec in SCIENCE:
            try:
                science_read(spec,R["science_after"],SCIENCE_STAMPS[spec["role"]])
            except BaseException as error:
                failure("scientific_after:"+spec["role"],error)
        for row in R["created"]:
            if not row["verified"]:
                continue
            spec=next(s for s in SPEC if s["name"]==row["name"])
            parent=ROOTS[BASE+"/"+SOURCE_NAME] if spec["root"]=="source" else ROOTS[BASE]
            try:
                read_file(parent,spec["name"],spec["bytes"],spec["sha256"],
                    R["target_after"],row["readback"]["stamp_before"],True)
            except BaseException as error:
                failure("target_after:"+spec["name"],error)
        try:
            absent(OUTPUT_NAME,"after_materialization")
        except BaseException as error:
            failure("output_absence_after",error)
        for path,fd in list(ROOTS.items()):
            try:
                other=directory(path)
                try:
                    observed=st_fd(other); R["roots_after"][path]=stamp(observed)
                    held=st_fd(fd)
                    need(dir_key(observed)==dir_key(held),"root_reopen_identity:"+path)
                    old=R["roots_before"][path]
                    need(dir_key(held)==[old[0],old[1],old[2],old[4],old[5]],
                        "held_root_identity:"+path)
                except BaseException as error:
                    failure("root_compare:"+path,error); raise
                finally:
                    closefd(other)
            except BaseException as error:
                failure("root_after:"+path,error)
        if BASE+"/"+SOURCE_NAME in ROOTS:
            try:
                tick(); reserve("scan_calls",1); names=[]
                with os.scandir(ROOTS[BASE+"/"+SOURCE_NAME]) as entries:
                    for unused in range(45):
                        item=next(entries,None)
                        if item is None:
                            break
                        reserve("scan_entries",1); names.append(item.name)
                R["source_names"]=sorted(names)
                need(R["source_names"]==sorted(s["name"] for s in SPEC
                    if s["root"]=="source"),"exact_source_inventory")
            except BaseException as error:
                failure("source_inventory_after",error)
    for fd in list(FDS):
        try:
            closefd(fd)
        except BaseException as error:
            failure("close",error)
    try:
        need(R["preflight_complete"] and len(R["created"])==45 and
            all(r["verified"] and r["directory_synced"] for r in R["created"]) and
            len(R["science_after"])==15 and len(R["target_after"])==45 and
            all(r["passed"] for r in R["science_after"]+R["target_after"]),
            "complete_fixed_materialization")
        need(C["written"]==580130 and C["file_fsync"]==45 and
            C["directory_fsync"]==46,"complete_write_ledger")
        tick()
    except BaseException as error:
        failure("completion",error)
    R["passed"]=R["first_error"] is None and not R["cleanup_errors"]
R["wall_before_stdout_seconds"]=time.monotonic()-START
R["stdout_contract"]={"bytes_cap":131072,"write_calls_cap":32,
    "counters_snapshot":"before_stdout; emission separately bounded"}
out=(json.dumps(R,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
if len(out)>131072:
    R["passed"]=False
    failure("report",ValueError("full_report_exceeds_stdout_cap"))
    compact={k:R[k] for k in ("schema","passed","first_error","pending",
        "preflight_complete","source_directory","counters","limits","stdin",
        "model_calls","payload_execution","automatic_retry","rollback")}
    compact["report_compacted"]=True
    compact["created"]=[{k:r[k] for k in ("name","root","created",
        "bytes_written","verified","directory_synced")} for r in R["created"]]
    compact["errors"]=[{"stage":e["stage"],"type":e["type"]} for e in R["errors"]]
    compact["science_before"]=[{"role":r["role"],"passed":r["passed"]}
        for r in R["science_before"]]
    compact["science_after"]=[{"role":r["role"],"passed":r["passed"]}
        for r in R["science_after"]]
    compact["target_after"]=[{"name":r["name"],"passed":r["passed"]}
        for r in R["target_after"]]
    out=(json.dumps(compact,sort_keys=True,separators=(",",":"))+"\n").encode()
try:
    need(len(out)<=131072,"stdout_cap")
    offset=0; stdout_calls=0
    while offset<len(out):
        need(stdout_calls<32,"stdout_write_calls"); stdout_calls+=1
        n=os.write(1,out[offset:]); need(n>0,"stdout_nonzero_write"); offset+=n
except BaseException:
    os._exit(1)
raise SystemExit(0 if R["passed"] else 1)
