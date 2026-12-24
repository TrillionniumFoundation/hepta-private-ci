"""SOURCE ONLY: sampled Linux shared-anonymous data provenance.
No file-content, creator-library, or continuous-nonexecution claim.
"""
import ctypes
import mmap
import os
import re
import stat
import sys
import time

SENTINEL = "/dev/zero (deleted)"
PAGE, MAX_RAW, MAX_REGION, MAX_TOTAL, MAX_COUNT = 4096, 8 << 20, 16 << 20, 64 << 20, 64
READ_CHUNK, MAX_READS = 65536, 4096
LINE = re.compile(r"([0-9a-f]{1,16})-([0-9a-f]{1,16}) ([r-][w-][x-][sp]) "
                  r"([0-9a-f]{1,16}) ([0-9a-f]{1,8}):([0-9a-f]{1,8}) "
                  r"([0-9]{1,20})(?: +(.*))?")


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def check_time(deadline):
    need(time.monotonic() < deadline, "shared_anon_deadline")


def parse(line):
    match = LINE.fullmatch(line)
    need(match is not None, "shared_anon_maps_grammar")
    lo, hi, perms, offset, major, minor, inode, name = match.groups()
    row = {"start": int(lo, 16), "end": int(hi, 16), "permissions": perms,
           "offset": int(offset, 16), "dev": [int(major, 16), int(minor, 16)],
           "inode": int(inode), "pathname": name or ""}
    need(row["start"] < row["end"] and row["inode"] < 1 << 64,
         "shared_anon_numeric_bounds")
    return row


def shape(row):
    need(row["pathname"] == SENTINEL, "shared_anon_exact_pseudo_name")
    need(row["permissions"] == "rw-s", "shared_anon_shared_readwrite_nonexecute")
    need(row["offset"] == 0, "shared_anon_zero_offset")
    need(0 < row["inode"] < 1 << 64, "shared_anon_backing_inode")
    length = row["end"] - row["start"]
    need(row["start"] % PAGE == row["end"] % PAGE == 0 and
         0 < length <= MAX_REGION, "shared_anon_page_extent")
    need(row["dev"][0] == 0 and row["dev"][1] > 0, "shared_anon_pseudo_device")


def validate(row, reference, observed):
    """Decision inputs come only from the pinned live collector in production."""
    shape(row)
    ref = reference["row"]
    shape(ref)
    need(reference["page_size"] == PAGE and ref["end"] - ref["start"] == PAGE,
         "shared_anon_controlled_reference_extent")
    need(reference["constructor"] == "mmap(-1,PAGE,MAP_SHARED|MAP_ANONYMOUS,PROT_READ|PROT_WRITE)",
         "shared_anon_controlled_reference_constructor")
    need(reference["link"] == SENTINEL, "shared_anon_controlled_reference_link")
    need(row["dev"] == ref["dev"] and row["inode"] != ref["inode"],
         "shared_anon_same_internal_device_distinct_live_inode")
    need(observed["first_link"] == observed["second_link"] == SENTINEL,
         "shared_anon_live_exact_map_files_links")
    need(stat.S_ISLNK(observed["link_lstat_mode"]), "shared_anon_map_files_is_link")
    need(observed["later_row"] == row, "shared_anon_range_metadata_stable")
    return {"classification": "sampled_shared_anonymous_data", "row": row,
            "live_observation": observed, "content_identity_claimed": False,
            "creator_library_claimed": None, "continuous_nonexecution_claimed": False}


def read_maps(deadline):
    check_time(deadline)
    fd = os.open("/proc/self/maps", os.O_RDONLY | os.O_CLOEXEC)
    primary = None
    try:
        data = bytearray()
        for _ in range(MAX_READS):
            check_time(deadline)
            block = os.read(fd, min(READ_CHUNK, MAX_RAW - len(data) + 1))
            check_time(deadline)
            need(len(data) + len(block) <= MAX_RAW, "shared_anon_complete_maps_bound")
            if not block:
                break
            data.extend(block)
        else:
            need(False, "shared_anon_maps_read_count")
        raw = bytes(data)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as close_error:
            if primary is None:
                raise
            primary.add_note("shared_anon_maps_close_failed: " + repr(close_error))
    check_time(deadline)
    need(raw.endswith(b"\n"), "shared_anon_complete_maps_line")
    rows = [parse(line) for line in raw.decode("utf-8").splitlines()]
    need(len(rows) <= 65536, "shared_anon_maps_row_bound")
    previous_end = 0
    for row in rows:
        need(row["start"] >= previous_end, "shared_anon_maps_order")
        previous_end = row["end"]
    return raw, rows


def link_path(row):
    return "/proc/self/map_files/%x-%x" % (row["start"], row["end"])


def observe_many(rows, reference, deadline):
    need(0 < len(rows) <= MAX_COUNT and
         sum(r["end"] - r["start"] for r in rows) <= MAX_TOTAL,
         "shared_anon_observation_extent_bound")
    need(len({(r["start"], r["end"]) for r in rows}) == len(rows),
         "shared_anon_unique_ranges")
    before = []
    for row in rows:
        try:
            check_time(deadline)
            shape(row)
            path = link_path(row)
            link, metadata = os.readlink(path), os.lstat(path)
            before.append({"first_link": link, "link_lstat_mode": metadata.st_mode,
                           "link_inode_not_backing_inode": metadata.st_ino})
        except BaseException as error:
            error.mapping_row = dict(row)
            raise
    raw, later = read_maps(deadline)
    byrange = {(r["start"], r["end"]): r for r in later}
    accepted = []
    for row, observation in zip(rows, before):
        try:
            same = byrange.get((row["start"], row["end"]))
            need(same is not None, "shared_anon_live_exact_range")
            observation.update(second_link=os.readlink(link_path(row)), later_row=same)
            check_time(deadline)
            accepted.append(validate(row, reference, observation))
        except BaseException as error:
            error.mapping_row = dict(row)
            raise
    return accepted, raw


class Reference:
    """One owned 4 KiB mapping; neither opens a device nor follows map_files links."""
    def __init__(self, deadline):
        self.mapping, self.closed, self.record, self.raw = None, False, None, None
        need(sys.platform == "linux" and os.sysconf("SC_PAGE_SIZE") == PAGE,
             "shared_anon_linux_4k_profile")
        check_time(deadline)
        try:
            self.mapping = mmap.mmap(-1, PAGE, flags=mmap.MAP_SHARED | mmap.MAP_ANONYMOUS,
                                     prot=mmap.PROT_READ | mmap.PROT_WRITE)
            cell = ctypes.c_ubyte.from_buffer(self.mapping)
            address = ctypes.addressof(cell)
            del cell
            raw, rows = read_maps(deadline)
            matches = [r for r in rows if r["start"] == address and r["end"] == address + PAGE]
            need(len(matches) == 1, "shared_anon_owned_reference_range")
            row = matches[0]
            shape(row)
            link = os.readlink(link_path(row))
            need(link == SENTINEL, "shared_anon_owned_reference_link")
            self.record = {"constructor":
                "mmap(-1,PAGE,MAP_SHARED|MAP_ANONYMOUS,PROT_READ|PROT_WRITE)",
                "page_size": PAGE, "row": row, "link": link,
                "kernel_release": os.uname().release}
            self.raw = raw
            check_time(deadline)
        except BaseException as first_error:
            try:
                self.close()
            except BaseException as cleanup_error:
                first_error.add_note("shared_anon_cleanup_failed: " + repr(cleanup_error))
            raise

    def close(self):
        if self.mapping is not None:
            self.mapping.close()
        self.closed = self.mapping is None or self.mapping.closed

    def __enter__(self):
        return self

    def __exit__(self, kind, value, tb):
        try:
            self.close()
        except BaseException as cleanup_error:
            if value is None:
                raise
            value.add_note("shared_anon_cleanup_failed: " + repr(cleanup_error))
