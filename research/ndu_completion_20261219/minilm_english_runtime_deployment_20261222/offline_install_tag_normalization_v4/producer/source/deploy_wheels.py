"""Read every fixed wheel before offline installation; no inference imports."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
from email.parser import BytesParser
import base64
import csv
import io
import json
import re
import stat
import sys
import zipfile
import byte_inputs as files

need = files.require

def normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()

def one_header(message, name):
    values = message.get_all(name, [])
    need(len(values) == 1 and type(values[0]) is str, "one_metadata_header:" + name)
    return values[0]

def expanded_wheel_tags(raw_tags, parse_tag):
    # WHEEL Tag headers may use the same dot-compressed Cartesian product as
    # wheel filenames. Compare their complete atomic sets before the ABI gate.
    need(type(raw_tags) is list and 0 < len(raw_tags) <= 128,
         "bounded_wheel_tag_headers")
    expanded, products = set(), 0
    for raw in raw_tags:
        need(type(raw) is str and 0 < len(raw) <= 256,
             "bounded_wheel_tag_header")
        parts = raw.split("-")
        need(len(parts) == 3 and all(re.fullmatch(
             r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*", part) for part in parts),
             "well_formed_compressed_wheel_tag")
        count = 1
        for part in parts:
            count *= len(part.split("."))
        need(count <= 256 - products, "bounded_atomic_wheel_tags")
        products += count
        expanded.update(parse_tag(raw))
    need(0 < len(expanded) <= 256, "nonempty_atomic_wheel_tags")
    return expanded

def safe_name(name):
    path = PurePosixPath(name.rstrip("/"))
    need(type(name) is str and 0 < len(name) <= 1024 and "\\" not in name
         and "\x00" not in name and not path.is_absolute()
         and str(path) == name.rstrip("/")
         and all(p not in ("", ".", "..") for p in path.parts),
         "bounded_safe_wheel_member")
    return path

def inspect_archive(path, expected, deadline, work, *, bootstrap=False):
    record = {"path": str(path), "bootstrap": bootstrap, "expected": expected, "actual": None,
              "members": [], "complete": False, "metadata": None,
              "wheel": None, "record_pin": None}
    work["archives"].append(record)
    pin, raw, stamp = files.read_file(path, deadline, 32 << 20, keep=True)
    record["actual"], record["stamp"] = pin, stamp
    need(pin == expected, "exact_archive_before_parse")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(0 < len(infos) <= 20000 - work["entries"], "wheel_entry_cap")
        work["entries"] += len(infos)
        names = [x.filename for x in infos]
        need(len(set(names)) == len(names) and len({x.casefold() for x in names}) == len(names),
             "wheel_duplicate_or_case_colliding_member")
        files_only, payloads = {}, {}
        for item in infos:
            files.check_time(deadline)
            safe_name(item.filename)
            mode = item.external_attr >> 16
            kind = stat.S_IFMT(mode)
            need(not item.flag_bits & 1 and item.compress_type in (0, 8)
                 and (kind in (0, stat.S_IFDIR) if item.is_dir()
                      else kind in (0, stat.S_IFREG)), "ordinary_unencrypted_wheel")
            if item.is_dir():
                need(item.file_size == 0, "empty_zip_directory")
                continue
            need(0 <= item.file_size <= (512 << 20)
                 and item.file_size <= (1 << 30) - work["uncompressed_bytes"],
                 "wheel_uncompressed_cap")
            work["uncompressed_bytes"] += item.file_size
            keep = item.filename.endswith((".dist-info/METADATA", ".dist-info/WHEEL",
                                            ".dist-info/RECORD"))
            cap = 8 << 20 if keep else 512 << 20
            need(item.file_size <= cap, "wheel_metadata_member_cap")
            digest, size, chunks = sha256(), 0, []
            with archive.open(item, "r") as stream:
                while True:
                    files.check_time(deadline)
                    part = stream.read(min(1 << 20, item.file_size - size + 1))
                    if not part:
                        break
                    size += len(part)
                    work["expanded_read_bytes"] += len(part)
                    need(size <= item.file_size and work["expanded_read_bytes"] <= 1 << 30,
                         "wheel_expansion_actual_cap")
                    digest.update(part)
                    if keep:
                        chunks.append(part)
            need(size == item.file_size, "wheel_member_exact_size")
            row = {"name": item.filename, "bytes": size, "sha256": digest.hexdigest()}
            record["members"].append(row)
            files_only[item.filename] = row
            if keep:
                payloads[item.filename] = b"".join(chunks)
        meta_names = [x for x in files_only if x.endswith(".dist-info/METADATA")]
        wheel_names = [x for x in files_only if x.endswith(".dist-info/WHEEL")]
        record_names = [x for x in files_only if x.endswith(".dist-info/RECORD")]
        need(len(meta_names) == len(wheel_names) == len(record_names) == 1,
             "one_distribution_per_wheel")
        meta_path, wheel_path, record_path = meta_names[0], wheel_names[0], record_names[0]
        prefix = meta_path.rsplit("/", 1)[0]
        need(wheel_path == prefix + "/WHEEL" and record_path == prefix + "/RECORD",
             "same_dist_info")
        message = BytesParser().parsebytes(payloads[meta_path])
        wheel = BytesParser().parsebytes(payloads[wheel_path])
        need(not message.defects and not wheel.defects, "well_formed_wheel_headers")
        name, version = one_header(message, "Name"), one_header(message, "Version")
        need(one_header(wheel, "Wheel-Version") == "1.0" and
             one_header(wheel, "Root-Is-Purelib") in ("true", "false"),
             "supported_wheel_format")
        requirements = message.get_all("Requires-Dist", [])
        python_requires = message.get_all("Requires-Python", [])
        need(len(requirements) <= 128 and len(python_requires) <= 1,
             "bounded_dependency_headers")
        seen = set()
        old_limit = csv.field_size_limit(4096)
        try:
            reader = csv.reader(io.StringIO(payloads[record_path].decode("utf-8"), newline=""))
            for fields in reader:
                need(len(fields) == 3 and fields[0] not in seen and
                     fields[0] in files_only, "exact_unique_record_row")
                seen.add(fields[0])
                if fields[0] == record_path:
                    need(fields[1:] == ["", ""], "record_self_unhashed")
                else:
                    need(fields[1].startswith("sha256=") and fields[2].isdecimal(),
                         "sha256_sized_record")
                    actual = files_only[fields[0]]
                    encoded = base64.urlsafe_b64encode(bytes.fromhex(actual["sha256"])).decode().rstrip("=")
                    need(fields[1] == "sha256=" + encoded
                         and int(fields[2]) == actual["bytes"], "complete_record_hash")
        finally:
            csv.field_size_limit(old_limit)
        need(seen == set(files_only), "record_covers_every_regular_member")
        record["metadata"] = {"name": name, "version": version,
                              "requires_python": python_requires[0] if python_requires else None,
                              "requires_dist": requirements,
                              "pin": files_only[meta_path]}
        record["wheel"] = {"tags": wheel.get_all("Tag", []),
                          "purelib": one_header(wheel, "Root-Is-Purelib"),
                          "pin": files_only[wheel_path]}
        record["record_pin"] = files_only[record_path]
    need(files.file_identity(path, deadline, 32 << 20) == expected, "archive_after_parse")
    need(list(files.stamp(Path(path).stat())) == stamp, "archive_metadata_after_parse")
    record["complete"] = True
    return record

def verify_all(rows, wheelhouse, graph, deadline, work):
    need(len(rows) == 20 and len(set(x["name"] for x in rows)) == 20, "fixed_twenty_wheels")
    verified = {}
    for row in rows:
        item = inspect_archive(wheelhouse / row["filename"],
                               {"bytes": row["bytes"], "sha256": row["sha256"]},
                               deadline, work)
        need(normalized(item["metadata"]["name"]) == row["name"]
             and item["metadata"]["version"] == row["version"], "wheel_name_version")
        verified[row["name"]] = item
    # This one pure-Python parser is loaded only after its complete archive and
    # all RECORD members were verified; no numpy/ORT/tokenizers import occurs.
    parser = next(x for x in rows if x["name"] == "packaging")
    parser_path = wheelhouse / parser["filename"]
    need("packaging" not in sys.modules and parser["version"] == "25.0",
         "one_fixed_requirement_parser")
    sys.path.insert(0, str(parser_path))
    from packaging import __version__ as parser_version
    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.markers import default_environment
    from packaging.tags import parse_tag, sys_tags
    from packaging.utils import parse_wheel_filename
    need(parser_version == "25.0", "fixed_parser_version")
    for name, module in tuple(sys.modules.items()):
        if name == "packaging" or name.startswith("packaging."):
            need(str(vars(module).get("__file__", "")).startswith(str(parser_path) + "/packaging/"),
                 "fixed_packaging_zip_origin")
    environment = default_environment()
    environment["extra"] = ""
    need(environment["implementation_name"] == "cpython"
         and environment["python_version"] == "3.14"
         and environment["sys_platform"] == "linux"
         and environment["platform_machine"] == "x86_64", "actual_marker_environment")
    tags = set(sys_tags())
    need(0 < len(tags) <= 4096, "bounded_current_wheel_tags")
    expected_edges = {(x["from"], x["to"]) for x in graph["edges"]}
    actual_edges, comparisons = set(), []
    versions = {x["name"]: x["version"] for x in rows}
    for row in rows:
        item = verified[row["name"]]
        filename_name, filename_version, _, filename_tags = parse_wheel_filename(row["filename"])
        metadata_tags = expanded_wheel_tags(item["wheel"]["tags"], parse_tag)
        tag_check = {"filename": row["filename"],
                     "filename_tags": sorted(str(x) for x in filename_tags),
                     "metadata_tags": sorted(str(x) for x in metadata_tags),
                     "runtime_matches": sorted(str(x) for x in filename_tags & tags),
                     "complete": False}
        work.setdefault("tag_checks", []).append(tag_check)
        need(normalized(filename_name) == row["name"] and str(filename_version) == row["version"]
             and filename_tags == metadata_tags
             and bool(filename_tags & tags), "actual_filename_wheel_tag_compatibility")
        tag_check["complete"] = True
        specifier = item["metadata"]["requires_python"]
        need(specifier is None or environment["python_full_version"] in SpecifierSet(specifier),
             "actual_requires_python")
        for raw in item["metadata"]["requires_dist"]:
            requirement = Requirement(raw)
            active = requirement.marker is None or requirement.marker.evaluate(environment)
            target = normalized(requirement.name)
            comparison = {"from": row["name"], "raw": raw, "to": target, "active": active}
            comparisons.append(comparison)
            if active:
                need(requirement.url is None and not requirement.extras and target in versions,
                     "no_unlisted_runtime_dependency")
                need(versions[target] in requirement.specifier, "actual_dependency_version")
                actual_edges.add((row["name"], target))
    need(actual_edges == expected_edges, "exact_default_runtime_dependency_graph")
    need(not any(name == "numpy" or name.startswith("numpy.") or name == "onnxruntime"
                 or name.startswith("onnxruntime.") or name == "tokenizers"
                 or name.startswith("tokenizers.") for name in sys.modules),
         "inspection_has_no_inference_imports")
    work["actual_metadata"] = {"environment": environment,
                              "tag_count": len(tags), "requirements": comparisons,
                              "edges": sorted([list(x) for x in actual_edges]),
                              "complete": True}
    return verified

def verify_bootstrap(record, expected_version, work):
    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.tags import parse_tag, sys_tags
    from packaging.utils import parse_wheel_filename
    environment = work["actual_metadata"]["environment"]
    need(normalized(record["metadata"]["name"]) == "pip"
         and record["metadata"]["version"] == expected_version,
         "actual_bootstrap_distribution_identity")
    name, version, _, tags = parse_wheel_filename(Path(record["path"]).name)
    metadata_tags = expanded_wheel_tags(record["wheel"]["tags"], parse_tag)
    runtime_tags = set(sys_tags())
    need(0 < len(runtime_tags) <= 4096, "bounded_bootstrap_runtime_tags")
    work["bootstrap_tag_check"] = {
        "filename": Path(record["path"]).name,
        "filename_tags": sorted(str(x) for x in tags),
        "metadata_tags": sorted(str(x) for x in metadata_tags),
        "runtime_matches": sorted(str(x) for x in tags & runtime_tags),
        "complete": False}
    need(normalized(name) == "pip" and str(version) == expected_version
         and tags == metadata_tags
         and bool(tags & runtime_tags), "actual_bootstrap_wheel_tags")
    work["bootstrap_tag_check"]["complete"] = True
    specifier = record["metadata"]["requires_python"]
    need(specifier is None or environment["python_full_version"] in SpecifierSet(specifier),
         "bootstrap_requires_python")
    for raw in record["metadata"]["requires_dist"]:
        requirement = Requirement(raw)
        need(requirement.marker is not None and not requirement.marker.evaluate(environment),
             "no_unlisted_bootstrap_runtime_dependency")
    work["bootstrap_metadata_complete"] = True
