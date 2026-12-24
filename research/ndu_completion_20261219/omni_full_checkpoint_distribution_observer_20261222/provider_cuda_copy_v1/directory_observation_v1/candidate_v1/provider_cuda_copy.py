"""One provider CUDA file, admitted only as a fixed official-wheel byte duplicate."""
import hashlib
import os
from pathlib import Path
import re
import stat
import struct
import time

NAME, VERSION = "nvidia-cuda-runtime", "13.0.96"
PROVIDER = "/usr/local/cuda-13.0/targets/x86_64-linux/lib/libcudart.so.13.0.96"
BASE = "/usr/local/lib/python3.13/dist-packages"
MEMBER = "nvidia/cu13/lib/libcudart.so.13"
REFERENCE = BASE + "/" + MEMBER
IDENTITY = {"bytes": 704288, "sha256":
    "96c42e418cec19054186b9429c321603cc190bf26a18104e19408117a2a817b0"}
WHEEL = {"name": NAME, "version": VERSION, "bytes": 2243632, "size": 2243632,
    "filename": "nvidia_cuda_runtime-13.0.96-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
    "url": "https://files.pythonhosted.org/packages/2e/24/d1558f3b68b1d26e706813b1d10aa1d785e4698c425af8db8edc3dced472/nvidia_cuda_runtime-13.0.96-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
    "sha256": "7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548",
    "record_name": "nvidia_cuda_runtime-13.0.96.dist-info/RECORD",
    "record_bytes": 9697, "record_members": 99,
    "record_sha256": "34c7a65651597fd8a376b049b69bb26db399a9ea443a7a142ccd34f5a10f79c4"}
READ_CAP, MAX_READS = 65536, 1024


def need(ok, rule):
    if not ok:
        raise ValueError("provider_cuda_" + rule)


def clock(deadline):
    need(time.monotonic() < deadline, "deadline")


def node(st):
    return {"dev": st.st_dev, "inode": st.st_ino, "mode": st.st_mode,
            "uid": st.st_uid, "gid": st.st_gid, "links": st.st_nlink,
            "bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns}


def directory(st):
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022,
         "root_owned_nonwritable_directory")
    return {"dev": st.st_dev, "inode": st.st_ino, "mode": st.st_mode,
            "uid": st.st_uid, "gid": st.st_gid}


def observed_directory(st, path, phase, observation):
    # Save returned stat before the unchanged predicate can reject it.
    observation["directory_check"] = {"path": str(path), "phase": phase, "stat": node(st)}
    return directory(st)


def read_fixed(filename, deadline, observation):
    need(filename in (PROVIDER, REFERENCE) and str(Path(filename)) == filename, "exact_path")
    clock(deadline)
    parts = Path(filename).parts
    need(parts[0] == "/" and 2 <= len(parts) <= 16, "path_depth")
    descriptors, chain, fd, first_error = [], [], None, None
    observation.update(path=filename, stage="open_components", chain=chain)
    try:
        parent = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        descriptors.append(parent)
        chain.append({"path": "/", "stat": observed_directory(os.fstat(parent), "/", "open", observation)})
        prefix = Path("/")
        for part in parts[1:-1]:
            clock(deadline)
            parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                             dir_fd=parent)
            descriptors.append(parent)
            prefix /= part
            chain.append({"path": str(prefix), "stat": observed_directory(os.fstat(parent), prefix, "open", observation)})
        before = node(os.stat(parts[-1], dir_fd=parent, follow_symlinks=False))
        observation.update(stage="file_metadata", stat=before)
        need(stat.S_ISREG(before["mode"]) and before["uid"] == 0 and
             before["links"] == 1 and not before["mode"] & 0o022, "ordinary_single_link_root_owned_file")
        need(before["bytes"] == IDENTITY["bytes"], "fixed_extent")
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
                     dir_fd=parent)
        need(node(os.fstat(fd)) == before, "file_changed_before_open")
        chunks, total, reads, eof = [], 0, 0, False
        observation["stage"] = "full_byte_read"
        for _ in range(MAX_READS):
            clock(deadline)
            block = os.read(fd, min(READ_CAP, IDENTITY["bytes"] + 1 - total))
            reads += 1
            clock(deadline)
            if not block:
                eof = True
                break
            total += len(block)
            need(total <= IDENTITY["bytes"], "read_extent_bound")
            chunks.append(block)
        need(eof and total == IDENTITY["bytes"], "complete_bounded_read")
        body = b"".join(chunks)
        actual = {"bytes": total, "sha256": hashlib.sha256(body).hexdigest()}
        observation.update(identity=actual, reads=reads, eof=eof, stage="readback_identity")
        need(node(os.fstat(fd)) == before, "file_changed_during_read")
        need(Path(filename).resolve(strict=True) == Path(filename), "canonical_nonlink_path")
        for item in chain:
            clock(deadline)
            need(observed_directory(os.lstat(item["path"]), item["path"], "recheck", observation) ==
                 item["stat"], "directory_path_changed")
        need(node(os.lstat(filename)) == before, "file_path_changed")
        need(actual == IDENTITY, "fixed_official_member_bytes")
        clock(deadline)
        observation["stage"] = "verified"
        return body, {"path": filename, "identity": actual, "stat": before, "parents": chain}
    except BaseException as error:
        first_error = error
        raise
    finally:
        errors = []
        for descriptor in ([fd] if fd is not None else []) + list(reversed(descriptors)):
            try:
                os.close(descriptor)
            except BaseException as error:
                errors.append({"type": type(error).__name__, "message": str(error)})
        observation["descriptors_closed"] = not errors
        if errors:
            observation["close_errors"] = errors
            if first_error is not None:
                first_error.add_note("provider_cuda_close_errors: " + repr(errors))
            else:
                raise RuntimeError("provider_cuda_descriptor_close_failed: " + repr(errors))


def elf(body):
    need(len(body) == IDENTITY["bytes"] and body[:7] == b"\x7fELF\x02\x01\x01", "elf64_little_endian")
    h = struct.unpack_from("<HHIQQQIHHHHHH", body, 16)
    kind, machine, version, entry, phoff, shoff, flags, ehsize, phsize, phnum, shsize, shnum, shstr = h
    need((kind, machine, version, ehsize, phsize) == (3, 62, 1, 64, 56) and
         0 < phnum <= 128 and 64 <= phoff and phoff + phnum * phsize <= len(body), "elf_header")
    need(shnum == 0 or (shsize == 64 and shoff >= 64 and shoff + shnum * shsize <= len(body)
         and shstr < shnum), "elf_section_extent")
    loads = []
    for i in range(phnum):
        ptype, pflags, offset, vaddr, paddr, size, memory, alignment = struct.unpack_from(
            "<IIQQQQQQ", body, phoff + i * phsize)
        if ptype == 1:
            need(pflags <= 7 and not (pflags & 1 and pflags & 2) and size <= memory and
                 offset + size <= len(body) and vaddr + memory < 1 << 64, "elf_load_extent")
            loads.append({"flags": pflags, "offset": offset, "filesz": size, "memsz": memory})
    need(loads and any(p["flags"] & 1 for p in loads), "elf_executable_load")
    return {"class": 64, "data": "little", "type": "ET_DYN", "machine": "EM_X86_64",
            "program_headers": phnum, "load_segments": loads, "executed": False}


def mappings(regions, observed):
    need(type(regions) is list and 0 < len(regions) <= 64, "mapped_region_count")
    executable = False
    for row in regions:
        need(type(row) is list and len(row) == 5 and all(type(x) is str and len(x) <= 128 for x in row),
             "mapped_region_shape")
        area, permissions, offset, device, inode = row
        need(re.fullmatch(r"[0-9a-f]{1,16}-[0-9a-f]{1,16}", area) and
             permissions in {"r-xp", "r--p", "rw-p", "---p"} and
             re.fullmatch(r"[0-9a-f]{1,16}", offset) and
             re.fullmatch(r"[0-9a-f]{1,8}:[0-9a-f]{1,8}", device) and
             re.fullmatch(r"[1-9][0-9]{0,19}", inode), "private_native_mapping_fields")
        start, end = (int(x, 16) for x in area.split("-"))
        major, minor = (int(x, 16) for x in device.split(":"))
        need(start < end and int(inode) == observed["inode"] and
             (major, minor) == (os.major(observed["dev"]), os.minor(observed["dev"])),
             "mapped_backing_device_inode")
        executable |= "x" in permissions
    need(executable, "observed_executable_native_mapping")


def verify_copy(official, distribution, known, regions, deadline, observation):
    clock(deadline)
    observation.update(stage="official_reference_gate", scope="one_provider_file_exact_official_member_duplicate")
    need(type(official) is dict and type(distribution) is dict and type(known) is dict,
         "existing_verified_official_closure_required")
    receipt = official.get("receipt", {})
    need(all(receipt.get(k) == v for k, v in WHEEL.items()) and
         receipt.get("full_sha_verified") is True, "fixed_whole_official_wheel")
    rows = official.get("rows", {})
    need(len(rows) == 99 and rows.get(MEMBER) == IDENTITY and rows.get(WHEEL["record_name"], False) is None,
         "unique_fixed_official_record_member")
    need(distribution.get("version") == VERSION and distribution.get("base") == BASE and
         distribution.get("official") == receipt and known.get("owner") == NAME and
         known.get("identity") == IDENTITY, "already_registered_official_reference")
    observation["reference"] = {}
    reference, ref = read_fixed(REFERENCE, deadline, observation["reference"])
    ref_stat = ref["stat"]
    need(known.get("stat") == [ref_stat[k] for k in
         ("dev", "inode", "mode", "bytes", "mtime_ns", "ctime_ns")], "reference_stat_matches_registered_closure")
    observation["provider"] = {}
    provider, actual = read_fixed(PROVIDER, deadline, observation["provider"])
    need(provider == reference, "complete_byte_for_byte_equality")
    observation["stage"] = "elf_and_mapping"
    header = elf(provider)
    mappings(regions, actual["stat"])
    clock(deadline)
    observation["stage"] = "verified"
    return {**actual, "official_reference": ref, "official_wheel": dict(WHEEL),
            "member": MEMBER, "mapped_regions": regions, "elf": header,
            "scope": "fixed_official_bytes_at_provider_path_not_distribution_ownership",
            "memory_contents_verified": False, "ABI_pass_claimed": False}
