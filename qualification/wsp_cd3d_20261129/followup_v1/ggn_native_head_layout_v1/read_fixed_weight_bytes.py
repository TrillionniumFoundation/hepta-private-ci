"""Read two fixed, historical GGN/native weight views. Byte extraction only."""
import ast, base64, hashlib, io, json, os, pathlib, resource, signal, stat, struct, sys, time, zipfile
started = time.monotonic()
resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(15)
def require(ok, message):
    if not ok:
        raise ValueError(message)
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def read_fixed(path, size, sha):
    p = pathlib.Path(path)
    require(p.is_absolute() and p.resolve(strict=True) == p, "fixed canonical path required")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        require(stat.S_ISREG(a.st_mode) and a.st_size == size, "fixed regular byte size required")
        raw = bytearray()
        while len(raw) < size:
            part = os.read(fd, min(65536, size - len(raw)))
            require(bool(part), "short read")
            raw.extend(part)
        require(os.read(fd, 1) == b"", "file grew")
        b = os.fstat(fd)
        c = os.stat(p, follow_symlinks=False)
        key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mode, x.st_nlink, x.st_mtime_ns, x.st_ctime_ns)
        require(key(a) == key(b) == key(c), "input changed during read")
    finally:
        os.close(fd)
    raw = bytes(raw)
    require(digest(raw) == sha, "whole input SHA mismatch")
    return raw, {"path":str(p),"bytes":size,"sha256":sha,"stable_same_descriptor":True,
                 "link_count_observed":a.st_nlink,"read_only":True}
def no_duplicate(items):
    result = {}
    for k,v in items:
        require(k not in result, "duplicate header key")
        result[k] = v
    return result
require(len(sys.argv) == 2 and sys.argv[1] in ("parent", "w0"), "one fixed byte view required")
mode = sys.argv[1]
if mode == "parent":
    raw, parent = read_fixed("/home/qian-qi/wsp-runtime-cd3d-20261128/runtime_avtext_resume_v4/runtime_parent_view_recovered_v1/parent.safetensors",3262764,"255031c5ddab84733967a3dc595c6075dbfce0e4b1f912e50e03b311c466b94b")
    header_size = struct.unpack("<Q",raw[:8])[0]
    require(0 < header_size <= 65536 and 8 + header_size < len(raw), "bounded safetensors header")
    header_raw = raw[8:8+header_size]
    header = json.loads(header_raw,object_pairs_hook=no_duplicate)
    require(type(header) is dict, "header object required")
    tensor = header["out.1.weight"]
    require(tensor["dtype"] == "F32" and tensor["shape"] == [256,96], "native head descriptor")
    lo,hi = tensor["data_offsets"]
    require(type(lo) is int and type(hi) is int and 0 <= lo < hi <= len(raw)-8-header_size and hi-lo == 98304,"head range")
    payload = raw[8+header_size+lo:8+header_size+hi]
    evidence = {"container":parent,"header_bytes":header_size,"header_sha256":digest(header_raw),
                "header":header,"tensor_name":"out.1.weight","tensor_descriptor":tensor,
                "absolute_byte_range":[8+header_size+lo,8+header_size+hi],"shape":[256,96],
                "words":24576,"dtype":"<f4","fortran_order":False}
else:
    raw, parent = read_fixed("/home/qq/.local/share/hepta-research/hcsn-rls-edit-1140569/run/137/basis.npz",2319209,"af7f96eaf1e3de6cb997678fea34be8d05e77ac2d0f4fc6074d9daeb6c93cfd2")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        matching = [i for i in z.infolist() if i.filename == "W0.npy"]
        require(len(matching) == 1 and matching[0].file_size == 98432 and not matching[0].is_dir(),"exact W0 member")
        member = z.read(matching[0])
    require(len(member) == 98432 and digest(member) == "643cf5693d0cecc6c1c52c68fe19b3fb41cdbf49005338f7b5e0e023e557653c","whole NPY SHA")
    require(member[:6] == b"\x93NUMPY" and member[6:8] == b"\x01\x00","fixed NPY v1")
    n = struct.unpack("<H",member[8:10])[0]
    require(0 < n <= 4096 and 10+n == 128,"fixed NPY header boundary")
    descriptor = ast.literal_eval(member[10:10+n].decode("ascii"))
    require(descriptor == {"descr":"<f4","fortran_order":False,"shape":(96,256)},"exact W0 descriptor")
    payload = member[10+n:]
    require(len(payload) == 98304 and digest(payload) == "ce4f5c1d22af0c249530d38bba2fd6505e0a7f6b45bd415d7a7da8f7df350dc6","W0 numeric SHA")
    evidence = {"container":parent,"member":"W0.npy","npy_bytes":len(member),"npy_sha256":digest(member),
                "npy_header_bytes":10+n,"shape":[96,256],"words":24576,"dtype":"<f4","fortran_order":False,
                "other_members_decoded":0,"labels_decoded":0}
signal.alarm(0)
usage = resource.getrusage(resource.RUSAGE_SELF)
result = {"schema":"hepta.ggn-native-head-fixed-byte-read.v1","status":"PASS_BYTES_ONLY",
          "mode":mode,"evidence":evidence,"payload_bytes":len(payload),"payload_sha256":digest(payload),
          "payload_base64":base64.b64encode(payload).decode("ascii"),"model_forwards":0,
          "weight_writes":0,"gradient_steps":0,"numpy_or_torch_imports":0,
          "python_version":sys.version,"wall_seconds_before_stdout":time.monotonic()-started,
          "cpu_seconds":usage.ru_utime+usage.ru_stime,"peak_rss_kib":usage.ru_maxrss,
          "stdout_publication_and_pty_receipt_not_in_internal_wall":True}
print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
