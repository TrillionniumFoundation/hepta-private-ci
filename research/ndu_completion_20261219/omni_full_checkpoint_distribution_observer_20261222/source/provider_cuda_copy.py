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


def read_fixed(filename, deadline, observation, *, reference_path=None):
    if reference_path is not None:
        need(type(reference_path) is str and
             reference_path == protected_path(str(Path(reference_path).parent.parent)),
             "exact_protected_reference_path")
    need(filename in (PROVIDER, REFERENCE, reference_path) and type(filename) is str and
         str(Path(filename)) == filename, "exact_path")
    clock(deadline)
    parts = Path(filename).parts
    need(parts[0] == "/" and 2 <= len(parts) <= 16, "path_depth")
    descriptors, chain, fd, first_error = [], [], None, None
    observation.update(path=filename, stage="open_components", chain=chain,
                       read_calls=0, requested_bytes=0, returned_bytes=0, eof=False,
                       open_attempts=0, open_returns=0, close_attempts=0, close_returns=0)
    try:
        observation["open_attempts"] += 1
        parent = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        descriptors.append(parent)
        observation["open_returns"] += 1
        chain.append({"path": "/", "stat": observed_directory(os.fstat(parent), "/", "open", observation)})
        prefix = Path("/")
        for part in parts[1:-1]:
            clock(deadline)
            observation["open_attempts"] += 1
            parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                             dir_fd=parent)
            descriptors.append(parent)
            observation["open_returns"] += 1
            prefix /= part
            chain.append({"path": str(prefix), "stat": observed_directory(os.fstat(parent), prefix, "open", observation)})
        before = node(os.stat(parts[-1], dir_fd=parent, follow_symlinks=False))
        observation.update(stage="file_metadata", stat=before)
        need(stat.S_ISREG(before["mode"]) and before["uid"] == 0 and
             before["links"] == 1 and not before["mode"] & 0o022, "ordinary_single_link_root_owned_file")
        need(before["bytes"] == IDENTITY["bytes"], "fixed_extent")
        observation["open_attempts"] += 1
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
                     dir_fd=parent)
        observation["open_returns"] += 1
        need(node(os.fstat(fd)) == before, "file_changed_before_open")
        chunks, total, reads, eof = [], 0, 0, False
        observation["stage"] = "full_byte_read"
        for _ in range(MAX_READS):
            clock(deadline)
            requested = min(READ_CAP, IDENTITY["bytes"] + 1 - total)
            observation["read_calls"] += 1
            observation["requested_bytes"] += requested
            block = os.read(fd, requested)
            reads += 1
            observation["returned_bytes"] += len(block)
            observation["eof"] = not block
            clock(deadline)
            if not block:
                eof = True
                observation["eof"] = True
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
            observation["close_attempts"] += 1
            try:
                os.close(descriptor)
                observation["close_returns"] += 1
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


def verify_copy(official, distribution, known, regions, deadline, observation, registered):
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
    # The installed distribution remains separately bound to its original known inode.
    # Its original LoadedClosure identity()/close() are not replaced by the new inode.
    installed_stat = node(os.lstat(REFERENCE))
    observation["installed_reference"] = {"path": REFERENCE, "stat": installed_stat,
                                         "registered_read": registered}
    need(stat.S_ISREG(installed_stat["mode"]) and installed_stat["uid"] == 0 and
         installed_stat["links"] == 1 and not installed_stat["mode"] & 0o022 and
         installed_stat["bytes"] == IDENTITY["bytes"], "ordinary_single_link_root_owned_file")
    need(type(registered) is dict and registered.get("complete") is True and
         registered.get("path") == REFERENCE and registered.get("identity") == IDENTITY and
         registered.get("stat") == known.get("stat") == [installed_stat[k] for k in
         ("dev", "inode", "mode", "bytes", "mtime_ns", "ctime_ns")],
         "reference_stat_matches_registered_closure")
    protected = official.get("protected_reference")
    need(type(protected) is dict and protected.get("schema") == "hepta.cuda.protected-reference.v1" and
         protected.get("wheel") == WHEEL and protected.get("member") == MEMBER and
         protected.get("origin") == "same_full_sha_verified_official_wheel_tail" and
         protected.get("installed") is False, "protected_reference_provenance")
    need(protected.get("output_root") == registered.get("reference_output_root"),
         "reference_owned_official_output_root")
    reference_path = protected_path(protected["output_root"])
    need(protected["reference"]["path"] == reference_path and
         protected["reference"]["identity"] == IDENTITY, "protected_reference_fixed_path_identity")
    observation["reference"] = {}
    reference, ref = read_fixed(reference_path, deadline, observation["reference"],
                                reference_path=reference_path)
    need(ref == protected["reference"], "protected_reference_inode_parents_unchanged")
    need((ref["stat"]["dev"], ref["stat"]["inode"]) !=
         (installed_stat["dev"], installed_stat["inode"]), "reference_distinct_from_installed_inode")
    observation["provider"] = {}
    provider, actual = read_fixed(PROVIDER, deadline, observation["provider"])
    need(provider == reference, "complete_byte_for_byte_equality")
    observation["stage"] = "elf_and_mapping"
    header = elf(provider)
    mappings(regions, actual["stat"])
    clock(deadline)
    observation["stage"] = "verified"
    return {**actual, "official_reference": ref, "official_wheel": dict(WHEEL),
            "installed_reference": {"path": REFERENCE, "identity": dict(IDENTITY), "stat": installed_stat},
            "member": MEMBER, "mapped_regions": regions, "elf": header,
            "scope": "fixed_official_bytes_at_provider_path_not_distribution_ownership",
            "memory_contents_verified": False, "ABI_pass_claimed": False}


REFERENCE_DIRECTORY = "nvidia-cuda-runtime.reference-v1"
REFERENCE_LEAF = "libcudart.so.13"
REFERENCE_IO_CAP = 1024


def extract_fixed_member(raw, receipt, rows, deadline, work):
    """Consume only the already-complete retained tail of this one fixed wheel."""
    clock(deadline)
    need(type(raw) in (bytes, bytearray) and len(raw) == WHEEL["bytes"], "reference_complete_tail")
    need(all(receipt.get(k) == v for k, v in WHEEL.items()) and
         receipt.get("full_sha_verified") is True, "reference_fixed_wheel_receipt")
    need(type(rows) is dict and len(rows) == 99 and rows.get(MEMBER) == IDENTITY and
         rows.get(WHEEL["record_name"], False) is None, "reference_fixed_record")
    work["wheel_hash_input_bytes"] = len(raw)
    need(hashlib.sha256(raw).hexdigest() == WHEEL["sha256"], "reference_same_complete_wheel_sha")
    end = len(raw) - 22
    eocd = struct.unpack_from("<4s4H2LH", raw, end)
    need(eocd == (b"PK\x05\x06", 0, 0, 99, 99, 8601, 2235009, 0), "reference_classic_zip_eocd")
    position, names, spans, selected = eocd[6], set(), [], None
    for _ in range(99):
        clock(deadline)
        need(position + 46 <= end, "reference_central_extent")
        item = struct.unpack_from("<4s6H3L5H2L", raw, position)
        signature, made, version, flags, method = item[:5]
        crc, compressed, size = item[7:10]
        nlen, xlen, clen, disk, attrs, external, local = item[10:]
        need(signature == b"PK\x01\x02" and made == 788 and version == 20 and
             flags == 0 and method == 8 and disk == xlen == clen == 0 and
             stat.S_ISREG(external >> 16), "reference_regular_classic_member")
        following = position + 46 + nlen
        need(0 < nlen <= 256 and following <= end and 0 < compressed < WHEEL["bytes"] and
             0 <= size < (1 << 31) and local + 30 <= eocd[6], "reference_member_bounds")
        name_bytes = bytes(memoryview(raw)[position + 46:following])
        name = name_bytes.decode("utf-8", "strict")
        need(name not in names and name in rows and not name.startswith("/") and
             "\\" not in name and all(p not in ("", ".", "..") for p in name.split("/")),
             "reference_unique_record_path")
        names.add(name)
        header = struct.unpack_from("<4s5H3L2H", raw, local)
        need(header[:4] == (b"PK\x03\x04", 20, 0, 8) and
             header[6:9] == (crc, compressed, size) and header[9:] == (nlen, 0),
             "reference_matching_local_header")
        begin = local + 30 + nlen
        need(begin + compressed <= eocd[6] and
             bytes(memoryview(raw)[local + 30:begin]) == name_bytes, "reference_local_member_extent")
        spans.append((local, begin + compressed))
        if name == MEMBER:
            need(selected is None and (local, compressed, size, crc) ==
                 (1660864, 203707, 704288, 3544718295), "reference_unique_fixed_member")
            selected = (begin, compressed, crc)
        position = following
        work["zip_members_checked"] += 1
    spans.sort()
    need(position == end and names == set(rows) and selected is not None and spans[0][0] == 0 and
         all(a[1] == b[0] for a, b in zip(spans, spans[1:])) and spans[-1][1] == eocd[6],
         "reference_complete_nonoverlapping_archive")
    begin, compressed, crc = selected
    import zlib
    decoder = zlib.decompressobj(-15)
    work["decompress_input_bytes"] = compressed
    work["decompress_return_limit"] = IDENTITY["bytes"] + 1
    member = decoder.decompress(memoryview(raw)[begin:begin + compressed], IDENTITY["bytes"] + 1)
    work["decompress_returned_bytes"] = len(member)
    need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
         len(member) == IDENTITY["bytes"], "reference_one_complete_bounded_deflate")
    work["member_hash_input_bytes"] = len(member)
    need(zlib.crc32(member) & 0xffffffff == crc and
         hashlib.sha256(member).hexdigest() == IDENTITY["sha256"], "reference_member_crc_sha")
    clock(deadline)
    return member


def protected_path(output):
    root = Path(output)
    need(type(output) is str and str(root) == output and root.is_absolute() and
         root.parts[0] == "/" and all(p not in (".", "..") for p in root.parts) and 2 <= len(root.parts) <= 14,
         "reference_output_path")
    return str(root / REFERENCE_DIRECTORY / REFERENCE_LEAF)


def prepare_reference(raw, receipt, rows, output, deadline, observation):
    """Create one owned reference; never install, chmod, link, fetch, or retry."""
    filename = protected_path(output)
    work = {"wheel_hash_input_bytes": 0, "zip_members_checked": 0, "decompress_input_bytes": 0,
            "decompress_return_limit": 0, "decompress_returned_bytes": 0, "member_hash_input_bytes": 0,
            "open_attempts": 0, "open_returns": 0, "mkdir_attempts": 0, "mkdir_returns": 0,
            "write_calls": 0, "write_requested_bytes": 0, "write_returned_bytes": 0,
            "fsync_attempts": 0, "fsync_returns": 0, "close_attempts": 0, "close_returns": 0}
    observation.update(schema="hepta.cuda.protected-reference-attempt.v1", path=filename,
        stage="same_wheel_member", work=work, completed=False, primary_error=None, cleanup_errors=[])
    descriptors, chain, fd, first_error = [], [], None, None
    observation["chain"] = chain
    def opened(name, flags, mode=None, parent=None):
        clock(deadline)
        work["open_attempts"] += 1
        handle = os.open(name, flags, **({"mode": mode} if mode is not None else {}),
                         **({"dir_fd": parent} if parent is not None else {}))
        descriptors.append(handle)
        work["open_returns"] += 1
        return handle
    try:
        member = extract_fixed_member(raw, receipt, rows, deadline, work)
        observation["stage"] = "admit_existing_output_ancestors"
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        parent = opened("/", flags)
        prefix = Path("/")
        chain.append({"path": "/", "stat": observed_directory(os.fstat(parent), "/", "create_open", observation)})
        for part in Path(output).parts[1:]:
            parent = opened(part, flags, parent=parent)
            prefix /= part
            chain.append({"path": str(prefix), "stat": observed_directory(
                os.fstat(parent), prefix, "create_open", observation)})
        observation["stage"] = "create_unique_reference_directory"
        output_fd = parent
        work["mkdir_attempts"] += 1
        os.mkdir(REFERENCE_DIRECTORY, mode=0o700, dir_fd=parent)
        work["mkdir_returns"] += 1
        parent = opened(REFERENCE_DIRECTORY, flags, parent=parent)
        prefix /= REFERENCE_DIRECTORY
        chain.append({"path": str(prefix), "stat": observed_directory(
            os.fstat(parent), prefix, "create_open", observation)})
        observation["stage"] = "create_unique_reference_member"
        fd = opened(REFERENCE_LEAF, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW |
                    os.O_CLOEXEC, mode=0o444, parent=parent)
        initial = node(os.fstat(fd))
        need(stat.S_ISREG(initial["mode"]) and initial["uid"] == 0 and initial["links"] == 1 and
             not initial["mode"] & 0o022 and initial["bytes"] == 0, "reference_created_file_admission")
        for _ in range(REFERENCE_IO_CAP):
            clock(deadline)
            offset = work["write_returned_bytes"]
            if offset == len(member):
                break
            block = memoryview(member)[offset:offset + READ_CAP]
            work["write_calls"] += 1
            work["write_requested_bytes"] += len(block)
            written = os.write(fd, block)
            work["write_returned_bytes"] += written
            need(0 < written <= len(block), "reference_write_progress")
        need(work["write_returned_bytes"] == IDENTITY["bytes"], "reference_complete_write")
        for descriptor in (fd, parent, output_fd):
            clock(deadline)
            work["fsync_attempts"] += 1
            os.fsync(descriptor)
            work["fsync_returns"] += 1
        created = node(os.fstat(fd))
        need(created["bytes"] == IDENTITY["bytes"] and
             all(created[k] == initial[k] for k in ("dev", "inode", "mode", "uid", "gid", "links")),
             "reference_created_inode_stable")
        need(node(os.lstat(filename)) == created, "reference_created_path_matches_fd")
        for row in chain:
            clock(deadline)
            need(observed_directory(os.lstat(row["path"]), row["path"], "create_recheck", observation) ==
                 row["stat"], "reference_creation_directory_changed")
        observation["created_stat"] = created
    except BaseException as error:
        first_error = error
        observation["primary_error"] = {"type": type(error).__name__, "message": str(error)[:2048]}
        raise
    finally:
        for descriptor in reversed(descriptors):
            work["close_attempts"] += 1
            try:
                os.close(descriptor)
                work["close_returns"] += 1
            except BaseException as error:
                observation["cleanup_errors"].append({"type": type(error).__name__, "message": str(error)[:2048]})
        if observation["cleanup_errors"]:
            if first_error is not None:
                first_error.add_note("protected_reference_close: " + repr(observation["cleanup_errors"]))
            else:
                raise RuntimeError("protected_reference_descriptor_close_failed: " + repr(observation["cleanup_errors"]))
    observation["stage"] = "original_strict_full_readback"
    observation["readback"] = {}
    try:
        returned, proof = read_fixed(filename, deadline, observation["readback"], reference_path=filename)
        need(returned == member and proof["stat"] == observation["created_stat"], "reference_creation_full_readback")
        clock(deadline)
        observation.update(stage="verified", completed=True)
        return {"schema": "hepta.cuda.protected-reference.v1", "output_root": output,
                "reference": proof, "wheel": dict(WHEEL), "member": MEMBER,
                "origin": "same_full_sha_verified_official_wheel_tail", "installed": False}
    except BaseException as error:
        observation["primary_error"] = {"type": type(error).__name__, "message": str(error)[:2048]}
        raise
