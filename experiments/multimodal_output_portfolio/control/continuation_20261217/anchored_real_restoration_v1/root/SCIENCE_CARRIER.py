"""ROOT exact existing-byte/resource admission, then one fresh anchored science exec."""
import hashlib, json, os, resource, stat, sys, time
from pathlib import Path
SPEC = json.loads("{\"schema\":\"ROOT-anchored-real-preexec.v1\",\"task_root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-v1\",\"unit\":\"hepta-full-theta-phase1-anchored-feedback-v1.service\",\"stage\":{\"bytes\":15593,\"sha256\":\"c618f8a449d6f1eaabe194f0087845b2deec535607c661a22faca0d0bab4c3d9\",\"git_blob\":\"0821ac4f11efa955cfd2f4f6079fd348362f66e9\"},\"files\":[{\"name\":\"source/actual_ndu_assessment.py\",\"bytes\":21617,\"sha256\":\"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d\",\"git_blob\":\"496220f29ebef58f818ae9a0331ce38c8f664295\"},{\"name\":\"source/empirical_entropic_interval.py\",\"bytes\":8862,\"sha256\":\"bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a\",\"git_blob\":\"e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40\"},{\"name\":\"source/neural_media_codecs.py\",\"bytes\":11489,\"sha256\":\"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36\",\"git_blob\":\"1e6ede5207f0a41ab642e5d551460e025e1b5f97\"},{\"name\":\"source/neural_media_model.py\",\"bytes\":42699,\"sha256\":\"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8\",\"git_blob\":\"281650ab9c84f747bf87d44b771c5837e12ae51b\"},{\"name\":\"source/neural_media_tree.py\",\"bytes\":24665,\"sha256\":\"d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d\",\"git_blob\":\"ae8ae423f7811f6b896e9da2039fe07a426b9b0f\"},{\"name\":\"source/neural_ndu_bridge.py\",\"bytes\":8779,\"sha256\":\"d4afc85ea18350bbc712fe5e8224efa8369e6b99da2a29a084f77c4a9262e9e6\",\"git_blob\":\"9ec11c09d1b2016801296f6d8518a77df92aaa7b\"},{\"name\":\"source/recursive_ndu_adjoint.py\",\"bytes\":8999,\"sha256\":\"25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71\",\"git_blob\":\"12d44ff17840810bf24348e1d89343cb5563cf9f\"},{\"name\":\"source/shared_ndu_step.py\",\"bytes\":25353,\"sha256\":\"dfac038e23e2a509ceef3d93f55d16519545cc071bbe71b34ae822f5ac8dae13\",\"git_blob\":\"bcdbd667b56a6ae5ea01c13283308801ca33bbc1\"},{\"name\":\"source/worker_helpers.py\",\"bytes\":53465,\"sha256\":\"069d711801229621e14fe8fea7483cba9ca2fd274276c44fbc6f00a88e26f165\",\"git_blob\":\"97481871a5e3907985dc8bc9cbfa88364450a4d8\"},{\"name\":\"source/anchored_feedback.py\",\"bytes\":5060,\"sha256\":\"310cb6d7df7d0d56b3f41e5531b2e113c4a684394d7a1dc704bcbea43c6c4ade\",\"git_blob\":\"da83ea30476329cf4bb751005b7e6295ee08c425\"},{\"name\":\"source/anchored_restoration_proxy.py\",\"bytes\":16030,\"sha256\":\"190c0faf4add11f68165480e0d42ab7fa860d102bfbfe78ea3f4497c6a9df132\",\"git_blob\":\"db4d5a2a4f00264b5a5f7417f05dfa40134e2832\"},{\"name\":\"source/anchored_norm_matrix.py\",\"bytes\":27867,\"sha256\":\"ffa6d42bd46724aa53c1ff8457f3b784001c8fc8b8b51f51562f6afeb1f5858a\",\"git_blob\":\"bc98f810dc528246bd07f38d6ed93a5cd653bbdd\"},{\"name\":\"source/solve_anchored_lp.py\",\"bytes\":42094,\"sha256\":\"a2f0acf34090cb8607fc2853b8bee60ea722faa52a31ebe0df53a4d859c0f174\",\"git_blob\":\"c985d90eb3f5137b5f92c97f3f7524ba0fee5391\"},{\"name\":\"source/run_anchored_restoration.py\",\"bytes\":112718,\"sha256\":\"c04fc0865551e7f1e72342bd7b40b674031258f4e9d5a82d9dcea85e1a62afc3\",\"git_blob\":\"c9fc25b68862716430dbc495baef5af68bf64608\"},{\"name\":\"inputs/ROOT_BANK_BYTES.original.json\",\"bytes\":23788,\"sha256\":\"d8a1b5bbdf5c7c83bf555d5cbdfe754bc864cab35f540c9e5f3536800e8a0e75\",\"git_blob\":\"8cd33832c39b6696f1388d3e51220b978acdf5ff\"},{\"name\":\"inputs/checkpoint_theta0.f32le\",\"bytes\":3308492,\"sha256\":\"677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8\",\"git_blob\":\"3ba32e181dc7d8d4b6dbe7e37dc0087fbc3532f4\"},{\"name\":\"inputs/original_inputs_v2.zip\",\"bytes\":670503,\"sha256\":\"74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d\",\"git_blob\":\"78bde86cc17e908bbd124bbc42fd2db8c0d1c336\"},{\"name\":\"inputs/original_baseline_assessment.json\",\"bytes\":1233746,\"sha256\":\"df1315513267fef0f1a3eb2651e134d4c16b6f5379c8dbd1576edf6df442f4b0\",\"git_blob\":\"56a47259773433c8f80a8912a48a1f3fe3a3a7e2\"},{\"name\":\"inputs/anchor_theta_bar.f32le\",\"bytes\":3308492,\"sha256\":\"0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2\",\"git_blob\":\"a8ce5072961536e05d5e483d001acfb22e3fceea\"},{\"name\":\"inputs/anchor_theta_bar.layout.json\",\"bytes\":1234,\"sha256\":\"f4fab5950a799cd3893491e7cae4991c660f62ffceca33750434c6d5765b59a5\",\"git_blob\":\"8a36027332c1b58a6df362a1bf064724c851ba2e\"},{\"name\":\"inputs/anchor_assessment.json\",\"bytes\":1258685,\"sha256\":\"ddbfa8b3911e8456db98ebc9b14a3f3b7d6b772c1e46b4214804ca19e1f87f95\",\"git_blob\":\"2b9e67c6c3b31c3c87f25fbbfd0132e5902034da\"},{\"name\":\"inputs/anchor_trees/00.zip\",\"bytes\":1103506,\"sha256\":\"20342fda90fe1c5ec0ee341f965b8bf08c94e40d08f1555cc0d7a5b6a41ca0b4\",\"git_blob\":\"148d938a1a541f98b52fe8a2d294d27e240b1da2\"},{\"name\":\"inputs/anchor_trees/01.zip\",\"bytes\":1103455,\"sha256\":\"c88f2d09faa1ae4659edcbb436da884da789987b3126e619ceeb75a3bcea1e39\",\"git_blob\":\"ff421addc29027c5975294147809c9ac82037767\"},{\"name\":\"inputs/anchor_trees/02.zip\",\"bytes\":1103639,\"sha256\":\"9cb60c41acaa081050168206b81f38a18b91944e1526e66f2be733b2f75e1da8\",\"git_blob\":\"4713eb48cdecb4c8ed18bb03d318cac0eca194a9\"},{\"name\":\"inputs/anchor_trees/03.zip\",\"bytes\":1103631,\"sha256\":\"6ae24975435f210bdd50061d76d0f289664d3c2fcd308577b38584b20eb8c39c\",\"git_blob\":\"38bb12c370e79a9bfd09b6c36a76d39ea752b740\"},{\"name\":\"inputs/anchor_trees/04.zip\",\"bytes\":1103772,\"sha256\":\"ccc18cab37ae9b5734c4191f4535f35081935a5f33b85f2c5a19907b894ecbee\",\"git_blob\":\"326d3370309eed61c80ac0e1202bcdde5b41282c\"},{\"name\":\"inputs/anchor_trees/05.zip\",\"bytes\":1103830,\"sha256\":\"6c52b6ba5068dc9ab27cb3f084d9347ef610c9befaff5d4a793edb45894ccf3e\",\"git_blob\":\"e1df4b7c7aafba29429c7680df1ff6984c307df3\"},{\"name\":\"inputs/anchor_trees/06.zip\",\"bytes\":1103633,\"sha256\":\"163a5b20f165930a0b1ae88b07d8d0c3745043276c5698ad37e1017ed14b7765\",\"git_blob\":\"b6d0e1e33b4768e2816fdbb6caa0ba230bf4eefc\"},{\"name\":\"inputs/anchor_trees/07.zip\",\"bytes\":1103626,\"sha256\":\"384cc665542a46738204fbdc2c7701b09c9d660e9c00b2f393deb3b6e4c69cfb\",\"git_blob\":\"875df0f0faed28b03f6bc07a5b4fe1d7afbdd09f\"},{\"name\":\"inputs/retained_PARAMETERS.json\",\"bytes\":18026,\"sha256\":\"c75b3a1c12488c26c0309b8d1bbeface46729df3335046bd9ffa92cfa4d81ecf\",\"git_blob\":\"23eec31ae9c0f91d85e7096baa50cc37f59c94d5\"},{\"name\":\"inputs/retained_ARTIFACT_MANIFEST.json\",\"bytes\":7500,\"sha256\":\"3af1ed899695e42d232bfda82bffcfeac78767cbffcfc97900a15359420e233b\",\"git_blob\":\"70fcff8aa485390980c8b97c2df6e5314d7c8801\"},{\"name\":\"inputs/previous_result.json\",\"bytes\":7384,\"sha256\":\"426374e6437889e5f4362bd078b9b80e142f56e2c93c16037e054ed7693bd62c\",\"git_blob\":\"a24e93d04a6525ab573894288d92e66f618429d2\"},{\"name\":\"inputs/previous_rational.json\",\"bytes\":947447,\"sha256\":\"4e72ed007ab055828434ae7d63f2bb047b56e279699527aeabf7e0443c204c9f\",\"git_blob\":\"3a4753e959ba7e48c3e4d718bdc01df712084665\"},{\"name\":\"inputs/previous_structure.json\",\"bytes\":299291,\"sha256\":\"70d2a34a1da1471680bd4d6ddb17b661185283c14f52a1a38b0ca9c2fcf446b1\",\"git_blob\":\"2a14460a7055deeee590dd3daff263af8e8b7ff3\"},{\"name\":\"inputs/original_provenance/byte_reception.json\",\"bytes\":638,\"sha256\":\"9b2daad08df7fdea3edea8db0157ce2e9da0e494e6f38f6d9356e64e6b369862\",\"git_blob\":\"d997829d072b74f1d0a25069efb1d075e2c7be52\"},{\"name\":\"inputs/original_provenance/identity_execution.json\",\"bytes\":968,\"sha256\":\"1aeb884178490c9eb854a0c7c20b0149cf7e392d75f72750d7208c55dfec2d79\",\"git_blob\":\"acad2e1b0c2a295631351d7220e81236ca082dcd\"},{\"name\":\"inputs/original_provenance/rational_execution.json\",\"bytes\":965,\"sha256\":\"d6b996a08525c58d4d3a1864418710d96d1092c0c616a8ac586ca8dd88065084\",\"git_blob\":\"ba5d9127dd208c5728c01a34009d5c5f8717bc27\"},{\"name\":\"inputs/original_provenance/media_acceptance.json\",\"bytes\":2317,\"sha256\":\"39ad3ad1d8ec7c90fdbe282b7dac92ab0c9accb6f3fd729c4c24d50593df579e\",\"git_blob\":\"946bf158aacadbe01f704c88167d139eae5c6d7c\"},{\"name\":\"inputs/functional/RESULT.json\",\"bytes\":13612,\"sha256\":\"f320ee2a51ed639efb2b0c3c8f3718a37b2ba4d41b3ad2a8bf57a677d96b22e6\",\"git_blob\":\"17a13e002473efb14c1f5b1dec9a4727fe9920b4\"},{\"name\":\"inputs/functional/MANIFEST.json\",\"bytes\":694,\"sha256\":\"47cb2d759c3f07dfb8a4b492d93cb148ace0ded2e8f100d77a37c8eea48c76a2\",\"git_blob\":\"8403dea908de11e04d68c8e6639ce9e7282fb094\"},{\"name\":\"inputs/functional/PROCESS_STATUS.original.json\",\"bytes\":734,\"sha256\":\"bbcf5158a81161c727e4eab85d5b99a14adbca0dad92bc7e169d97185b279fb3\",\"git_blob\":\"488770e0d5ac38a345c33a3984568bb0ef0c415f\"},{\"name\":\"INPUT.json\",\"bytes\":26943,\"sha256\":\"cca0c6835851bdd2c156183707f69e105a0ccb06c2a87a91558160ece026b00e\",\"git_blob\":\"7f805d59a8dd4bfe1198d05fb5f59de3b9d96800\"},{\"name\":\"PROCESS.json\",\"bytes\":17807,\"sha256\":\"be556a9c8914560f64b43e5e5dde17b7f0f296307281b8923d69d8f6b7aa04d0\",\"git_blob\":\"2a5c638269cceb147df8ac8f0a121513b2fa7bd6\"}],\"input\":{\"bytes\":26943,\"sha256\":\"cca0c6835851bdd2c156183707f69e105a0ccb06c2a87a91558160ece026b00e\",\"git_blob\":\"7f805d59a8dd4bfe1198d05fb5f59de3b9d96800\"},\"python\":{\"path\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python\",\"bytes\":8014048,\"sha256\":\"665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a\"},\"runner\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-v1/source/run_anchored_restoration.py\",\"argv\":[\"--input\",\"/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-v1/INPUT.json\",\"--input-sha256\",\"cca0c6835851bdd2c156183707f69e105a0ccb06c2a87a91558160ece026b00e\"],\"memory_max\":1073741824,\"memory_swap_max\":0,\"cpu_max\":\"100000 100000\",\"affinity\":[5],\"nice\":15,\"rlimit_cpu\":[189,190],\"service_runtime_max_seconds\":255,\"science_before_exec\":0}")
def need(ok,label):
    if not ok:raise ValueError(label)
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()}
def read_ascii(path,cap=16384):
    with open(path,"rb") as stream:raw=stream.read(cap+1)
    need(len(raw)<=cap,"bounded resource metadata")
    return raw.decode("ascii").strip()
def read_exact(path,expected,cap):
    need(path.is_absolute() and path.resolve(strict=True)==path,"canonical complete input path")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1
             and before.st_size==expected["bytes"] and before.st_size<=cap,"ordinary exact input")
        raw=stream.read(expected["bytes"]+1)
        after=os.fstat(stream.fileno())
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"unchanged complete input")
    actual=pin(raw);need(all(actual[k]==expected[k] for k in ("bytes","sha256","git_blob")),"full immutable input pin")
    return raw,actual
def main():
    os.umask(0o077)
    root=Path(SPEC["task_root"])
    need(root.is_dir() and root.resolve()==root,"exact staged task")
    need(not (root/"actual_one").exists() and not (root/"tmp").exists()
         and not (root/"ROOT_CARRIER_ADMISSION.json").exists(),"unique unused scientific task")
    resource.setrlimit(resource.RLIMIT_CPU,tuple(SPEC["rlimit_cpu"]))
    need(resource.getrlimit(resource.RLIMIT_AS)==(resource.RLIM_INFINITY,resource.RLIM_INFINITY),"no inherited address-space override")
    raw_cgroup=read_ascii("/proc/self/cgroup")
    memberships=[line[3:] for line in raw_cgroup.splitlines() if line.startswith("0::")]
    need(len(memberships)==1,"one unified cgroup v2 membership")
    rel=memberships[0]
    need(rel.startswith("/") and ".." not in Path(rel).parts and Path(rel).name==SPEC["unit"],"exact unique scientific unit")
    cg=Path("/sys/fs/cgroup"+rel)
    observed={name:read_ascii(cg/name) for name in ("memory.max","memory.swap.max","cpu.max","cpu.stat")}
    need(observed["memory.max"]==str(SPEC["memory_max"])
         and observed["memory.swap.max"]==str(SPEC["memory_swap_max"])
         and " ".join(observed["cpu.max"].split())==SPEC["cpu_max"],"actual fixed whole-cgroup memory and CPU envelope")
    affinity=sorted(os.sched_getaffinity(0));nice=os.getpriority(os.PRIO_PROCESS,0)
    need(affinity==SPEC["affinity"] and nice==SPEC["nice"],"actual frozen CPU5 and nice15")
    need(list(resource.getrlimit(resource.RLIMIT_CPU))==SPEC["rlimit_cpu"],"actual CPU limit")
    raw,stagepin=read_exact(root/"SOURCE_STAGE_RESULT.json",SPEC["stage"],65536)
    stage=json.loads(raw)
    need(stage["normal"] is True and stage["module_imports"]==stage["scientific_calls"]==0
         and stage["staged_files"]==43 and stage["staged_bytes"]==20388055,"normal complete inert stage")
    need([{k:r[k] for k in ("name","bytes","sha256","git_blob")} for r in stage["files"]]==SPEC["files"],"entire frozen stage cohort")
    verified=[]
    for row in SPEC["files"]:
        raw,got=read_exact(root/row["name"],row,8388608)
        verified.append({"name":row["name"],**got})
    interpreter=Path(os.path.realpath(SPEC["python"]["path"]))
    with interpreter.open("rb") as stream:raw=stream.read(SPEC["python"]["bytes"]+1)
    need(len(raw)==SPEC["python"]["bytes"] and hashlib.sha256(raw).hexdigest()==SPEC["python"]["sha256"],"existing exact Python interpreter bytes")
    (root/"tmp").mkdir(mode=0o700,exist_ok=False)
    record={"schema":"ROOT-anchored-real-preexec-admission.v1","normal":True,"stage":stagepin,
            "files":verified,"full_byte_checks":43,"full_bytes":20388055,
            "cgroup_membership":rel,"kernel_observed":observed,"cpu_affinity":affinity,"nice":nice,
            "RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
            "python":SPEC["python"],"runner":SPEC["runner"],"input":SPEC["input"],
            "monotonic_at_admission":time.monotonic(),"parent_cpu_before_exec":time.process_time(),
            "cgroup_CPU_before_exec_is_counted_by_coordinator":True,
            "RuntimeMaxSec_requested_not_measured_here":255,"project_imports_before_exec":0,
            "scientific_calls_before_exec":0}
    raw=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
    fd=os.open(root/"ROOT_CARRIER_ADMISSION.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    dfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(dfd)
    finally:os.close(dfd)
    print(json.dumps({"normal":True,"carrier_admission":pin(raw)},sort_keys=True),flush=True)
    python=SPEC["python"]["path"]
    os.execv(python,[python,"-I","-B","-u",SPEC["runner"],*SPEC["argv"]])
try:main()
except Exception as error:
    print(json.dumps({"schema":"ROOT-anchored-real-preexec-failure.v1","normal":False,
                      "error_type":type(error).__name__,"reason":str(error),"no_automatic_replay":True},sort_keys=True),
          file=sys.stderr,flush=True)
    raise
