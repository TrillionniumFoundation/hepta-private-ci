"""SOURCE ONLY: bounded official-wheel verification; no package installation."""
import base64
import csv
from email.parser import Parser
import hashlib
import io
import json
from pathlib import PurePosixPath
import re
import struct
import time
import urllib.parse
import urllib.request
import zlib
from provider_cuda_copy import (NAME as CUDA_REFERENCE_NAME, VERSION as CUDA_REFERENCE_VERSION,
    IDENTITY as CUDA_REFERENCE_IDENTITY, prepare_reference)

HOSTS = {"pypi.org", "files.pythonhosted.org", "download.pytorch.org", "download-r2.pytorch.org"}
TAIL, RECORD_CAP, WHEEL_CAP, TOTAL_CAP = 8 << 20, 4 << 20, 1 << 30, 5 << 30


def require(ok, code):
    if not ok:
        raise ValueError(code)


def normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def top_level_dist_info(names, distribution, version, leaf):
    """Select the owning distribution; nested vendor metadata stays ordinary data."""
    require(leaf in ("METADATA", "RECORD"), "supported_distribution_leaf")
    suffix = ".dist-info/" + leaf
    candidates = [str(n) for n in names if str(n).endswith(suffix) and str(n).count("/") == 1]
    require(len(candidates) == 1, "one_top_level_distribution_" + leaf)
    selected = candidates[0]
    path = PurePosixPath(selected)
    require(not path.is_absolute() and str(path) == selected and "\\" not in selected and
            ".." not in path.parts, "canonical_distribution_metadata_path")
    fields = path.parts[0][:-len(".dist-info")].rsplit("-", 1)
    require(len(fields) == 2 and normalized(fields[0]) == normalized(distribution),
            "top_level_distribution_name")
    require(fields[1] == version, "top_level_distribution_version")
    return selected


def tags(filename):
    parts = filename[:-4].split("-")
    require(filename.endswith(".whl") and len(parts) >= 5, "official_wheel_filename")
    return {p + "-" + a + "-" + t for p in parts[-3].split(".")
            for a in parts[-2].split(".") for t in parts[-1].split(".")}


# One reviewed source, not a fallback or a general NVIDIA-host allowance.
NVIDIA_FIXED_WHEEL = {
    "name": "nx-cugraph-cu13", "version": "26.6.0",
    "filename": "nx_cugraph_cu13-26.6.0-py3-none-any.whl",
    "url": "https://pypi.nvidia.com/nx-cugraph-cu13/nx_cugraph_cu13-26.6.0-py3-none-any.whl",
    "sha256": "9c54b70dc34ed4c75a9cf9565c64e227d18aa69a28c32334e13524b8d7e108ef",
    "size": 153298,
    "metadata_url": "https://pypi.nvidia.com/nx-cugraph-cu13/",
    "metadata_sha256": "db6612b6996e77d452fa2008a27d24e6ea8e18509b910b1d08273c1feb2bb39f",
    "metadata_scope": "frozen_reviewed_index_snapshot_not_runtime_fetch",
}


# One fixed source release; this is not an sdist fallback or an official wheel.
JIEBA_SOURCE = {
    "name": "jieba", "version": "0.42.1", "filename": "jieba-0.42.1.tar.gz",
    "url": "https://files.pythonhosted.org/packages/c6/cb/18eeb235f833b726522d7ebed54f2278ce28ba9438e3135ab0278d9792a2/jieba-0.42.1.tar.gz",
    "size": 19214172,
    "sha256": "055ca12f62674fafed09427f176506079bc135638a14e23e25be909131928db2",
    "metadata_url": "https://pypi.org/pypi/jieba/0.42.1/json",
    "metadata_sha256": "32148cdec080a495a3dc986626f042897691a3297443949a99a425a0c4842005",
    "metadata_scope": "frozen_official_release_snapshot_not_runtime_fetch",
    "pkg_info_sha256": "c76b730d7e1b86c474d48d7333bec1a11c6ddd42bec57dbe0b7c0acda2053cd9",
}
JIEBA_SOURCE_KIND = "fixed_official_jieba_sdist_members_v1"


def jieba_tar_members(raw, deadline):
    """Parse a bounded regular-file/directory tar in memory; never extract it."""
    require(type(raw) is bytes and 1024 <= len(raw) <= 48 << 20 and len(raw) % 512 == 0,
            "jieba_tar_extent")
    entries, package, pkg_info, position, ended = {}, {}, None, 0, False
    def octal(field):
        value = field.rstrip(b"\0 ").lstrip(b" ")
        require(bool(value) and all(48 <= c <= 55 for c in value), "jieba_tar_octal")
        return int(value, 8)
    while position + 512 <= len(raw):
        require(time.monotonic() < deadline, "jieba_tar_deadline")
        header = raw[position:position + 512]
        if header == bytes(512):
            require(len(raw) - position >= 1024 and not any(raw[position:]), "jieba_tar_zero_tail")
            ended = True
            break
        require(len(entries) < 128, "jieba_tar_member_count")
        require(header[257:265] == b"ustar  \0" and not any(header[345:512]) and
                not any(header[157:257]), "jieba_tar_no_extensions_or_links")
        require(octal(header[148:156]) == sum(header[:148]) + 256 + sum(header[156:]),
                "jieba_tar_checksum")
        kind = header[156:157]
        require(kind in (b"0", b"\0", b"5"), "jieba_tar_regular_or_directory")
        field = header[:100]
        nul = field.find(b"\0")
        require(nul > 0 and not any(field[nul:]), "jieba_tar_canonical_name_field")
        name = field[:nul].decode("utf-8", "strict")
        directory = kind == b"5"
        require(name.endswith("/") == directory, "jieba_tar_directory_spelling")
        name = name[:-1] if directory else name
        parts = name.split("/")
        require(parts[0] == "jieba-0.42.1" and all(p not in ("", ".", "..") for p in parts) and
                "\\" not in name and all(ord(c) >= 32 and ord(c) != 127 for c in name),
                "jieba_tar_safe_member_name")
        require(name not in entries and
                not any("/".join(parts[:i]) in entries and
                        entries["/".join(parts[:i])]["type"] == "regular" for i in range(1, len(parts))) and
                (directory or not any(p.startswith(name + "/") for p in entries)),
                "jieba_tar_unique_nonconflicting_path")
        size = octal(header[124:136])
        require(0 <= size <= 12 << 20 and (not directory or size == 0), "jieba_tar_file_bound")
        begin = position + 512
        end = begin + size
        padded = begin + ((size + 511) // 512) * 512
        require(padded <= len(raw) and not any(raw[end:padded]), "jieba_tar_body_extent_and_padding")
        row = {"type": "directory" if directory else "regular", "bytes": size}
        if not directory:
            data = memoryview(raw)[begin:end]
            row["sha256"] = hashlib.sha256(data).hexdigest()
            if name.startswith("jieba-0.42.1/jieba/"):
                package[name[len("jieba-0.42.1/"):]] = {k: row[k] for k in ("bytes", "sha256")}
            if name == "jieba-0.42.1/PKG-INFO":
                require(size <= 16384, "jieba_pkg_info_bound")
                pkg_info = bytes(data)
        entries[name] = row
        position = padded
    require(ended and pkg_info is not None and package, "jieba_tar_complete_source_layout")
    return entries, package, pkg_info


def verified_jieba_source(raw, deadline):
    require(type(raw) is bytes and len(raw) == JIEBA_SOURCE["size"], "jieba_complete_archive_length")
    require(hashlib.sha256(raw).hexdigest() == JIEBA_SOURCE["sha256"], "jieba_complete_archive_sha256")
    decoder = zlib.decompressobj(31)
    tar = decoder.decompress(raw, (48 << 20) + 1)
    require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
            len(tar) == 38400000, "jieba_one_complete_bounded_gzip")
    entries, package, info = jieba_tar_members(tar, deadline)
    require(len(entries) == 84 and len(package) == 54 and
            sum(r["bytes"] for r in package.values()) == 38261173 and
            sum(n.endswith(".py") for n in package) == 23, "jieba_fixed_member_inventory")
    require(hashlib.sha256(info).hexdigest() == JIEBA_SOURCE["pkg_info_sha256"],
            "jieba_official_pkg_info_identity")
    metadata = Parser().parsestr(info.decode("utf-8"))
    require(metadata.get_all("Name") == ["jieba"] and metadata.get_all("Version") == ["0.42.1"] and
            not metadata.get_all("Requires-Dist"), "jieba_source_name_version_requirements")
    require(time.monotonic() < deadline, "jieba_source_return_before_deadline")
    return package, entries

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("official_wheel_redirect_rejected")


class OfficialWheels:
    def __init__(self, output, deadline, emit):
        self.output, self.deadline, self.emit = output, deadline, emit
        self.output.mkdir(exist_ok=False)
        self.opener = urllib.request.build_opener(NoRedirect())
        self.wire_bytes, self.requests, self.cache = 0, [], {}
        self.retained_record_bytes = 0
        self.retained_reference_bytes, self.protected_reference_attempts = 0, []

    def _open(self, url, maximum):
        parsed = urllib.parse.urlsplit(url)
        require(parsed.scheme == "https" and
                (parsed.hostname in HOSTS or url == NVIDIA_FIXED_WHEEL["url"]) and
                parsed.port in (None, 443) and not parsed.username and not parsed.password and
                not parsed.fragment, "fixed_official_https_authority")
        require(time.monotonic() < self.deadline and len(self.requests) < 256,
                "official_admission_deadline_or_request_cap")
        req = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
        row = {"url": url, "content_length": None, "body_bytes": 0, "state": "attempted",
               "http_status": None, "error_type": None, "error_message": None}
        self.requests.append(row)
        try:
            response = self.opener.open(req, timeout=min(30, self.deadline - time.monotonic()))
        except BaseException as error:
            code = getattr(error, "code", None)
            row.update(state="open_failed", http_status=code if type(code) is int else None,
                       error_type=type(error).__name__, error_message=str(error)[:2048])
            raise
        try:
            row["http_status"] = response.status
            require(response.status == 200 and response.geturl() == url and
                    response.headers.get("Content-Encoding", "identity") == "identity",
                    "official_complete_http_response")
            size = int(response.headers["Content-Length"])
            require(0 < size <= maximum, "official_content_length_bound")
        except BaseException as error:
            row.update(state="headers_rejected", error_type=type(error).__name__,
                       error_message=str(error)[:2048])
            response.close()
            raise
        row.update(content_length=size, state="headers_accepted")
        return response, size, row

    def _body(self, response, expected, row):
        count = 0
        try:
            while count < expected:
                require(time.monotonic() < self.deadline, "official_absolute_deadline")
                block = response.read(min(1 << 20, expected - count))
                require(block, "official_truncated_body")
                count += len(block)
                self.wire_bytes += len(block)
                row["body_bytes"] = count
                require(self.wire_bytes <= TOTAL_CAP, "official_total_wire_cap")
                yield block
            require(response.read(1) == b"", "official_extra_body")
            require(time.monotonic() < self.deadline, "official_eof_before_absolute_deadline")
            row["state"] = "body_complete"
        finally:
            response.close()

    def _small(self, url, maximum):
        response, size, row = self._open(url, maximum)
        return b"".join(self._body(response, size, row))

    def select(self, dist):
        name, version = normalized(dist.metadata["Name"]), dist.version
        wheel = Parser().parsestr(dist.read_text("WHEEL") or "")
        installed_tags = set(wheel.get_all("Tag", []))
        require(installed_tags and wheel.get("Wheel-Version") == "1.0", "installed_wheel_tag_metadata")
        if (name, version) == (NVIDIA_FIXED_WHEEL["name"], NVIDIA_FIXED_WHEEL["version"]):
            require(installed_tags == tags(NVIDIA_FIXED_WHEEL["filename"]),
                    "fixed_nvidia_exact_installed_tags")
            selected = dict(NVIDIA_FIXED_WHEEL)
            selected["installed_tags"] = sorted(installed_tags)
            return selected
        if name in {"torchaudio", "torchvision"}:
            url = "https://download.pytorch.org/whl/cu130/" + name + "/"
            raw = self._small(url, 4 << 20)
            options = []
            for href in re.findall(r'href="([^"]+)"', raw.decode("utf-8")):
                candidate = urllib.parse.urljoin(url, href.replace("&amp;", "&"))
                parsed = urllib.parse.urlsplit(candidate)
                filename = urllib.parse.unquote(parsed.path.rsplit("/", 1)[-1])
                prefix = name.replace("-", "_") + "-" + version + "-"
                if filename.startswith(prefix) and filename.endswith(".whl") and tags(filename) == installed_tags:
                    value = urllib.parse.parse_qs(parsed.fragment).get("sha256", [None])
                    require(len(value) == 1 and re.fullmatch("[0-9a-f]{64}", value[0] or ""),
                            "official_torch_index_sha")
                    options.append({"url": urllib.parse.urlunsplit(parsed._replace(fragment="")),
                                    "sha256": value[0], "filename": filename, "size": None})
        else:
            url = "https://pypi.org/pypi/" + urllib.parse.quote(name, safe="") + "/" + urllib.parse.quote(version, safe="") + "/json"
            raw = self._small(url, 4 << 20)
            data = json.loads(raw)
            require(normalized(data["info"]["name"]) == name and data["info"]["version"] == version,
                    "official_exact_distribution_version")
            options = [{"url": item["url"], "sha256": item["digests"]["sha256"],
                        "filename": item["filename"], "size": item["size"]}
                       for item in data["urls"] if item["packagetype"] == "bdist_wheel" and
                       item["filename"].endswith(".whl") and tags(item["filename"]) == installed_tags]
        require(len(options) == 1, "one_exact_official_wheel_no_trial_fallback")
        selected = options[0]
        require(re.fullmatch("[0-9a-f]{64}", selected["sha256"]), "official_sha256_syntax")
        selected.update(name=name, version=version, installed_tags=sorted(installed_tags),
                        metadata_url=url, metadata_sha256=hashlib.sha256(raw).hexdigest())
        return selected

    def _verified_window(self, selected, full_size, offset, length):
        """Read one bounded window while independently verifying the entire stream."""
        require(type(offset) is int and type(length) is int and 0 <= offset < full_size and
                0 < length <= TAIL + 30 + 2 * 65535 and offset + length <= full_size,
                "official_record_window_bound")
        response, size, row = self._open(selected["url"], WHEEL_CAP)
        row.update(purpose="record_window_same_complete_wheel",
                   retained_offset=offset, retained_length=length)
        digest, window, position = hashlib.sha256(), bytearray(), 0
        try:
            require(size == full_size and selected["size"] in (None, size),
                    "official_repeat_wheel_same_length")
            for block in self._body(response, size, row):
                digest.update(block)
                lower, upper = max(offset, position), min(offset + length, position + len(block))
                if lower < upper:
                    window.extend(block[lower - position:upper - position])
                position += len(block)
            require(position == full_size and digest.hexdigest() == selected["sha256"],
                    "official_repeat_complete_wheel_sha256")
            require(len(window) == length, "official_record_window_complete")
            self.emit({"event": "official_record_window_verified", "url": selected["url"],
                       "sha256": selected["sha256"], "full_bytes": full_size,
                       "offset": offset, "retained_bytes": length})
            return bytes(window)
        finally:
            response.close()

    def _jieba_source_record(self, dist):
        key = (normalized(dist.metadata["Name"]), dist.version)
        require(key == ("jieba", "0.42.1"), "jieba_fixed_source_version")
        response, size, row = self._open(JIEBA_SOURCE["url"], JIEBA_SOURCE["size"])
        digest, body = hashlib.sha256(), bytearray()
        try:
            require(size == JIEBA_SOURCE["size"], "jieba_http_exact_source_length")
            self.emit({"event": "official_source_verification_start", **JIEBA_SOURCE})
            for block in self._body(response, size, row):
                digest.update(block)
                body.extend(block)
            package, entries = verified_jieba_source(bytes(body), self.deadline)
            document = {"source_kind": JIEBA_SOURCE_KIND, "source": dict(JIEBA_SOURCE),
                        "official_archive_members": entries, "package_members": package,
                        "installed_wheel_record_is_official": False}
            raw = (json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n").encode()
            require(len(raw) <= 65536 and self.retained_record_bytes + self.retained_reference_bytes + len(raw) <= 32 << 20,
                    "all_retained_official_records_bound")
            self.retained_record_bytes += len(raw)
            with (self.output / "jieba.SOURCE_MEMBERS.json").open("xb") as f:
                f.write(raw)
            receipt = {**JIEBA_SOURCE, "origin": JIEBA_SOURCE_KIND, "bytes": size,
                       "full_sha_verified": True, "official_wheel_claimed": False,
                       "whole_installed_distribution_attested": False,
                       "source_members": len(package), "source_member_bytes": 38261173,
                       "source_manifest_bytes": len(raw), "source_manifest_sha256": hashlib.sha256(raw).hexdigest()}
            with (self.output / "jieba.json").open("x") as f:
                json.dump(receipt, f, sort_keys=True, separators=(",", ":"))
            self.cache[key] = {"receipt": receipt, "rows": package}
            self.emit({"event": "official_source_verification_complete", **receipt})
            require(time.monotonic() < self.deadline, "official_record_return_before_deadline")
            return self.cache[key]
        except BaseException:
            self.emit({"event": "official_source_verification_failed", "name": key[0], "version": key[1],
                       "received_bytes": row["body_bytes"], "partial_sha256": digest.hexdigest()})
            raise
        finally:
            response.close()

    def record(self, dist):
        key = (normalized(dist.metadata["Name"]), dist.version)
        if key in self.cache:
            return self.cache[key]
        require(len(self.cache) < 128, "official_distribution_count_bound")
        if key[0] == "jieba":
            return self._jieba_source_record(dist)
        selected = self.select(dist)
        response, size, row = self._open(selected["url"], WHEEL_CAP)
        digest, tail, first_error = hashlib.sha256(), bytearray(), None
        try:
            require(selected["size"] in (None, size), "official_wheel_length_matches_metadata")
            self.emit({"event": "official_wheel_verification_start", **selected, "bytes": size})
            for block in self._body(response, size, row):
                digest.update(block)
                tail.extend(block)
                if len(tail) > TAIL:
                    del tail[:-TAIL]
            require(digest.hexdigest() == selected["sha256"], "official_complete_wheel_sha256")
            record_name, raw_record = extract_record(
                bytes(tail), size,
                lambda offset, length: self._verified_window(selected, size, offset, length))
            require(top_level_dist_info([record_name], key[0], key[1], "RECORD") == record_name,
                    "official_owning_record_identity")
            parsed = parse_record(raw_record)
            require(record_name in parsed and parsed[record_name] is None, "official_record_self_blank")
            require(self.retained_record_bytes + self.retained_reference_bytes + len(raw_record) <= 32 << 20,
                    "all_retained_official_records_bound")
            self.retained_record_bytes += len(raw_record)
            with (self.output / (key[0] + ".RECORD")).open("xb") as f:
                f.write(raw_record)
            receipt = {**selected, "bytes": size, "full_sha_verified": True,
                       "record_name": record_name, "record_bytes": len(raw_record),
                       "record_sha256": hashlib.sha256(raw_record).hexdigest(),
                       "record_members": len(parsed)}
            protected = None
            if key == (CUDA_REFERENCE_NAME, CUDA_REFERENCE_VERSION):
                require(not self.protected_reference_attempts and len(tail) == size and
                        self.retained_record_bytes + self.retained_reference_bytes +
                        CUDA_REFERENCE_IDENTITY["bytes"] <= 32 << 20, "protected_reference_retained_bound")
                self.retained_reference_bytes += CUDA_REFERENCE_IDENTITY["bytes"]
                attempt = {"reserved_member_bytes": CUDA_REFERENCE_IDENTITY["bytes"]}
                self.protected_reference_attempts.append(attempt)
                protected = prepare_reference(tail, receipt, parsed, str(self.output), self.deadline, attempt)
            with (self.output / (key[0] + ".json")).open("x") as f:
                json.dump(receipt, f, sort_keys=True, separators=(",", ":"))
            self.cache[key] = {"receipt": receipt, "rows": parsed}
            if protected is not None:
                self.cache[key]["protected_reference"] = protected
            self.emit({"event": "official_wheel_verification_complete", **receipt,
                       "protected_reference_attempts": self.protected_reference_attempts})
            require(time.monotonic() < self.deadline, "official_record_return_before_deadline")
            return self.cache[key]
        except BaseException as error:
            first_error = error
            try:
                self.emit({"event": "official_wheel_verification_failed", "name": key[0], "version": key[1],
                    "received_bytes": row["body_bytes"], "partial_sha256": digest.hexdigest(),
                    "protected_reference_attempts": self.protected_reference_attempts})
            except BaseException as log_error:
                error.add_note("official_wheel_failure_emit: " + repr(log_error))
            raise
        finally:
            try:
                response.close()
            except BaseException as close_error:
                if first_error is not None:
                    first_error.add_note("official_wheel_response_close: " + repr(close_error))
                else:
                    raise

def extract_record(tail, full_size, fetch_window=None):
    end = tail.rfind(b"PK\x05\x06")
    require(end >= 0 and end + 22 <= len(tail), "official_zip_eocd")
    _, disk, cd_disk, disk_count, count, cd_size, cd_offset, comment = struct.unpack_from("<4s4H2LH", tail, end)
    require(disk == cd_disk == 0 and disk_count == count and 0 < count < 65535 and
            end + 22 + comment == len(tail) and cd_offset + cd_size == full_size - len(tail) + end,
            "single_disk_non_zip64_wheel")
    base = full_size - len(tail)
    start = cd_offset - base
    require(start >= 0 and start + cd_size == end, "official_central_directory_in_bounded_tail")
    position, records = start, []
    for _ in range(count):
        require(position + 46 <= end, "official_cd_extent")
        item = struct.unpack_from("<4s6H3L5H2L", tail, position)
        require(item[0] == b"PK\x01\x02", "official_cd_signature")
        flags, method, crc, compressed, size = item[3], item[4], item[7], item[8], item[9]
        nlen, xlen, clen, local = item[10], item[11], item[12], item[16]
        next_position = position + 46 + nlen + xlen + clen
        require(next_position <= end and not flags & 1, "official_cd_entry_bounds")
        name = tail[position + 46:position + 46 + nlen].decode("utf-8")
        if name.endswith(".dist-info/RECORD") and name.count("/") == 1:
            records.append((name, method, crc, compressed, size, local))
        position = next_position
    require(position == end and len(records) == 1, "one_official_record")
    name, method, crc, compressed, size, local = records[0]
    require(0 <= local and local + 30 <= cd_offset and 0 < size <= RECORD_CAP and
            0 < compressed <= TAIL, "official_record_extent_bound")
    if local < base:
        require(fetch_window is not None, "official_record_tail_bound")
        length = min(cd_offset - local, 30 + 2 * 65535 + compressed)
        require(length >= 30, "official_record_window_header_bound")
        window = fetch_window(local, length)
        require(type(window) is bytes and len(window) == length,
                "official_record_window_exact_bytes")
        tail, start, local = window, cd_offset - local, 0
    else:
        local -= base
    require(local + 30 <= len(tail), "official_record_local_header_bound")
    header = struct.unpack_from("<4s5H3L2H", tail, local)
    require(header[0] == b"PK\x03\x04" and not header[2] & 1 and header[3] == method,
            "official_record_local_header")
    body = local + 30 + header[9] + header[10]
    require(tail[local + 30:local + 30 + header[9]].decode("utf-8") == name and
            body + compressed <= min(start, len(tail)), "official_record_body_extent")
    encoded = tail[body:body + compressed]
    if method == 0:
        raw = encoded
    else:
        require(method == 8, "official_record_deflate_only")
        decoder = zlib.decompressobj(-15)
        raw = decoder.decompress(encoded, RECORD_CAP + 1)
        require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
                "official_record_complete_deflate")
    require(len(raw) == size and zlib.crc32(raw) & 0xffffffff == crc, "official_record_length_crc")
    return name, raw


def parse_record(raw):
    rows = {}
    for row in csv.reader(io.StringIO(raw.decode("utf-8"), newline="")):
        require(len(row) == 3 and row[0] not in rows and "\\" not in row[0], "official_record_unique_row")
        path = PurePosixPath(row[0])
        require(not path.is_absolute() and str(path) == row[0], "official_record_relative_path")
        if row[1] == row[2] == "":
            require(row[0].endswith(".dist-info/RECORD"), "only_record_self_unhashed")
            rows[row[0]] = None
        else:
            require(row[1].startswith("sha256=") and row[2].isdigit(), "official_record_sha256_and_size")
            value = row[1][7:]
            digest = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
            require(len(digest) == 32, "official_record_digest_extent")
            rows[row[0]] = {"bytes": int(row[2]), "sha256": digest.hex()}
    require(0 < len(rows) <= 65534, "official_record_row_bound")
    return rows
