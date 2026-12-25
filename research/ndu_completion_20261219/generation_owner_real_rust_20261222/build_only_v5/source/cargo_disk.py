"""Sample only the owned Cargo tree, allowing one pinned internal LICENSE link."""
import os
from pathlib import Path
import stat
from byte_inputs import ROOT, require, check_time, stamp

ASSETS = ROOT / "execution_assets_v1"
LINK = "cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE"


def identity(st):
    return st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid


def as_probe(st):
    return dict(zip(("dev", "ino", "mode", "uid", "gid", "nlink", "size",
                     "mtime_ns", "ctime_ns"), stamp(st)))


class CargoDisk:
    def __init__(self, link_metadata, target_metadata, deadline):
        self.link_metadata, self.target_metadata = link_metadata, target_metadata
        self.deadline = deadline
        self.samples = self.completed = self.peak = 0
        self.totals = dict.fromkeys(("entries", "directories", "regular_paths",
            "regular_bytes", "link_bytes", "vanished", "open_attempts", "open_returns",
            "close_attempts", "close_returns", "lstat_calls", "fstat_calls",
            "readlink_attempts", "readlink_returns", "readlink_bytes"), 0)
        self.cleanup, self.last = [], None

    def count(self, key, amount=1):
        self.last[key] += amount
        self.totals[key] += amount

    def fstat(self, fd):
        self.count("fstat_calls")
        return os.fstat(fd)

    def lstat(self, name, fd):
        self.count("lstat_calls")
        return os.stat(name, dir_fd=fd, follow_symlinks=False)

    def open_dir(self, name, parent=None):
        check_time(self.active_deadline)
        require(self.last["open_attempts"] < 30016, "cargo_directory_open_cap")
        self.count("open_attempts")
        fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW |
                     os.O_CLOEXEC, dir_fd=parent)
        self.count("open_returns")
        return fd

    def close(self, fd):
        self.count("close_attempts")
        try:
            os.close(fd)
            self.count("close_returns")
            return True
        except BaseException as exc:
            self.cleanup.append({"type": type(exc).__name__, "message": str(exc)})
            return False

    def root_fd(self):
        fd = self.open_dir("/")
        try:
            for component in ASSETS.parts[1:]:
                child = self.open_dir(component, fd)
                closed = self.close(fd)
                fd = child
                require(closed, "cargo_ancestor_close")
            return fd
        except BaseException:
            self.close(fd)
            raise

    def walk(self, fd, relative, ancestors, strict):
        check_time(self.active_deadline)
        require(len(ancestors) <= 64 and self.last["directories"] < 30000,
                "cargo_directory_depth_count")
        self.count("directories")
        before = self.fstat(fd)
        require(stat.S_ISDIR(before.st_mode), "cargo_ordinary_directory")
        stream, primary = os.scandir(fd), None
        try:
            while True:
                check_time(self.active_deadline)
                require(self.last["entries"] < 100000, "cargo_entry_cap_before_next")
                try:
                    entry = next(stream)
                except StopIteration:
                    break
                self.count("entries")
                rel = relative + "/" + entry.name if relative else entry.name
                self.last["active_relative"] = rel
                require(len(os.fsencode(entry.name)) <= 255 and
                        len(os.fsencode(rel)) <= 4096, "cargo_name_bytes")
                try:
                    st = self.lstat(entry.name, fd)
                except FileNotFoundError:
                    if strict:
                        raise
                    self.count("vanished")
                    continue
                if stat.S_ISLNK(st.st_mode):
                    require(rel == LINK, "cargo_unapproved_symlink:" + rel)
                    require(as_probe(st) == self.link_metadata, "cargo_original_link_metadata")
                    self.count("readlink_attempts")
                    raw = os.readlink(os.fsencode(entry.name), dir_fd=fd)
                    self.count("readlink_returns")
                    self.count("readlink_bytes", len(raw))
                    require(raw == b"../LICENSE" and st.st_size == len(raw) == 10,
                            "cargo_exact_license_relation")
                    require(stamp(st) == stamp(self.lstat(entry.name, fd)), "cargo_link_unchanged")
                    target = self.lstat("LICENSE", ancestors[-1])
                    require(stat.S_ISREG(target.st_mode) and list(stamp(target)) ==
                            self.target_metadata, "cargo_owned_ordinary_license")
                    self.last["approved_links"] += 1
                    self.count("link_bytes", st.st_size)
                elif stat.S_ISDIR(st.st_mode):
                    try:
                        child = self.open_dir(entry.name, fd)
                    except FileNotFoundError:
                        if strict:
                            raise
                        self.count("vanished")
                        continue
                    try:
                        require(identity(st) == identity(self.fstat(child)),
                                "cargo_opened_directory_identity")
                        self.walk(child, rel, ancestors + [fd], strict)
                    finally:
                        closed = self.close(child)
                    require(closed, "cargo_child_close")
                else:
                    require(stat.S_ISREG(st.st_mode) and st.st_size >= 0,
                            "cargo_regular_only:" + rel)
                    self.count("regular_paths")
                    self.count("regular_bytes", st.st_size)
                    if strict:
                        require(stamp(st) == stamp(self.lstat(entry.name, fd)),
                                "cargo_closed_regular_changed")
                self.last["bytes_observed"] = self.last["regular_bytes"] + self.last["link_bytes"]
                self.peak = max(self.peak, self.last["bytes_observed"])
                require(self.last["bytes_observed"] <= 2 * 1024 ** 3,
                        "cargo_cache_old_new_targets_limit")
        except BaseException as exc:
            primary = exc
            raise
        finally:
            try:
                stream.close()
            except BaseException as exc:
                self.cleanup.append({"type": type(exc).__name__, "message": str(exc)})
                if primary is None:
                    raise
        after = self.fstat(fd)
        require(stamp(before) == stamp(after) if strict else
                identity(before) == identity(after), "cargo_directory_changed")

    def sample(self, root, deadline=None, strict=False):
        require(Path(root) == ASSETS and self.samples < 600, "cargo_fixed_root_sample_cap")
        self.samples += 1
        self.active_deadline = self.deadline if deadline is None else deadline
        self.last = dict.fromkeys(self.totals, 0)
        self.last.update({"sample": self.samples, "strict_closed_scan": strict,
            "complete": False, "first_error": None, "bytes_observed": 0,
            "approved_links": 0, "active_relative": ""})
        fd, primary = None, None
        try:
            fd = self.root_fd()
            before = self.fstat(fd)
            self.walk(fd, "", [], strict)
            require(self.last["approved_links"] == 1, "cargo_exact_one_license_link")
            again = self.root_fd()
            try:
                require(identity(before) == identity(self.fstat(again)), "cargo_root_path_identity")
            finally:
                closed = self.close(again)
            require(closed, "cargo_root_recheck_close")
            check_time(self.active_deadline)
        except BaseException as exc:
            primary = exc
            self.last["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            if fd is not None and not self.close(fd) and primary is None:
                raise RuntimeError("cargo_root_close")
        require(not self.cleanup, "cargo_meter_cleanup_error")
        self.completed += 1
        self.last["complete"] = True
        return self.last["bytes_observed"]

    def __call__(self, root):
        return self.sample(root)

    def report(self):
        return {"schema": "ndu.owner.cargo-one-license-meter.v1", "root": str(ASSETS),
            "approved_relative": LINK, "raw_target": "../LICENSE", "followed_symlinks": 0,
            "sampled_not_atomic": True, "regular_sizes_counted_by_path": True,
            "samples_attempted": self.samples, "samples_completed": self.completed,
            "peak_observed_prefix_bytes": self.peak, "totals": dict(self.totals),
            "last_sample": self.last, "cleanup_errors": list(self.cleanup)}
