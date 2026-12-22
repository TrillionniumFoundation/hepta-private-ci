import hashlib, json, os, pathlib, resource, stat, sys, time, traceback, zlib

START = time.monotonic()
ROOT = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-n8-originals-aggregate-transport-v1")
SOURCE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-policy-family-v1/actual_one")
FILE_LIMIT = 8 * 1024 * 1024
TOTAL_LIMIT = 16 * 1024 * 1024
JSON_LIMIT = 262144
MANIFEST_PIN = {"bytes":16262,"sha256":"674b09b38d5d67d89047529402b857d81362af91f789414920695257a2f9e3bc"}
FILES = json.loads(r'''[{"name":"anchor_metadata/00_TREE.json","bytes":108705,"sha256":"580b73ddbaad286f68005d96db3c65acd783304c1c9f9a88c5a6ae6daeea046a"},{"name":"anchor_metadata/01_TREE.json","bytes":108820,"sha256":"769e766eb3280578ddb4954757067e6d8b4c14d0c230d2909c415c85dcc75100"},{"name":"anchor_metadata/02_TREE.json","bytes":108735,"sha256":"506dcbbc9cf5cc6ac65584c701b34de7f5a41e58fb4296390bb14588f7374aaf"},{"name":"anchor_metadata/03_TREE.json","bytes":108655,"sha256":"dce4b425f7e1e3dc1777c3a72349a0a9f75eff0bf11207a900ccee9b830c66ba"},{"name":"anchor_metadata/04_TREE.json","bytes":108700,"sha256":"9bca852f7d1cfbfe6c340d1993d99e97845be59bf2ef2e4422a7143051879083"},{"name":"anchor_metadata/05_TREE.json","bytes":108412,"sha256":"12404c76f23bcf07f70e0d6135f358c9e78dfb9d0c49d1ff55db28433dbe1a49"},{"name":"anchor_metadata/06_TREE.json","bytes":108762,"sha256":"aad8379a4a5901c7fafd816359bd736ca83df94bdf6403bc27949f1312b8c49f"},{"name":"anchor_metadata/07_TREE.json","bytes":108628,"sha256":"4e8874f0545bb12f73be648a71d2fd15d389dd31effbaa5e4ccd77bff5a59555"},{"name":"CURRENT_N7_ANCHOR.json","bytes":4337,"sha256":"f189d7ee0690d80da64b642e0d030c52cac6c9cd3b3399e017074893e722d411"},{"name":"paths/zero/00-root_STOP.zip","bytes":57992,"sha256":"dd27fb89005b628a78b213071edf8ecccfd43e72bb95d6c18b8c90ff0fc36a20"},{"name":"paths/zero/00-first_0.zip","bytes":60901,"sha256":"7828eab529a66262652e7d94335bf2654d95d86d070447bab6b7c4971a21d802"},{"name":"paths/zero/00-first_1.zip","bytes":64185,"sha256":"24ad88509f1f9630221101010067e1db19422402dc86ee0ac5cc611dd64dd87c"},{"name":"paths/zero/00-first_2.zip","bytes":93060,"sha256":"56b4222da4c215ae7d8c26a9ea332f8cbe7784fb1bfb33d02abf6921a93a32be"},{"name":"paths/zero/00-first_3.zip","bytes":73627,"sha256":"2957c8eb221b2e9c28b3caa6ad0ef57c1a377ad33e39a6dd2ae1a860f11a2b86"},{"name":"paths/zero/00-second_0.zip","bytes":62644,"sha256":"c78017f1d1488728cde947d56e07873d9b775fd35717090a1f526b89cdf9ca19"},{"name":"paths/zero/00-second_1.zip","bytes":69192,"sha256":"c14f14a1ec5cb7522732fb221316c1816e00d1ec59a5a83991bd4e67110fdb75"},{"name":"paths/zero/00-second_2.zip","bytes":126955,"sha256":"249634907f90ddca41401a3888a49f786551c1e099579970704f71c31bea85b2"},{"name":"paths/zero/00-second_3.zip","bytes":88111,"sha256":"1f1c6cb965f491d65dd4759ea862a553dc98f356c85386d2aa9153595a330f87"},{"name":"paths/zero/01-root_STOP.zip","bytes":58044,"sha256":"9a5bc568b0adbe2c7aa04bbc73b34ea35fbd3bb8a1361e79059ba197e2f28a68"},{"name":"paths/zero/01-first_0.zip","bytes":61019,"sha256":"854ab6f6f04aea009baac9ddeb088ee4381c6ee157d688715471667179e5ba10"},{"name":"paths/zero/01-first_1.zip","bytes":64234,"sha256":"5660ab4640421c9dc3041ee6909d7ca994ed1984c8400c435b285962a55805bf"},{"name":"paths/zero/01-first_2.zip","bytes":93110,"sha256":"437bfd6f5ca4ea12284ca589f6e19ae4dfe6ec705b733e64948ecab33bf8c4ec"},{"name":"paths/zero/01-first_3.zip","bytes":73682,"sha256":"232baad219ccef765c030114b6a16796f87005d587535f882516857aaad3b87d"},{"name":"paths/zero/01-second_0.zip","bytes":62828,"sha256":"b1d3c06a197e8a90fc38846570c1f8474397056e6ff02e344f6cbce0726bdc29"},{"name":"paths/zero/01-second_1.zip","bytes":69244,"sha256":"afc95b15d5c40073db6f69fccc611e3549c71984f1bb9a49b86c7b59c0d32609"},{"name":"paths/zero/01-second_2.zip","bytes":127012,"sha256":"8b8a890e1f518674f86bca7583e73b35bd3882c259c1c3e4df7aed284bc85e84"},{"name":"paths/zero/01-second_3.zip","bytes":88170,"sha256":"62d65cbc437dc9456e6a0865852e7daf43662493db2b411c5a8ce16955a89a27"},{"name":"paths/zero/02-root_STOP.zip","bytes":58025,"sha256":"7bd2262e2d756a842dc8d46ed9dcb55309c577ac8721c8041bc15ee701a2ef35"},{"name":"paths/zero/02-first_0.zip","bytes":60982,"sha256":"d8469e6ae8f6ab41e85ae5ca3f90ea141637f4a7d8eba9ce9f40d6872ba35790"},{"name":"paths/zero/02-first_1.zip","bytes":64214,"sha256":"171aec6689dcaca11bb29b0d3b72f4ae907d2c49d00698ceb9b613a4dd4ac40d"},{"name":"paths/zero/02-first_2.zip","bytes":93095,"sha256":"6269f289d4a7eb2877aa4f35da201e4dc9f061f917bf6074a365129cb8b69b8f"},{"name":"paths/zero/02-first_3.zip","bytes":73665,"sha256":"3a8f1ea2b1872b68b01cdebc97d2cd63cf2251bc61f5746739e8d46244c2f514"},{"name":"paths/zero/02-second_0.zip","bytes":62773,"sha256":"6ac922c6d12e0e8482609d19efb6ecdfe8e9c1f4574a7f2733b47dcb34e45e7e"},{"name":"paths/zero/02-second_1.zip","bytes":69245,"sha256":"20470da444659b04ecb6ee99885326c78b7642f078ef3652f61638d8bef94c35"},{"name":"paths/zero/02-second_2.zip","bytes":126988,"sha256":"9c6345b9f585c2b94c9ca82b1db0b0689e20a1b90a73a19d5a3779c5aef75904"},{"name":"paths/zero/02-second_3.zip","bytes":88144,"sha256":"ff7ee396f38a612dfbde468fa754c9345ec9b60bfa62e4e7e464268a1426858c"},{"name":"paths/zero/03-root_STOP.zip","bytes":57975,"sha256":"a6bdeedce6236a3db25015904e84ef5d96a65b20e908d457391dd9344b76b41f"},{"name":"paths/zero/03-first_0.zip","bytes":60858,"sha256":"8305b2e1819c3168d7a40c57d767648417bfa1f2980810e081548b69004d39bf"},{"name":"paths/zero/03-first_1.zip","bytes":64165,"sha256":"74098503ca4a95cd60bb0a77fd183197c255176b416912fe1aaf50df9f0f7004"},{"name":"paths/zero/03-first_2.zip","bytes":93038,"sha256":"363b7d633c753d539a7f4b68b0dd2c1a5c3178fe0b7e42f1a5679eebf09cbbf3"},{"name":"paths/zero/03-first_3.zip","bytes":73614,"sha256":"875bef4a4eb0d895e999c80d6307d62228a2c0252eba0be826a5014234c57521"},{"name":"paths/zero/03-second_0.zip","bytes":62575,"sha256":"c85f6ac4d98b6f2a23e3620f1caf84cea43e46239cc697161e3435ff494ac063"},{"name":"paths/zero/03-second_1.zip","bytes":69177,"sha256":"e7cc88aab704d43e3d58fc6c89f521700e91f09ec80d7af95a0346113069c32f"},{"name":"paths/zero/03-second_2.zip","bytes":126935,"sha256":"6e3ba89631dda6737cd8a907e88e7dc134c415eaef053f5af485a8ed02378886"},{"name":"paths/zero/03-second_3.zip","bytes":88095,"sha256":"e5b64e617b2b040210710b68c25728252800b60a42e1b7ea93e86a6221cf2ee1"},{"name":"paths/zero/04-root_STOP.zip","bytes":58096,"sha256":"1ecf92cebf55451d59bad894229ad4e34eb890fdc36488e9bf0b5e26623fe604"},{"name":"paths/zero/04-first_0.zip","bytes":61100,"sha256":"82813366d09fed125bd3bc2bf00ffb787af9f6709919564496aa46bc1894ba6f"},{"name":"paths/zero/04-first_1.zip","bytes":64289,"sha256":"5f9e6ccc458ae059e992e41733a986dedfab53da64dd8f3bae80f734ab74bef8"},{"name":"paths/zero/04-first_2.zip","bytes":93163,"sha256":"366061bdd10220e402c96349a5f80a5813cd633b26181073ab7a368bb6a15018"},{"name":"paths/zero/04-first_3.zip","bytes":73735,"sha256":"80a0402c2d3c7d5db739f22dc1a94ecc73895f6daab830ab860025f736eb45bf"},{"name":"paths/zero/04-second_0.zip","bytes":62938,"sha256":"104bedc2eb0918ffd9880858b059a3d2b5a46ec0e4f25aed39e973278d373925"},{"name":"paths/zero/04-second_1.zip","bytes":69296,"sha256":"949af2700cc7bc24939dd226c17b1de22292f864533d2e5aed50c5bd88ecad81"},{"name":"paths/zero/04-second_2.zip","bytes":127061,"sha256":"ace4f19df74fd660532ad303ac80d23a0f1bf007fc4026e810961588cec2902b"},{"name":"paths/zero/04-second_3.zip","bytes":88214,"sha256":"0f167ebdd18d42f50acc5b686b664fd2f9f71707045fd5de666f6e083299e083"},{"name":"paths/zero/05-root_STOP.zip","bytes":58086,"sha256":"915a03a2215816f9d2452a716fff7a63b2ff21618f3d40a733bf01d2cefa0c62"},{"name":"paths/zero/05-first_0.zip","bytes":61085,"sha256":"584f72308a4472070b0c456de385121ebc82b527e05c565365058526ccd384b3"},{"name":"paths/zero/05-first_1.zip","bytes":64279,"sha256":"93ba8c397423462037ff7b2f199e0df1c403d4894ebaabf54b99818ff5fe95e0"},{"name":"paths/zero/05-first_2.zip","bytes":93156,"sha256":"93b43a43a19fc7c7c14446602168f73a77812567779fdd5bd0baeac7361e52c8"},{"name":"paths/zero/05-first_3.zip","bytes":73727,"sha256":"712ecce24cc6c8a160c02f2071f6486af96426a021a05caad876d9a7e3febc25"},{"name":"paths/zero/05-second_0.zip","bytes":62918,"sha256":"99460704906fa5597552c4fa2b360fe1a843da428c82970b4c1d720047f58d1a"},{"name":"paths/zero/05-second_1.zip","bytes":69306,"sha256":"90026eb48ad749b49793f9602786eaff2ad755d72d9198b5fb8d86af502a12ec"},{"name":"paths/zero/05-second_2.zip","bytes":127049,"sha256":"45a9503274641f9aae5b2d83c8413432a166a5debabee0194e9ea27c11e97d86"},{"name":"paths/zero/05-second_3.zip","bytes":88206,"sha256":"7ab5825bff4bf9eda3dda8712a900189a5a29d75ab6effa52647a50ab0efea16"},{"name":"paths/zero/06-root_STOP.zip","bytes":58040,"sha256":"2ddf705afcfd1c3293a8c2a77c66e19a87012f520c5e285c91e33cbd5e1f1ac1"},{"name":"paths/zero/06-first_0.zip","bytes":60996,"sha256":"bfced32217f45e925eeaa6bcbd64f3d362d62b06824050f87b1f2ea206a694ce"},{"name":"paths/zero/06-first_1.zip","bytes":64231,"sha256":"1ffd9ea8e55c2cd1eca897960ec27acad13c85ce6e54ad0966c4391c969c623a"},{"name":"paths/zero/06-first_2.zip","bytes":93108,"sha256":"9021609afd0bc0104bd53d1d622ef9a2bcbf8536b449c4e743bf545675aebdec"},{"name":"paths/zero/06-first_3.zip","bytes":73675,"sha256":"c9d0fad6b2a829f5b89a82bb53b42b8ac861fa1450aa17176e58874073a526cc"},{"name":"paths/zero/06-second_0.zip","bytes":62786,"sha256":"9dfb30dd9ad4f62a0b12f2a51bfc006596ff65ec0439d28cac6db40bb4db4f09"},{"name":"paths/zero/06-second_1.zip","bytes":69239,"sha256":"a95ef99782b2681137a5e4e7ab86dfd92eba2fc1ec6427b7a795016cf1c7ad6f"},{"name":"paths/zero/06-second_2.zip","bytes":126999,"sha256":"251f2c1147822aff7ebf58fdc120c9dbf4972558d32108711ae53d707f7aa3cf"},{"name":"paths/zero/06-second_3.zip","bytes":88155,"sha256":"ef8f07f6dd997dfc2ccb84c3236be933e4b251da3ea2875f9b7f7359f1c006a4"},{"name":"paths/zero/07-root_STOP.zip","bytes":58003,"sha256":"3c04543d7e75cd385bc105964b59b32de4078d66b0fe0b982fb7ead061b77aae"},{"name":"paths/zero/07-first_0.zip","bytes":60925,"sha256":"e338b3d790747dd1b6fda7119f4a3b5b7bc080a32f29096ec57cd031749bdeec"},{"name":"paths/zero/07-first_1.zip","bytes":64193,"sha256":"f73eb2f8965cc4b3ee317087c231ef97d7ba0ad1a0133624823089845b91a61b"},{"name":"paths/zero/07-first_2.zip","bytes":93072,"sha256":"467536eab2b88041b4b42299d071e29d132c13994e3159ff54586d1582e067d0"},{"name":"paths/zero/07-first_3.zip","bytes":73623,"sha256":"71c60dabfc9e1afa67bb82f5fca74486255d3f58b40e9f063e6f450856604440"},{"name":"paths/zero/07-second_0.zip","bytes":62681,"sha256":"cfa0406868890a6a32b64e0df4ddc0eab5e5b61fa8ac3db941c96fd1dabdb140"},{"name":"paths/zero/07-second_1.zip","bytes":69200,"sha256":"e42555c7528b32b27e0aedb4dfbf36d108257e1018892a9ceb99f07cb49b3804"},{"name":"paths/zero/07-second_2.zip","bytes":126967,"sha256":"1ed9ac908e0e2c1161c9ff24d53de40a85e0f24b884d6c2d61b93f62246f216e"},{"name":"paths/zero/07-second_3.zip","bytes":88123,"sha256":"a56c5367197009498b34e51dde4a8838fb9fd18c72a2907f987c25f8c0e10f19"},{"name":"paths/zero/SUMMARY.json","bytes":84120,"sha256":"296b0498efa87ba50492a95f0fc04cd3e9ddb8312e452bbb07923f6b5c856a2a"},{"name":"guards/zero.json","bytes":202,"sha256":"0dd169b385e2f3938a2440fb8177e77c06a264c56cefa8578ffb899ea82a0a4a"},{"name":"endpoints/zero.json","bytes":5030,"sha256":"53339f4366257b7d4b70d2e6ac7eb61640145552dc305fccb547a05a5c3298c7"},{"name":"solver_request/INPUT.json","bytes":4445,"sha256":"5e538b5807dce41e67c384736cf50b17528686974fad8526c3d280d9b8466168"},{"name":"solver.stdout.log","bytes":268,"sha256":"34bd4e7dff737572bfbbeeea2266b4f0b579394be179da0fc547511d98a30b98"},{"name":"SOLVER_CHILD_EXIT.json","bytes":641,"sha256":"0e4db0484e0fa556b0486162579b801258ac487db43414711d2588ecff34a7e1"},{"name":"solver_child/NUMERICAL_ENVIRONMENT.json","bytes":1320,"sha256":"6a70960037a6a32f36506d6fbd72089dbc0b35db1963d3d8b602b5f0ec5e81b8"},{"name":"solver_child/joint_catalog_winner_TARGET.json","bytes":141879,"sha256":"6cfcde516561b79554595790554fc30cc90c0f3acb6993d852a63e60f10063e8"},{"name":"solver_child/joint_catalog_winner_RESULT.json","bytes":1768,"sha256":"72b183209f91a9f0ccfa0291b89800fcdf6b3b47cd59bafa1fa369b44c1ed632"},{"name":"solver_child/mean_preferred_witness_TARGET.json","bytes":142297,"sha256":"34a4adffabf097c5f6b1a720d0125e7cf918d49ec5d6a83c2f141603c74b24cb"},{"name":"solver_child/mean_preferred_witness_RESULT.json","bytes":1753,"sha256":"40bd721b7daf4fcc8a6fd7eb97dfd480790f4695e5b23d7a810dcbe695e0e56d"},{"name":"solver_child/ndu_preferred_witness_TARGET.json","bytes":141895,"sha256":"b5235fcd68a5335211704adf4767da5e827a9a59788c817339a541859286c7be"},{"name":"solver_child/ndu_preferred_witness_RESULT.json","bytes":1772,"sha256":"92efe81c0485256548cb42d13a41be09889e133f25730a4f66457697d3285deb"},{"name":"solver_child/resource_catalog_tie_reference_TARGET.json","bytes":143056,"sha256":"614eff8fe9eed2f3b5fa51dc781e7bc7fcacee705de436c3c8350e6a09ec3f64"},{"name":"solver_child/resource_catalog_tie_reference_RESULT.json","bytes":1778,"sha256":"82e459c5d58724542c5cff642b0656d68426f1f363f770a780f59bfa75640fa4"},{"name":"solver_child/RESULT.json","bytes":5248,"sha256":"87acd38bb12f3604adf037171df44431398a8625415d777cb77b9ad338004148"},{"name":"solver_child/MANIFEST.json","bytes":1720,"sha256":"7bbd2a7323285cdb9c829ed1d6fb6399512b02d7fa98fc3677ad5b13b78e8320"},{"name":"attempts/joint_catalog_winner.json","bytes":362,"sha256":"af47f2392b8beab166d8d8eb306f9132052ee69bdd58d23a7d41ced240f0353f"},{"name":"attempts/mean_preferred_witness.json","bytes":366,"sha256":"085d92a1d759793293a92526721098c5f45f8d280e5bffe2d720896f28f950f4"},{"name":"attempts/ndu_preferred_witness.json","bytes":364,"sha256":"1cd33d2b4d677b1825789e9e68d7700638473aa4912359ca9e424686fb1737c2"},{"name":"attempts/resource_catalog_tie_reference.json","bytes":382,"sha256":"acd8b4a992b7beea0ff680f5e37612d7ada53aae1d4feebb527a1e3a48b9bd2e"},{"name":"TRAIN_SELECTION_FROZEN.json","bytes":952,"sha256":"320c26b60c991a2e69ee9eaeefdc6eea440363cd091ebb43b8fcdf1b102e7304"},{"name":"ACTUAL_OPERATION_COUNTS.json","bytes":7069,"sha256":"f12b3484fa16315fdb777fc987e2fdde4b7f06157edf94f0200f339846eb674e"},{"name":"RUNTIME.json","bytes":9513,"sha256":"45cf8c62ab42702c0e64c0fda17130c9aa08ec9fc17c839fad874848962fc4ea"},{"name":"RESULT.json","bytes":10223,"sha256":"533ff6219c36878499d79708f595f7acec1cc536684ddcebf473ee5560884f7e"}]''')
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024, 128 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_CPU, (24, 25))
resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def deadline():
    need(time.monotonic() - START < 24, "fixed 24s work deadline")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    header = ("blob " + str(len(raw)) + "\0").encode("ascii")
    git = hashlib.sha1()
    git.update(header)
    git.update(raw)
    return {"bytes":len(raw), "sha256":sha(raw), "git_blob":git.hexdigest()}

def stamp(s):
    return {key:str(getattr(s, key)) for key in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
        "st_size", "st_mtime_ns", "st_ctime_ns")}

def read_stable(path, expected):
    deadline()
    need(path.is_absolute() and path.resolve(strict=True) == path, "no symlink source components")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode), "ordinary regular input")
        need(0 <= before.st_size <= FILE_LIMIT and before.st_size == expected["bytes"], "whole input size")
        need(stamp(path.lstat()) == stamp(before), "opened input identity")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(expected["bytes"] + 1)
        after = os.fstat(fd)
        need(stamp(before) == stamp(after) == stamp(path.lstat()), "input changed during full read")
        need(len(raw) == expected["bytes"] and sha(raw) == expected["sha256"], "whole input SHA")
        return raw, stamp(before)
    finally:
        os.close(fd)

need(len(FILES) == 106 and len({x["name"] for x in FILES}) == 106, "exact106 files")
for entry in FILES:
    relative = pathlib.PurePosixPath(entry["name"])
    need(not relative.is_absolute() and str(relative) == entry["name"] and all(x not in ("", ".", "..") for x in relative.parts), "ordinary relative path")
need(sum(x["bytes"] for x in FILES) == 7159470, "fixed complete byte count")
ORIGINAL_TOTAL = sum(x["bytes"] for x in FILES)
need(ORIGINAL_TOTAL <= TOTAL_LIMIT and all(0 <= x["bytes"] <= FILE_LIMIT for x in FILES), "fixed aggregate input cap")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh output root")
ROOT.mkdir(mode=0o700)
need(ROOT.resolve(strict=True) == ROOT and stat.S_ISDIR(ROOT.lstat().st_mode), "owned output root")
records = []
result = {
    "schema":"n8-originals-aggregate-fixed-deflate-readonly-transport.v1", "status":"failed",
    "source_root":str(SOURCE), "output_root":str(ROOT),
    "source_manifest_git_blob":"50eccd0d318f7391aa3c7cc78b13b9702c7e6681",
    "source_manifest_pin":MANIFEST_PIN,
    "codec":"raw-deflate-fixed-or-stored-v1",
    "compression":{"level":9,"wbits":-15,"strategy":"Z_FIXED","memLevel":8},
    "zlib_runtime_version":zlib.ZLIB_RUNTIME_VERSION,
    "max_original_file_bytes":FILE_LIMIT, "max_original_total_bytes":TOTAL_LIMIT,
    "actual_original_total_bytes":ORIGINAL_TOTAL,
    "output_payload_cap_bytes":ORIGINAL_TOTAL, "output_json_cap_bytes":JSON_LIMIT,
    "original_write_calls":0, "source_post_verified":False, "model_executions":0, "files":records,
}
exit_code = 1
try:
    manifest_raw, manifest_before = read_stable(SOURCE / "MANIFEST.json", MANIFEST_PIN)
    manifest = json.loads(manifest_raw)
    current = {x["name"]:x for x in manifest["files"]}
    need(all(current.get(x["name"]) == x for x in FILES), "all106 complete actual native manifest tuples")
    before = {}
    chunks = []
    offset = 0
    for expected in FILES:
        body, original_stat = read_stable(SOURCE / expected["name"], expected)
        before[expected["name"]] = original_stat
        records.append({"source_name":expected["name"], "offset":offset, "original":pin(body), "source_pre":original_stat})
        chunks.append(body)
        offset += len(body)
    need(offset == ORIGINAL_TOTAL, "complete concatenated size")
    raw = b"".join(chunks)
    del chunks
    compressor = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=-15, memLevel=8, strategy=zlib.Z_FIXED)
    encoded = compressor.compress(raw) + compressor.flush(zlib.Z_FINISH)
    deadline()
    need(len(encoded) <= len(raw), "beneficial bounded transport")
    need(zlib.decompress(encoded, wbits=-15) == raw, "complete stdlib roundtrip")
    transport_pin = pin(encoded)
    output = ROOT / "payload.deflate"
    with output.open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    checked, output_stat = read_stable(output, transport_pin)
    need(checked == encoded, "complete aggregate transport readback")
    result["aggregate_original"] = pin(raw)
    result["aggregate_transport"] = {"name":"payload.deflate", **transport_pin}
    result["transport_stat"] = output_stat
    result["stdlib_roundtrip_equal"] = True
    for expected, row in zip(FILES, records):
        again, after = read_stable(SOURCE / expected["name"], expected)
        need(after == before[expected["name"]], "original stat changed after compression")
        need(pin(again) == row["original"], "complete original identity changed after compression")
        row["source_post"] = after
        row["source_pre_post_equal"] = True
    after_manifest, manifest_after = read_stable(SOURCE / "MANIFEST.json", MANIFEST_PIN)
    need(after_manifest == manifest_raw and manifest_after == manifest_before, "actual N8 manifest pre/post identity")
    need(len(records) == 106, "complete transport menu")
    result.update(status="complete", source_post_verified=True,
                  source_manifest_pre=manifest_before, source_manifest_post=manifest_after)
    exit_code = 0
except Exception as error:
    result["error"] = {"type":type(error).__name__, "message":str(error)[:2048],
                       "traceback":traceback.format_exc()[-4096:]}
finally:
    own = list(ROOT.iterdir())
    need(all(x.name == "payload.deflate" and
             stat.S_ISREG(x.lstat().st_mode) and not x.is_symlink() for x in own),
         "only fresh transport files")
    total_written = sum(x.stat().st_size for x in own)
    need(total_written <= ORIGINAL_TOTAL, "total new payload bound")
    result.update(exit_code=exit_code, output_payload_bytes=total_written,
                  process_cpu_seconds_before_publication=time.process_time(),
                  elapsed_seconds_before_publication=time.monotonic()-START)
    output_json = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    need(len(output_json) <= JSON_LIMIT, "small metadata cap")
    result_path = ROOT / "TRANSPORT.json"
    with result_path.open("xb") as stream:
        stream.write(output_json)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"schema":"n8-originals-aggregate-fixed-transport-publication.v1",
        "status":result["status"], "exit_code":exit_code,
        "manifest":{"path":str(result_path), **pin(output_json)},
        "output_payload_bytes":total_written,
        "original_total_bytes":ORIGINAL_TOTAL}), flush=True)
raise SystemExit(exit_code)
