"""Derive six complete objects from the authenticated 178-member input ZIP."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import zipfile
from pack_inputs import canonical, create_json, read_pinned, require, sync_directory

def digest_file(path, work, key):
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
            count += len(block)
            work[key] = work.get(key, 0) + len(block)
    return {"bytes":count, "sha256":digest.hexdigest()}

def member_bytes(bundle, item, work):
    info = bundle.getinfo(item["path"])
    require(info.file_size == item["bytes"] <= 16*1024*1024, "member size bound")
    with bundle.open(info) as handle:
        data = handle.read(item["bytes"]+1)
    work["source_member_bytes_read"] = work.get("source_member_bytes_read", 0) + len(data)
    work["source_member_hash_checks"] = work.get("source_member_hash_checks", 0) + 1
    require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
            "source member identity mismatch")
    return data

def derive(archive, source_manifest, output, contract):
    started, cpu = time.monotonic(), time.process_time()
    work, owned = {}, None
    try:
        output.mkdir(mode=0o700, exist_ok=False)
        st = output.stat(follow_symlinks=False)
        owned = (st.st_dev, st.st_ino)
        sync_directory(output.parent)
        manifest = json.loads(read_pinned(source_manifest, contract["source_manifest"], work))
        require({k:manifest["archive"][k] for k in ("bytes","sha256")} ==
                contract["source_archive"], "archive pin differs from source manifest")
        members = [{k:x[k] for k in ("path","bytes","sha256")} for x in manifest["members"]]
        names = [canonical(x["path"]) for x in members]
        require(len(names) == len(set(names)) == contract["expected_members"], "member set")
        require(sum(x["bytes"] for x in members) == contract["expected_total_member_bytes"],
                "member total bytes")
        by_name = {x["path"]:x for x in members}
        whole = {canonical(x["member"]):canonical(x["object"]) for x in contract["whole_members"]}
        require(len(whole) == len(contract["whole_members"]) and set(whole) <= set(names),
                "whole-object source membership")
        remainder = [x for x in members if x["path"] not in whole]
        other_name = canonical(contract["remainder_object"])
        require(len(remainder) == contract["expected_remainder_members"], "remainder count")
        require(len(set(whole.values()) | {other_name}) == contract["expected_object_count"] ==
                len(whole)+1, "object names")
        fd = os.open(archive, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        objects, coverage = [], []
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(source.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_size == contract["source_archive"]["bytes"],
                    "source archive size/type")
            digest, count = hashlib.sha256(), 0
            for block in iter(lambda:source.read(1<<20), b""):
                count += len(block)
                work["source_archive_bytes_hashed"] = count
                digest.update(block)
            require(count == contract["source_archive"]["bytes"] and
                    digest.hexdigest() == contract["source_archive"]["sha256"], "source archive hash")
            source.seek(0)
            with zipfile.ZipFile(source) as bundle:
                require(bundle.namelist() == names, "archive complete membership/order")
                require(all(not x.flag_bits & 1 and not stat.S_ISLNK(x.external_attr>>16)
                            for x in bundle.infolist()), "unsafe archive member")
                for member, object_name in whole.items():
                    item = by_name[member]
                    data = member_bytes(bundle, item, work)
                    path = output/object_name
                    with path.open("xb") as target:
                        target.write(data)
                        target.flush()
                        os.fsync(target.fileno())
                    check = digest_file(path, work, "object_readback_bytes")
                    require(check == {k:item[k] for k in ("bytes","sha256")}, "whole object readback")
                    objects.append(dict(name=object_name, kind="whole_original_file", **check))
                    coverage.append(dict(item, object=object_name, zip_member=None))
                    work["whole_files_completed"] = len(objects)
                with (output/other_name).open("xb") as target:
                    with zipfile.ZipFile(target,"w",allowZip64=False) as rest:
                        for item in remainder:
                            data = member_bytes(bundle, item, work)
                            entry = zipfile.ZipInfo(item["path"],(1980,1,1,0,0,0))
                            entry.create_system = 3
                            entry.external_attr = (stat.S_IFREG|0o600)<<16
                            rest.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
                            coverage.append(dict(item,object=other_name,zip_member=item["path"]))
                            work["remainder_members_written"] = work.get("remainder_members_written",0)+1
                    target.flush()
                    os.fsync(target.fileno())
        with zipfile.ZipFile(output/other_name) as rest:
            require(rest.namelist() == [x["path"] for x in remainder], "remainder member order")
            for item in remainder:
                info = rest.getinfo(item["path"])
                with rest.open(info) as handle:
                    data = handle.read(item["bytes"]+1)
                work["remainder_readback_bytes"] = work.get("remainder_readback_bytes",0)+len(data)
                work["remainder_readback_hash_checks"] = work.get("remainder_readback_hash_checks",0)+1
                require(info.file_size == len(data) == item["bytes"] and
                        hashlib.sha256(data).hexdigest() == item["sha256"], "remainder readback")
        objects.append(dict(name=other_name,kind="zip_of_complete_original_members",
            **digest_file(output/other_name,work,"object_readback_bytes")))
        require(sorted(x["path"] for x in coverage) == sorted(names), "coverage is not exact/disjoint")
        eligible = all(x["bytes"] <= contract["profile_max_file_bytes"] for x in objects)
        result = dict(schema="hepta-renewal-six-complete-objects-result-v1",
            status="COMPLETE_OBJECTS_WITHIN_FILE_LIMIT" if eligible else "COMPLETE_OBJECTS_EXCEED_FILE_LIMIT",
            file_limit_eligible=eligible, not_a_job_admission=True, objects=objects, coverage=coverage,
            total_original_member_bytes=sum(x["bytes"] for x in members),
            total_object_bytes=sum(x["bytes"] for x in objects), contract=contract, work=work,
            cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,
            model_forwards=0,gradient_steps=0,solver_calls=0,network_calls=0)
        create_json(output/"OBJECTS_MANIFEST.json",result)
        return result
    except BaseException as failure:
        if owned is not None:
            try:
                current=output.stat(follow_symlinks=False)
                if (current.st_dev,current.st_ino)==owned and stat.S_ISDIR(current.st_mode):
                    create_json(output/"DERIVATION_FAILURE.json",dict(
                        status="FAILED_OWNED_DERIVATION_PRESERVED",error=repr(failure),work=work,
                        cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started))
            except Exception:
                pass
        raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","manifest","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    root=Path(__file__).parent
    contract=json.loads((root/"DERIVE_CONTRACT.json").read_bytes())
    require(hashlib.sha256((root/"pack_inputs.py").read_bytes()).hexdigest()==
            contract["source_pack_sha256"],"pinned pack helper mismatch")
    require(hashlib.sha256(Path(__file__).read_bytes()).hexdigest()==contract["source_sha256"],
            "derivation source mismatch")
    result=derive(args.archive,args.manifest,args.output,contract)
    print(json.dumps({k:result[k] for k in ("status","file_limit_eligible","objects",
        "total_original_member_bytes","total_object_bytes","work","cpu_seconds","wall_seconds")},
        sort_keys=True))

if __name__=="__main__":
    main()
