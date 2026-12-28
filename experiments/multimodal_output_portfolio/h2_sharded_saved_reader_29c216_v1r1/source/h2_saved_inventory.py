"""Checkpointed, deterministic metadata traversal of immutable saved originals.

No candidate is imported. This is not an adversarial atomic filesystem snapshot.
Files are yielded in the same component-lexicographic order as sorted(PosixPath).
Every directory iterator is consumed once, every entry is no-follow stat'ed once,
and no filesystem OSError (including an external failure) is suppressed.
"""
from pathlib import Path
import os, stat, time
import h2_saved_contract as C
import h2_saved_io as io


def word(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def walk_files(root, checkpoint, *, file_cap, byte_cap, metrics=None):
    root = Path(root)
    io.require(root.is_absolute(), 'absolute immutable inventory root')
    m = {} if metrics is None else metrics
    io.require(not m, 'one fresh traversal counter object')
    m.update(directories=0, entries=0, nofollow_entry_stats=0,
             regular_files=0, regular_bytes=0, yielded_files=0,
             maximum_directory_entries=0, maximum_depth=0,
             complete=False, order='PosixPath component lexicographic')
    seen_directories = set()

    def visit(directory, prefix, depth, expected_directory_word=None):
        checkpoint()
        io.require(depth <= C.INVENTORY_DEPTH_CAP, 'bounded inventory directory depth')
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            before = os.fstat(fd)
            io.require(stat.S_ISDIR(before.st_mode), 'actual inventory directory')
            if expected_directory_word is not None:
                io.require(word(before)==expected_directory_word, 'same enumerated child directory before descent')
            identity = (before.st_dev, before.st_ino)
            io.require(identity not in seen_directories, 'no repeated physical directory alias')
            seen_directories.add(identity)
            m['directories'] += 1
            io.require(m['directories'] <= C.INVENTORY_DIRECTORY_CAP,
                       'bounded complete directory inventory, no skipped subtree')
            m['maximum_depth'] = max(m['maximum_depth'], depth)
            rows = []
            with os.scandir(fd) as entries:
                for entry in entries:
                    checkpoint()
                    name = entry.name
                    io.require(type(name) is str and name not in ('', '.', '..')
                               and '/' not in name and '\\' not in name,
                               'one canonical inventory path component')
                    s = entry.stat(follow_symlinks=False)
                    checkpoint()
                    m['entries'] += 1
                    m['nofollow_entry_stats'] += 1
                    io.require(m['entries'] <= file_cap + C.INVENTORY_DIRECTORY_CAP,
                               'bounded encountered tree entries')
                    io.require(not stat.S_ISLNK(s.st_mode), 'no symbolic link in complete saved tree')
                    is_directory = stat.S_ISDIR(s.st_mode)
                    if not is_directory:
                        io.require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1,
                                   'single-link regular saved file; no special file')
                        m['regular_files'] += 1
                        m['regular_bytes'] += s.st_size
                        io.require(m['regular_files'] <= file_cap and m['regular_bytes'] <= byte_cap,
                                   'whole original tree file and byte caps')
                    rows.append((name, is_directory, word(s)))
            checkpoint()
            io.require(word(os.fstat(fd)) == word(before),
                       'directory entry set unchanged while listed')
        finally:
            os.close(fd)
        # Sorting a bounded in-memory directory does not hide the work alarm.
        rows.sort(key=lambda row: row[0])
        checkpoint()
        m['maximum_directory_entries'] = max(m['maximum_directory_entries'], len(rows))
        for name, is_directory, saved_word in rows:
            checkpoint()
            relative = name if not prefix else prefix + '/' + name
            io.relative(relative)
            path = root / relative
            if is_directory:
                yield from visit(path, relative, depth + 1, saved_word)
            else:
                m['yielded_files'] += 1
                yield path, relative, saved_word

    yield from visit(root, '', 0)
    checkpoint()
    io.require(m['yielded_files'] == m['regular_files'], 'every listed file yielded exactly once')
    m['complete'] = True


class Progress:
    """At most fourteen phase events; clocks are measured metadata, not cost attribution."""
    def __init__(self, state, journal, checkpoint):
        io.require(type(state) is dict and not state, 'fresh complete planner progress')
        self.state = state
        self.journal = journal
        self.checkpoint = checkpoint
        state.update(schema='ndu.H2.saved-plan.progress.v1r1', phase=None,
                     events=[], graph_headers_completed=0, inventory_records=0,
                     traversal={}, no_runtime_speed_guarantee=True)

    def mark(self, phase, boundary):
        self.checkpoint()
        io.require(boundary in ('begin', 'end') and len(self.state['events']) < 14,
                   'fixed bounded planner phase diagnostics')
        event = {'phase': phase, 'boundary': boundary,
                 'monotonic_ns': time.monotonic_ns(), 'process_cpu_ns': time.process_time_ns(),
                 'graph_headers_completed': self.state['graph_headers_completed'],
                 'inventory_records': self.state['inventory_records']}
        self.state['phase'] = phase if boundary == 'begin' else phase + '.complete'
        self.state['events'].append(event)
        self.journal.put({'kind': 'plan_progress', 'event': event})
        self.journal.flush()
