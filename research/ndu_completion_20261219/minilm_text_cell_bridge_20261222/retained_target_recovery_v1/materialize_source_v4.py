"""Create-only source_v4 for admitted warm Cargo reuse. No Owner/compiler/model execution.
Old source namespaces, bindings, failed runs and retained target remain in place.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
OLD_SOURCE, SOURCE = ROOT/"source_v3", ROOT/"source_v4"
OLD_BINDING = ROOT/"NUMERIC_BINDING.source_v3.actual.json"
NEW_BINDING = ROOT/"NUMERIC_BINDING.source_v4.actual.json"
OUTPUT = ROOT/"source_v4_materialization_v1"
RECEIPT = "MATERIALIZATION_RECEIPT.json"
OLD_FILES = {
  "CACHE_LINK_PAIRS.json": {
    "bytes": 6302,
    "sha256": "d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"
  },
  "CACHE_PLAN.json": {
    "bytes": 377242,
    "sha256": "748e757be5fa030fd420640786645a004b994b90ff810600789cc1f2559500d1"
  },
  "HOST_EPOCHS.json": {
    "bytes": 3765,
    "sha256": "fc1d51b78ca4f321b2a8e6fb06e30823a9f1301d58093ad2b397413dc22ebbd4"
  },
  "MODEL_SOURCE.json": {
    "bytes": 2151,
    "sha256": "2babe368a9319399ed0e0ffc884b69c193d95630cecea7dcb980f6542c6a1279"
  },
  "OWNER_RUNTIME.desktop.json": {
    "bytes": 2408,
    "sha256": "ea14cf4019b3897b0a9e8ec814699c97ecbe17e971d4b89686b4cbfe7cba2c3a"
  },
  "OWNER_RUNTIME.json": {
    "bytes": 2872,
    "sha256": "e431ef23efff8d98952aa55bbd588cdc3a6f5e7f4a7dcc0f351173d591d303f9"
  },
  "TOOL_PLAN.desktop.json": {
    "bytes": 13780,
    "sha256": "756f07b938c536a28c538f65c8e0ceeeea93bf9d914438b071ca055aece010b9"
  },
  "TOOL_PLAN.json": {
    "bytes": 13780,
    "sha256": "208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473"
  },
  "TREE.json": {
    "bytes": 1559865,
    "sha256": "4d23c44dbc10b20ef39a791c5da1b115bff197e484bd91bbc15acbf501f7b0e9"
  },
  "bootstrap.py": {
    "bytes": 3560,
    "sha256": "246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b"
  },
  "build_profile.py": {
    "bytes": 1895,
    "sha256": "c9b1319dedc24b56fc4a8bf95fc27aebbd01ed75ae2db577d8288d79d7720563"
  },
  "byte_inputs.py": {
    "bytes": 9429,
    "sha256": "a1bc43c3ea8e66b30a7be4d191e67774215c1eba0ab1a6fd3c0ba955509d9f65"
  },
  "empty_git_config": {
    "bytes": 0,
    "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
  },
  "minilm_disk.py": {
    "bytes": 11455,
    "sha256": "79294d3a60c2118b8f5a2c99b9d28424cb6d46bf482ffdea90804289cc26dac0"
  },
  "minilm_epoch.py": {
    "bytes": 5451,
    "sha256": "f3c4e3953d5d52ee9d6f7a17b366992190770785d96393d97e266e2947c1a817"
  },
  "minilm_guards.py": {
    "bytes": 13706,
    "sha256": "33351bce1bb233f42ecb533c907f1015d4b3bff4bac0c805fd16426596c767af"
  },
  "minilm_numeric.py": {
    "bytes": 10571,
    "sha256": "a05fa479a9fff5fc9fefe18ff51e237fb972de2e298c2ef6acf9e2040b5ef021"
  },
  "minilm_start.py": {
    "bytes": 3236,
    "sha256": "8b917f11e3ee671843798a0ee6d2571166bb22d40ec1803629804f2c13b17bfd"
  },
  "owned_command.py": {
    "bytes": 18154,
    "sha256": "e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16"
  },
  "recovered_runtime.py": {
    "bytes": 11678,
    "sha256": "93abf140d802ba69e19d37690175f7b171811b0acb3b37582ec8f97004bf4ef6"
  },
  "rescore_runtime.py": {
    "bytes": 17066,
    "sha256": "e93767e2bc6fcb14c643d76698f83561efe7fcdf04efae497fd61b1919e7baab"
  },
  "run_minilm.py": {
    "bytes": 33704,
    "sha256": "3b06d1673edea6e7f2fa3b634c2ff34405a1415e8c7b682036f94834d4203642"
  },
  "split_host.py": {
    "bytes": 13127,
    "sha256": "9227fb776ac68f0db1097ee014f72ce9246d6eda1b8f016005baced07a13774b"
  },
  "worker_checks.py": {
    "bytes": 15924,
    "sha256": "d3f4b0e2efc8d9e42272e89673a18fe7e7d3e3cca66b702354afdc0f5fc79967"
  }
}
NEW_FILES = {
  "CACHE_LINK_PAIRS.json": {
    "bytes": 6302,
    "sha256": "d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"
  },
  "CACHE_PLAN.json": {
    "bytes": 377242,
    "sha256": "748e757be5fa030fd420640786645a004b994b90ff810600789cc1f2559500d1"
  },
  "HOST_EPOCHS.json": {
    "bytes": 3765,
    "sha256": "fc1d51b78ca4f321b2a8e6fb06e30823a9f1301d58093ad2b397413dc22ebbd4"
  },
  "MODEL_SOURCE.json": {
    "bytes": 2151,
    "sha256": "2babe368a9319399ed0e0ffc884b69c193d95630cecea7dcb980f6542c6a1279"
  },
  "OWNER_RUNTIME.desktop.json": {
    "bytes": 2408,
    "sha256": "ea14cf4019b3897b0a9e8ec814699c97ecbe17e971d4b89686b4cbfe7cba2c3a"
  },
  "OWNER_RUNTIME.json": {
    "bytes": 2872,
    "sha256": "e431ef23efff8d98952aa55bbd588cdc3a6f5e7f4a7dcc0f351173d591d303f9"
  },
  "TOOL_PLAN.desktop.json": {
    "bytes": 13780,
    "sha256": "756f07b938c536a28c538f65c8e0ceeeea93bf9d914438b071ca055aece010b9"
  },
  "TOOL_PLAN.json": {
    "bytes": 13780,
    "sha256": "208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473"
  },
  "TREE.json": {
    "bytes": 1559865,
    "sha256": "4d23c44dbc10b20ef39a791c5da1b115bff197e484bd91bbc15acbf501f7b0e9"
  },
  "bootstrap.py": {
    "bytes": 3560,
    "sha256": "246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b"
  },
  "build_profile.py": {
    "bytes": 1895,
    "sha256": "c9b1319dedc24b56fc4a8bf95fc27aebbd01ed75ae2db577d8288d79d7720563"
  },
  "byte_inputs.py": {
    "bytes": 9429,
    "sha256": "46e3b7dcb9761369bc28a5579f330e160899c90512b57b8877d2b6ff36dbd164"
  },
  "empty_git_config": {
    "bytes": 0,
    "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
  },
  "minilm_disk.py": {
    "bytes": 18767,
    "sha256": "08e08469a24d36d6c17bb9890666acc5292059f71a17a5ea505ee9d7be3d27e9"
  },
  "minilm_epoch.py": {
    "bytes": 5451,
    "sha256": "f3c4e3953d5d52ee9d6f7a17b366992190770785d96393d97e266e2947c1a817"
  },
  "minilm_guards.py": {
    "bytes": 13718,
    "sha256": "516873ddf0113a76818fdddd424b40f7892bc09d82d20c181949b26f24389915"
  },
  "minilm_numeric.py": {
    "bytes": 10571,
    "sha256": "b59916bc73a75754ba38b54c790b1bba5fe5d14f778d75f2a2f9d86cd66ba98b"
  },
  "minilm_start.py": {
    "bytes": 3236,
    "sha256": "f86e29facc94b345f5cc83545e17a0ac458287649de7a78524f175846e58a0e5"
  },
  "owned_command.py": {
    "bytes": 18154,
    "sha256": "e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16"
  },
  "recovered_runtime.py": {
    "bytes": 11678,
    "sha256": "93abf140d802ba69e19d37690175f7b171811b0acb3b37582ec8f97004bf4ef6"
  },
  "rescore_runtime.py": {
    "bytes": 17066,
    "sha256": "e93767e2bc6fcb14c643d76698f83561efe7fcdf04efae497fd61b1919e7baab"
  },
  "run_minilm.py": {
    "bytes": 34221,
    "sha256": "92f9941a997cc7101ce75cfac5cee6a07ee6cdc137ba7c0f3c8713be06fe2b2a"
  },
  "split_host.py": {
    "bytes": 13127,
    "sha256": "9227fb776ac68f0db1097ee014f72ce9246d6eda1b8f016005baced07a13774b"
  },
  "warm_inventory.py": {
    "bytes": 53399,
    "sha256": "20e0069b0d9ed472a5f5994f54aa2a4ba7a58ec2af7c2b3e0f0dcf7b94fc5bc3"
  },
  "worker_checks.py": {
    "bytes": 15924,
    "sha256": "d3f4b0e2efc8d9e42272e89673a18fe7e7d3e3cca66b702354afdc0f5fc79967"
  }
}
OLD_FREEZE_PIN = {"bytes":3388,"sha256":"a11a8e39bbf88c6ccd9d04e5921a180f70cdbb928ba1bcd8b62752c407d110c1"}
NEW_FREEZE_PIN = {"bytes":3500,"sha256":"4d7875967f433658dc8b941169d61954a04c779318d2bb6c4b6bb685fbc28947"}
OLD_BINDING_PIN = {"bytes":47938,"sha256":"33832ba9f04ed5e4660ec3d3ecf994bf4655980fa8dbd16bc371d53ebb03c8db"}
NEW_BINDING_PIN = {"bytes":47938,"sha256":"ba71ee4ceddbd65f4a4df0cf18146f531f83d634b6f37dfc33fdbfed9dfda5d7"}
PARENT_SOURCE_INDEX = {"blob":"d2ba7ca595e143605427d93fb938d57a76fbd632","bytes":5673,"sha256":"dd73648c247b204ae808a65a43bd865d5008e9e90a37303800010bfa5281f7a2"}
CHANGES = [
  {
    "name": "byte_inputs.py",
    "count": 1,
    "old_ascii": "import time\n\nROOT = Path(\"/home/qian-qi/.cache/ndu-mm384-split-282018-v2\")\nSOURCE = ROOT / \"source_v3\"\nPYTHON = Path(\"/usr/bin/python3.14\")\nGIT = Path(\"/usr/bin/git\")\nTREE_LIMIT = 128 * 1024 ** 2\n",
    "new_ascii": "import time\n\nROOT = Path(\"/home/qian-qi/.cache/ndu-mm384-split-282018-v2\")\nSOURCE = ROOT / \"source_v4\"\nPYTHON = Path(\"/usr/bin/python3.14\")\nGIT = Path(\"/usr/bin/git\")\nTREE_LIMIT = 128 * 1024 ** 2\n"
  },
  {
    "name": "minilm_disk.py",
    "count": 1,
    "old_ascii": "        require(root.resolve(strict=True) == root, \"canonical_owned_root\")\n        row = {\"root\": str(root), \"strict\": strict, \"complete\": False, \"entries\": 0,\n               \"directories\": 0, \"bytes\": 0, \"vanished\": 0, \"first_error\": None,\n               \"metadata_sha256\": None, \"active_feature_sockets\": []}\n        self.last[\"roots\"][label] = row\n        digest = sha256()\n        root_before = root.lstat()\n        require(stat.S_ISDIR(root_before.st_mode), \"ordinary_owned_root\")\n\n        def add_identity(relative, st):\n            encoded = json.dumps([relative, list(stamp(st))],\n                                 ensure_ascii=True, separators=(\",\", \":\")).encode()\n            digest.update(encoded + b\"\\n\")\n\n        def walk_error(exc):\n            if not strict and isinstance(exc, FileNotFoundError):\n                row[\"vanished\"] += 1\n            else:\n                raise exc\n\n        try:\n            for directory, dirs, files in os.walk(root, followlinks=False, onerror=walk_error):\n                check_time(deadline)\n                row[\"directories\"] += 1\n                require(row[\"directories\"] <= 30000, \"owned_directory_count\")\n                directory = Path(directory)\n                relative_directory = directory.relative_to(root).as_posix()\n                require(len(directory.relative_to(root).parts) <= 64 and\n                        directory.resolve(strict=False) == directory, \"owned_depth_and_directory\")\n                try:\n                    before = directory.lstat()\n                except FileNotFoundError:\n                    if strict:\n                        raise\n                    row[\"vanished\"] += 1\n                    continue\n                require(stat.S_ISDIR(before.st_mode), \"owned_ordinary_directory\")\n                add_identity(relative_directory + \"/\", before)\n                for name in list(dirs):\n                    if (directory / name).is_symlink():\n                        dirs.remove(name)\n                        files.append(name)\n                dirs.sort()\n                for name in sorted(files):\n                    check_time(deadline)\n                    row[\"entries\"] += 1\n                    require(row[\"entries\"] <= 100000, \"owned_entry_count\")\n                    path = directory / name\n                    try:\n                        st = path.lstat()\n                    except FileNotFoundError:\n                        if strict:\n                            raise\n                        row[\"vanished\"] += 1\n                        continue\n                    relative = path.relative_to(root).as_posix()\n                    require(len(os.fsencode(relative)) <= 4096, \"owned_path_bound\")\n                    if stat.S_ISLNK(st.st_mode):\n                        self.license_link(path, relative, root, label, st, deadline)\n                    elif stat.S_ISSOCK(st.st_mode):\n                        parts = path.relative_to(ROOT).parts\n                        require(not strict and label == \"minilm\" and len(parts) == 4\n                            and parts[:2] == (\"integration_run_v1\", \"tmp\")\n",
    "new_ascii": "        require(root.resolve(strict=True) == root, \"canonical_owned_root\")\n        row = {\"root\": str(root), \"strict\": strict, \"complete\": False, \"entries\": 0,\n               \"directories\": 0, \"bytes\": 0, \"vanished\": 0, \"first_error\": None,\n               \"metadata_sha256\": None, \"active_feature_sockets\": [], \"cleanup_errors\": [],\n               \"walk_api\": {\"directory_open_attempts\": 0, \"directory_opens\": 0,\n                   \"directory_close_attempts\": 0, \"directory_closes\": 0,\n                   \"directory_fds_live\": 0, \"directory_fds_peak\": 0,\n                   \"scandir_attempts\": 0, \"scandir_opens\": 0, \"scandir_closes\": 0,\n                   \"next_attempts\": 0, \"names_observed\": 0, \"nofollow_stats\": 0,\n                   \"fstats\": 0, \"directory_identity_revisits\": 0,\n                   \"counts_are_API_observations_not_physical_IO\": True}}\n        self.last[\"roots\"][label] = row\n        digest = sha256()\n        root_before = root.lstat()\n        require(stat.S_ISDIR(root_before.st_mode), \"ordinary_owned_root\")\n        api = row[\"walk_api\"]\n        directory_identities = set()\n        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC\n\n        def add_identity(relative, st):\n            encoded = json.dumps([relative, list(stamp(st))],\n                                 ensure_ascii=True, separators=(\",\", \":\")).encode()\n            digest.update(encoded + b\"\\n\")\n\n        def same_directory(a, b):\n            return (stat.S_ISDIR(a.st_mode) and stat.S_ISDIR(b.st_mode) and\n                    (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino))\n\n        def named_stat(parent_fd, name):\n            check_time(deadline)\n            api[\"nofollow_stats\"] += 1\n            return os.stat(name, dir_fd=parent_fd, follow_symlinks=False)\n\n        def descriptor_stat(fd):\n            check_time(deadline)\n            api[\"fstats\"] += 1\n            return os.fstat(fd)\n\n        def open_directory(parent_fd, name):\n            check_time(deadline)\n            require(api[\"directory_fds_live\"] < 66, \"owned_directory_fd_bound\")\n            api[\"directory_open_attempts\"] += 1\n            fd = os.open(name, flags, dir_fd=parent_fd)\n            api[\"directory_opens\"] += 1\n            api[\"directory_fds_live\"] += 1\n            api[\"directory_fds_peak\"] = max(api[\"directory_fds_peak\"],\n                                             api[\"directory_fds_live\"])\n            return fd\n\n        def close_directory(fd, primary):\n            api[\"directory_close_attempts\"] += 1\n            try:\n                os.close(fd)\n                api[\"directory_closes\"] += 1\n                api[\"directory_fds_live\"] -= 1\n            except BaseException as exc:\n                row[\"cleanup_errors\"].append(\n                    {\"where\": \"directory_close\", \"type\": type(exc).__name__,\n                     \"message\": str(exc)})\n                if primary is None:\n                    raise\n\n        def collect_names(fd):\n            check_time(deadline)\n            api[\"scandir_attempts\"] += 1\n            iterator = os.scandir(fd)\n            api[\"scandir_opens\"] += 1\n            primary = None\n            dirs, files = [], []\n            try:\n                while True:\n                    check_time(deadline)\n                    api[\"next_attempts\"] += 1\n                    require(api[\"next_attempts\"] <= 160000, \"owned_scandir_next_bound\")\n                    try:\n                        entry = next(iterator)\n                    except StopIteration:\n                        break\n                    api[\"names_observed\"] += 1\n                    require(api[\"names_observed\"] <= 130000,\n                            \"owned_directory_and_file_name_bound\")\n                    name = entry.name\n                    require(type(name) is str and name not in (\"\", \".\", \"..\") and\n                            \"/\" not in name and \"\\x00\" not in name, \"ordinary_entry_name\")\n                    # Symlink directories are files here; they receive the original\n                    # exact license-link checks and are never opened as directories.\n                    (dirs if entry.is_dir(follow_symlinks=False) else files).append(name)\n                dirs.sort()\n                files.sort()\n                return dirs, files\n            except BaseException as exc:\n                primary = exc\n                raise\n            finally:\n                try:\n                    iterator.close()\n                    api[\"scandir_closes\"] += 1\n                except BaseException as exc:\n                    row[\"cleanup_errors\"].append(\n                        {\"where\": \"scandir_close\", \"type\": type(exc).__name__,\n                         \"message\": str(exc)})\n                    if primary is None:\n                        raise\n\n        def walk(parent_fd, name, relative_directory, depth):\n            check_time(deadline)\n            require(depth <= 64, \"owned_depth_and_directory\")\n            try:\n                named_before = named_stat(parent_fd, name)\n                require(stat.S_ISDIR(named_before.st_mode), \"owned_ordinary_directory\")\n                fd = open_directory(parent_fd, name)\n            except FileNotFoundError:\n                if strict:\n                    raise\n                row[\"vanished\"] += 1\n                return\n            primary = None\n            try:\n                before = descriptor_stat(fd)\n                require(same_directory(named_before, before), \"opened_owned_directory\")\n                if strict:\n                    require(stamp(named_before) == stamp(before), \"opened_directory_metadata\")\n                row[\"directories\"] += 1\n                require(row[\"directories\"] <= 30000, \"owned_directory_count\")\n                identity = (before.st_dev, before.st_ino)\n                if identity in directory_identities:\n                    api[\"directory_identity_revisits\"] += 1\n                directory_identities.add(identity)\n                # Every named directory is counted and traversed. Inode identity is\n                # never used to deduplicate bytes or skip an alias.\n                add_identity(relative_directory + \"/\", before)\n                dirs, files = collect_names(fd)\n                for name_here in files:\n                    check_time(deadline)\n                    row[\"entries\"] += 1\n                    require(row[\"entries\"] <= 100000, \"owned_entry_count\")\n                    try:\n                        st = named_stat(fd, name_here)\n                    except FileNotFoundError:\n                        if strict:\n                            raise\n                        row[\"vanished\"] += 1\n                        continue\n                    relative = (name_here if relative_directory == \".\" else\n                                relative_directory + \"/\" + name_here)\n                    require(len(os.fsencode(relative)) <= 4096, \"owned_path_bound\")\n                    if stat.S_ISLNK(st.st_mode):\n                        path = root / relative\n                        self.license_link(path, relative, root, label, st, deadline)\n                        require(stamp(named_stat(fd, name_here)) == stamp(st),\n                                \"anchored_owned_symlink\")\n                    elif stat.S_ISSOCK(st.st_mode):\n                        path = root / relative\n                        parts = path.relative_to(ROOT).parts\n                        require(not strict and label == \"minilm\" and len(parts) == 4\n                            and parts[:2] == (\"integration_run_v1\", \"tmp\")\n"
  },
  {
    "name": "minilm_disk.py",
    "count": 1,
    "old_ascii": "                            and parts[3] == \"feature.sock\" and st.st_size == 0\n                            and st.st_nlink == 1 and stat.S_IMODE(st.st_mode) == 0o600\n                            and st.st_uid == os.getuid(), \"only_live_original_feature_socket\")\n                        parent = path.parent.lstat()\n                        require(stat.S_ISDIR(parent.st_mode)\n                            and stat.S_IMODE(parent.st_mode) == 0o700\n                            and parent.st_uid == os.getuid()\n                            and path.parent.resolve(strict=True) == path.parent,\n                            \"original_feature_socket_private_parent\")\n                        row[\"active_feature_sockets\"].append(relative)\n                        require(len(row[\"active_feature_sockets\"]) <= 1,\n                                \"one_sequential_original_feature_service\")\n                    else:\n                        require(stat.S_ISREG(st.st_mode) and st.st_size >= 0 and\n                                path.resolve(strict=False) == path, \"owned_regular_only\")\n                        if strict:\n                            require(stamp(st) == stamp(path.lstat()), \"closed_file_metadata\")\n                    add_identity(relative, st)\n                    row[\"bytes\"] += st.st_size\n                    if label in ACTIVE_ROOTS:\n",
    "new_ascii": "                            and parts[3] == \"feature.sock\" and st.st_size == 0\n                            and st.st_nlink == 1 and stat.S_IMODE(st.st_mode) == 0o600\n                            and st.st_uid == os.getuid(), \"only_live_original_feature_socket\")\n                        parent = descriptor_stat(fd)\n                        require(stat.S_ISDIR(parent.st_mode)\n                            and stat.S_IMODE(parent.st_mode) == 0o700\n                            and parent.st_uid == os.getuid()\n                            and path.parent.resolve(strict=True) == path.parent\n                            and same_directory(parent, path.parent.lstat()),\n                            \"original_feature_socket_private_parent\")\n                        row[\"active_feature_sockets\"].append(relative)\n                        require(len(row[\"active_feature_sockets\"]) <= 1,\n                                \"one_sequential_original_feature_service\")\n                    else:\n                        require(stat.S_ISREG(st.st_mode) and st.st_size >= 0,\n                                \"owned_regular_only\")\n                        if strict:\n                            require(stamp(st) == stamp(named_stat(fd, name_here)),\n                                    \"closed_file_metadata\")\n                    add_identity(relative, st)\n                    row[\"bytes\"] += st.st_size\n                    if label in ACTIVE_ROOTS:\n"
  },
  {
    "name": "minilm_disk.py",
    "count": 1,
    "old_ascii": "                    total = prefix_bytes + row[\"bytes\"]\n                    self.peak = max(self.peak, total)\n                    require(total <= AGGREGATE_LIMIT, \"isolated_aggregate_20GiB\")\n                if strict:\n                    require(stamp(before) == stamp(directory.lstat()), \"closed_directory_metadata\")\n            if strict:\n                require(stamp(root_before) == stamp(root.lstat()), \"closed_root_metadata\")\n            row[\"metadata_sha256\"] = digest.hexdigest()\n            if label in RETAINED_ROOTS:\n                identity = {\"bytes\": row[\"bytes\"], \"entries\": row[\"entries\"],\n",
    "new_ascii": "                    total = prefix_bytes + row[\"bytes\"]\n                    self.peak = max(self.peak, total)\n                    require(total <= AGGREGATE_LIMIT, \"isolated_aggregate_20GiB\")\n                for child in dirs:\n                    child_relative = (child if relative_directory == \".\" else\n                                      relative_directory + \"/\" + child)\n                    walk(fd, child, child_relative, depth + 1)\n                after_fd = descriptor_stat(fd)\n                require(same_directory(before, after_fd), \"held_owned_directory_identity\")\n                try:\n                    after_name = named_stat(parent_fd, name)\n                except FileNotFoundError:\n                    if strict:\n                        raise\n                    # The already-counted prefix remains charged. This is a live\n                    # sampled walk, never an atomic or exclusive tree snapshot.\n                    row[\"vanished\"] += 1\n                else:\n                    require(same_directory(before, after_name), \"named_owned_directory_identity\")\n                    if strict:\n                        require(stamp(before) == stamp(after_fd) == stamp(after_name),\n                                \"closed_directory_metadata\")\n            except BaseException as exc:\n                primary = exc\n                raise\n            finally:\n                close_directory(fd, primary)\n\n        parent_fd = None\n        primary = None\n        try:\n            parent = root.parent\n            require(parent.resolve(strict=True) == parent, \"canonical_owned_parent\")\n            parent_before = parent.lstat()\n            require(stat.S_ISDIR(parent_before.st_mode), \"ordinary_owned_parent\")\n            parent_fd = open_directory(None, str(parent))\n            require(same_directory(parent_before, descriptor_stat(parent_fd)),\n                    \"opened_owned_parent\")\n            walk(parent_fd, root.name, \".\", 0)\n            require(root.resolve(strict=True) == root and\n                    same_directory(root_before, root.lstat()), \"closed_owned_root_name\")\n            require(parent.resolve(strict=True) == parent and\n                    same_directory(parent_before, parent.lstat()) and\n                    same_directory(parent_before, descriptor_stat(parent_fd)),\n                    \"closed_owned_parent_name\")\n            if strict:\n                require(stamp(root_before) == stamp(root.lstat()), \"closed_root_metadata\")\n        except BaseException as exc:\n            primary = exc\n            row[\"first_error\"] = {\"type\": type(exc).__name__, \"message\": str(exc)}\n            raise\n        finally:\n            if parent_fd is not None:\n                try:\n                    close_directory(parent_fd, primary)\n                except BaseException as exc:\n                    if row[\"first_error\"] is None:\n                        row[\"first_error\"] = {\"type\": type(exc).__name__, \"message\": str(exc)}\n                    raise\n        try:\n            row[\"metadata_sha256\"] = digest.hexdigest()\n            if label in RETAINED_ROOTS:\n                identity = {\"bytes\": row[\"bytes\"], \"entries\": row[\"entries\"],\n"
  },
  {
    "name": "minilm_disk.py",
    "count": 1,
    "old_ascii": "                    row[\"retained_identity_delta\"].update(before_sha256=original[\"metadata_sha256\"],\n                        after_sha256=identity[\"metadata_sha256\"], exact_changed_paths=None)\n                require(identity == self.retained_metadata[label], \"retained_failed_root_unchanged\")\n            row[\"complete\"] = True\n            return row[\"bytes\"]\n        except BaseException as exc:\n            row[\"first_error\"] = {\"type\": type(exc).__name__, \"message\": str(exc)}\n            raise\n\n\n    def check_free(self, deadline, where, force=False):\n        check_time(deadline)\n        now = time.monotonic_ns()\n",
    "new_ascii": "                    row[\"retained_identity_delta\"].update(before_sha256=original[\"metadata_sha256\"],\n                        after_sha256=identity[\"metadata_sha256\"], exact_changed_paths=None)\n                require(identity == self.retained_metadata[label], \"retained_failed_root_unchanged\")\n            require(api[\"directory_fds_live\"] == 0 and\n                    api[\"directory_opens\"] == api[\"directory_closes\"] and\n                    api[\"scandir_opens\"] == api[\"scandir_closes\"], \"closed_owned_scan_descriptors\")\n            row[\"complete\"] = True\n            return row[\"bytes\"]\n    \n        except BaseException as exc:\n            row[\"first_error\"] = {\"type\": type(exc).__name__, \"message\": str(exc)}\n            raise\n\n    def check_free(self, deadline, where, force=False):\n        check_time(deadline)\n        now = time.monotonic_ns()\n"
  },
  {
    "name": "minilm_guards.py",
    "count": 1,
    "old_ascii": "SOURCE = bio.SOURCE\nTREE = ROOT / \"checkout_v1\"\nCACHE = ROOT / \"cargo_home\"\nBUILD = ROOT / \"build_run_v2\"\nINTEGRATION = ROOT / \"integration_run_v1\"\nTARGET = BUILD / \"target\"\nTOOLCHAIN = Path(\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu\")\nGIB = 1 << 30\n\n",
    "new_ascii": "SOURCE = bio.SOURCE\nTREE = ROOT / \"checkout_v1\"\nCACHE = ROOT / \"cargo_home\"\nBUILD = ROOT / \"build_run_v3\"\nINTEGRATION = ROOT / \"integration_run_v1\"\nTARGET = ROOT / \"build_run_v2/target\"\nTOOLCHAIN = Path(\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu\")\nGIB = 1 << 30\n\n"
  },
  {
    "name": "minilm_numeric.py",
    "count": 1,
    "old_ascii": "                \"approved_fixed_integration\")\n        OUTPUT.mkdir(mode=0o700)\n        made = True\n        binding, binding_row = read_json(ROOT/\"NUMERIC_BINDING.source_v3.actual.json\", work,\n                                         auth[\"numeric_binding\"], 4 << 20)\n        binding_pin = binding_row[\"pin\"]\n        require(binding[\"schema\"] == \"hepta.minilm.inputs-and-current-epoch.v1\"\n",
    "new_ascii": "                \"approved_fixed_integration\")\n        OUTPUT.mkdir(mode=0o700)\n        made = True\n        binding, binding_row = read_json(ROOT/\"NUMERIC_BINDING.source_v4.actual.json\", work,\n                                         auth[\"numeric_binding\"], 4 << 20)\n        binding_pin = binding_row[\"pin\"]\n        require(binding[\"schema\"] == \"hepta.minilm.inputs-and-current-epoch.v1\"\n"
  },
  {
    "name": "minilm_numeric.py",
    "count": 1,
    "old_ascii": "            try:\n                model_snapshot(binding, final, record[\"model_after\"])\n                require(record[\"model_before\"] == record[\"model_after\"], \"same_model_before_after\")\n                actual, _, _ = bio.read_file(ROOT/\"NUMERIC_BINDING.source_v3.actual.json\", final, 4 << 20)\n                require(actual == binding_pin, \"same_numeric_input_binding_after\")\n            except BaseException as exc:\n                record_error(record, exc)\n",
    "new_ascii": "            try:\n                model_snapshot(binding, final, record[\"model_after\"])\n                require(record[\"model_before\"] == record[\"model_after\"], \"same_model_before_after\")\n                actual, _, _ = bio.read_file(ROOT/\"NUMERIC_BINDING.source_v4.actual.json\", final, 4 << 20)\n                require(actual == binding_pin, \"same_numeric_input_binding_after\")\n            except BaseException as exc:\n                record_error(record, exc)\n"
  },
  {
    "name": "minilm_start.py",
    "count": 1,
    "old_ascii": "import time\n\nROOT = Path(\"/home/qian-qi/.cache/ndu-mm384-split-282018-v2\")\nSOURCE = ROOT/\"source_v3\"\nOBS = {\"opens\": 0, \"requested_bytes\": 0, \"returned_bytes\": 0, \"files\": {}}\n\n\n",
    "new_ascii": "import time\n\nROOT = Path(\"/home/qian-qi/.cache/ndu-mm384-split-282018-v2\")\nSOURCE = ROOT/\"source_v4\"\nOBS = {\"opens\": 0, \"requested_bytes\": 0, \"returned_bytes\": 0, \"files\": {}}\n\n\n"
  },
  {
    "name": "minilm_start.py",
    "count": 1,
    "old_ascii": "        _, observed = read(SOURCE/name, 4 << 20)\n        need(observed == pin, \"frozen_source_SHA:\" + name)\n    stage = \"integration\" if mode == \"numeric\" else mode\n    _, pin = read(ROOT/(\"AUTH_build_v2.json\" if stage == \"build\" else \"AUTH_integration_v1.json\"), 65536)\n    need(pin[\"sha256\"] == auth_sha, \"Root_selected_AUTH\")\n    sys.path.insert(0, str(SOURCE))\n    module = importlib.import_module(\"minilm_numeric\" if mode == \"numeric\" else \"run_minilm\")\n",
    "new_ascii": "        _, observed = read(SOURCE/name, 4 << 20)\n        need(observed == pin, \"frozen_source_SHA:\" + name)\n    stage = \"integration\" if mode == \"numeric\" else mode\n    _, pin = read(ROOT/(\"AUTH_build_v3.json\" if stage == \"build\" else \"AUTH_integration_v1.json\"), 65536)\n    need(pin[\"sha256\"] == auth_sha, \"Root_selected_AUTH\")\n    sys.path.insert(0, str(SOURCE))\n    module = importlib.import_module(\"minilm_numeric\" if mode == \"numeric\" else \"run_minilm\")\n"
  },
  {
    "name": "run_minilm.py",
    "count": 1,
    "old_ascii": "        and summary[\"constructor_attempts\"] == summary[\"constructor_returns\"] == 1\n        and summary[\"forward_attempts\"] == summary[\"forward_returns\"] == 0,\n        \"actual_observer_child_terminal_summary\")\n    binding, row = read_json(ROOT/\"NUMERIC_BINDING.source_v3.actual.json\", deadline,\n                             auth[\"numeric_binding\"], 4 << 20)\n    observed[\"inputs\"][\"numeric_binding\"] = row\n    expected = decode(raw[\"numeric/NUMERIC_BINDING.candidate.json\"])\n",
    "new_ascii": "        and summary[\"constructor_attempts\"] == summary[\"constructor_returns\"] == 1\n        and summary[\"forward_attempts\"] == summary[\"forward_returns\"] == 0,\n        \"actual_observer_child_terminal_summary\")\n    binding, row = read_json(ROOT/\"NUMERIC_BINDING.source_v4.actual.json\", deadline,\n                             auth[\"numeric_binding\"], 4 << 20)\n    observed[\"inputs\"][\"numeric_binding\"] = row\n    expected = decode(raw[\"numeric/NUMERIC_BINDING.candidate.json\"])\n"
  },
  {
    "name": "run_minilm.py",
    "count": 1,
    "old_ascii": "        \"owner_runtime_before\": {}, \"owner_runtime_after\": {},\n        \"compiler_before\": None, \"compiler_after\": None, \"artifact\": None,\n        \"observer_before\": {}, \"observer_after\": {}}\n    auth = tree = cache = host = None\n    auth_pin = None\n    meter = None\n    created = False\n    try:\n        require(mode in (\"build\", \"integration\") and not os.path.lexists(output),\n            \"fresh_fixed_qualification_stage\")\n        auth, auth_row = read_json(ROOT/(\"AUTH_build_v2.json\" if mode == \"build\" else \"AUTH_integration_v1.json\"), work)\n        auth_pin = auth_row[\"pin\"]\n        require(auth_pin[\"sha256\"] == auth_sha and auth[\"schema\"] == \"hepta.minilm.qualification-AUTH.v1\"\n            and auth[\"approved\"] is True and auth[\"source_review_complete\"] is True\n",
    "new_ascii": "        \"owner_runtime_before\": {}, \"owner_runtime_after\": {},\n        \"compiler_before\": None, \"compiler_after\": None, \"artifact\": None,\n        \"observer_before\": {}, \"observer_after\": {}}\n    auth = tree = cache = host = warm = None\n    auth_pin = None\n    meter = None\n    created = False\n    try:\n        require(mode in (\"build\", \"integration\") and not os.path.lexists(output),\n            \"fresh_fixed_qualification_stage\")\n        auth, auth_row = read_json(ROOT/(\"AUTH_build_v3.json\" if mode == \"build\" else \"AUTH_integration_v1.json\"), work)\n        auth_pin = auth_row[\"pin\"]\n        require(auth_pin[\"sha256\"] == auth_sha and auth[\"schema\"] == \"hepta.minilm.qualification-AUTH.v1\"\n            and auth[\"approved\"] is True and auth[\"source_review_complete\"] is True\n"
  },
  {
    "name": "run_minilm.py",
    "count": 1,
    "old_ascii": "            and auth[\"cargo_home\"] == str(CACHE) and auth[\"target\"] == str(TARGET),\n            \"Root_approved_exact_stage\")\n        source_snapshot(freeze, freeze_pin, work, record[\"source_before\"])\n        require(len(freeze[\"files\"]) == 24, \"fixed_split_flat_source_count\")\n        host, host_row = split_host.load_host(mode, work, freeze)\n        require(auth[\"compiler_profile\"] == host[\"compiler_profile_pin\"],\n                \"stage_actual_host_compiler_profile\")\n",
    "new_ascii": "            and auth[\"cargo_home\"] == str(CACHE) and auth[\"target\"] == str(TARGET),\n            \"Root_approved_exact_stage\")\n        source_snapshot(freeze, freeze_pin, work, record[\"source_before\"])\n        require(len(freeze[\"files\"]) == 25, \"fixed_split_flat_source_count\")\n        host, host_row = split_host.load_host(mode, work, freeze)\n        require(auth[\"compiler_profile\"] == host[\"compiler_profile_pin\"],\n                \"stage_actual_host_compiler_profile\")\n"
  },
  {
    "name": "run_minilm.py",
    "count": 1,
    "old_ascii": "        tree_snapshot(tree, work, record[\"tree_before\"])\n        if mode == \"build\":\n            cache, _ = read_json(SOURCE/\"CACHE_PLAN.json\", work)\n            cache_snapshot(cache, work, record[\"cache_before\"], initial=True)\n            require(not os.path.lexists(TARGET), \"new_isolated_Cargo_target\")\n        meter = split_host.SplitDisk(final, mode)\n        meter.check_free(work, \"initial\", force=True)\n        meter.sample(ROOT, work, strict=True)\n",
    "new_ascii": "        tree_snapshot(tree, work, record[\"tree_before\"])\n        if mode == \"build\":\n            cache, _ = read_json(SOURCE/\"CACHE_PLAN.json\", work)\n            # Original cache function and exact ten-alias rules remain unchanged.\n            cache_snapshot(cache, work, record[\"cache_before\"], initial=False)\n            import warm_inventory as warm\n            record[\"warm_admission\"] = {}\n            warm.admit_for_build(auth[\"accepted_warm\"], work, record[\"warm_admission\"],\n                                 __import__(\"minilm_disk\"), freeze[\"files\"][\"warm_inventory.py\"])\n        meter = split_host.SplitDisk(final, mode)\n        meter.check_free(work, \"initial\", force=True)\n        meter.sample(ROOT, work, strict=True)\n"
  },
  {
    "name": "run_minilm.py",
    "count": 1,
    "old_ascii": "        record_error(record, exc)\n    finally:\n        for label, action in (\n            (\"artifact\", lambda: artifact_after(record[\"artifact\"], final)\n                if record[\"artifact\"] and record[\"artifact\"].get(\"retained\") else None),\n            (\"transfer\", lambda: split_host.transfer_after(record, final)),\n",
    "new_ascii": "        record_error(record, exc)\n    finally:\n        for label, action in (\n            (\"warm_originals\", lambda: warm.immutable_after_Cargo(auth[\"accepted_warm\"], final,\n                record[\"warm_admission\"]) if warm and\n                record.get(\"warm_admission\", {}).get(\"admitted\") is True else None),\n            (\"artifact\", lambda: artifact_after(record[\"artifact\"], final)\n                if record[\"artifact\"] and record[\"artifact\"].get(\"retained\") else None),\n            (\"transfer\", lambda: split_host.transfer_after(record, final)),\n"
  },
  {
    "name": "run_minilm.py",
    "count": 1,
    "old_ascii": "                require(pin == row[\"pin\"] and metadata == row[\"metadata\"], \"selected_packet_after\")\n            require(not any((output/\"tmp\").iterdir()), \"original_test_TMPDIR_closed_empty\")\n            if auth_pin is not None:\n                pin, _, _ = bio.read_file(ROOT/(\"AUTH_build_v2.json\" if mode == \"build\" else \"AUTH_integration_v1.json\"), final, 65536)\n                require(pin == auth_pin, \"AUTH_after\")\n        except BaseException as exc:\n            record_error(record, exc)\n",
    "new_ascii": "                require(pin == row[\"pin\"] and metadata == row[\"metadata\"], \"selected_packet_after\")\n            require(not any((output/\"tmp\").iterdir()), \"original_test_TMPDIR_closed_empty\")\n            if auth_pin is not None:\n                pin, _, _ = bio.read_file(ROOT/(\"AUTH_build_v3.json\" if mode == \"build\" else \"AUTH_integration_v1.json\"), final, 65536)\n                require(pin == auth_pin, \"AUTH_after\")\n        except BaseException as exc:\n            record_error(record, exc)\n"
  }
]
STDIN_CAP, READ_CAP, WRITE_CAP, RECEIPT_CAP = 128 << 10, 16 << 20, 4 << 20, 128 << 10
FREE_FLOOR = 12 << 30
START = time.monotonic()
WORK, FINAL = START + 90, START + 110
IO = dict(read_requested_bytes=0, read_returned_bytes=0, read_calls=0,
          write_bytes=0, write_calls=0, opens=0, closes=0, fsyncs=0,
          directory_scans=0, directory_next_calls=0, directory_closes=0)
CLEANUP, CREATED = [], {}
REPORT = {"schema":"hepta.minilm.warm-target-source-v4-materialization.v1",
    "pre_receipt_checks_passed":False,"first_error":None,"late_error":None,"errors":[],
    "compile_only":[],"old_inputs_before":{},"old_inputs_after":{},
    "old_inventory_before":None,"old_inventory_after":None,
    "new_scan1":{},"new_scan2":{},"source":str(SOURCE),
    "old_source_preserved":None,"lock_opened_or_modified":False,
    "old_binding_written":False,"run_created":False,
    "Owner_calls":0,"compiler_calls":0,"model_calls":0,"science_calls":0,
    "network":0,"subprocess":0,"cleanup":CLEANUP}


def need(ok, why):
    if not ok:
        raise ValueError(why)

def clock(deadline):
    need(time.monotonic() < deadline, "materialization_absolute_deadline")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out

def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))

def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"

def note(exc, late=False):
    item = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if REPORT["first_error"] is None:
        REPORT["first_error"] = item
    if late and REPORT["late_error"] is None:
        REPORT["late_error"] = item
    if len(REPORT["errors"]) < 32:
        REPORT["errors"].append(item)

def hex64(x):
    return type(x) is str and len(x) == 64 and set(x) <= set("0123456789abcdef")

def opened(path, flags, mode=0o600, dir_fd=None):
    need(IO["opens"] < 256, "explicit_open_cap")
    IO["opens"] += 1
    return os.open(path, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode, dir_fd=dir_fd)

def closed(fd, primary):
    if fd is None:
        return primary
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"type": type(exc).__name__, "message": str(exc)[:1000]})
        if primary is None:
            primary = exc
    return primary

def fsynced(fd):
    need(IO["fsyncs"] < 128, "fsync_cap")
    IO["fsyncs"] += 1
    os.fsync(fd)

def read_fd(fd, size, deadline):
    chunks, count = [], 0
    while True:
        clock(deadline)
        ask = min(65536, size - count + 1)
        need(ask > 0 and IO["read_calls"] < 1024 and
             IO["read_requested_bytes"] + ask <= READ_CAP, "read_request_cap")
        IO["read_calls"] += 1
        IO["read_requested_bytes"] += ask
        raw = os.read(fd, ask)
        IO["read_returned_bytes"] += len(raw)
        count += len(raw)
        need(count <= size, "no_read_growth")
        if not raw:
            break
        chunks.append(raw)
    need(count == size, "full_read_to_EOF")
    return b"".join(chunks)

def read_regular(path, expected, deadline, require_mode=False):
    clock(deadline)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and not any(p.is_symlink() for p in (path, *path.parents)), "canonical_no_symlink")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_uid == os.getuid() and before.st_size == expected["bytes"]
         and before.st_size <= 4 << 20, "owned_single_link_bounded_regular")
    if require_mode:
        need(stat.S_IMODE(before.st_mode) == 0o600, "file_mode600")
    fd, primary, raw = None, None, None
    cleanup_at = len(CLEANUP)
    try:
        fd = opened(path, os.O_RDONLY)
        need(stamp(os.fstat(fd)) == stamp(before), "opened_read_identity")
        raw = read_fd(fd, before.st_size, deadline)
        need(pin(raw) == expected and stamp(os.fstat(fd)) == stamp(before)
             and stamp(path.lstat()) == stamp(before), "full_pin_and_metadata_stable")
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    need(len(CLEANUP) == cleanup_at, "late_read_close")
    return raw, {"pin": pin(raw), "metadata": stamp(before)}

def write_new(directory_fd, directory, name, raw, deadline):
    clock(deadline)
    path = directory / name
    key = str(path.relative_to(ROOT))
    need(key not in CREATED and type(raw) is bytes
         and IO["write_bytes"] + len(raw) <= WRITE_CAP, "whole_create_only_write_cap")
    row = {"intended": pin(raw), "created": False, "complete": False}
    CREATED[key] = row
    fd, primary, pos = None, None, 0
    cleanup_at = len(CLEANUP)
    try:
        fd = opened(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, dir_fd=directory_fd)
        row["created"] = True
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o600
             and st.st_nlink == 1 and st.st_uid == os.getuid(), "created_mode_owner_link")
        while pos < len(raw):
            clock(deadline)
            need(IO["write_calls"] < 1024, "write_call_cap")
            IO["write_calls"] += 1
            n = os.write(fd, raw[pos:pos+65536])
            need(0 < n <= min(65536, len(raw)-pos), "write_progress")
            pos += n
            IO["write_bytes"] += n
        fsynced(fd)
        after = os.fstat(fd)
        need(after.st_size == len(raw) and stamp(path.lstat()) == stamp(after),
             "written_path_identity")
        row["write_metadata"] = stamp(after)
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    need(len(CLEANUP) == cleanup_at, "late_write_close")
    row["complete"] = True
    return row



def inventory(path, limit):
    clock(FINAL)
    need(path.resolve(strict=True) == path and not path.is_symlink(), "canonical_inventory")
    before = path.lstat()
    need(stat.S_ISDIR(before.st_mode), "inventory_directory")
    rows, iterator, primary = {}, None, None
    try:
        need(IO["directory_scans"]<16,"directory_scan_cap")
        IO["directory_scans"] += 1
        iterator = os.scandir(path)
        while True:
            clock(FINAL)
            need(IO["directory_next_calls"]<1024,"directory_next_cap")
            IO["directory_next_calls"] += 1
            try:
                item = next(iterator)
            except StopIteration:
                break
            need(len(rows)<limit and item.name not in rows,"bounded_inventory")
            rows[item.name] = stamp(item.stat(follow_symlinks=False))
    except BaseException as exc:
        primary = exc
    finally:
        if iterator is not None:
            try:
                iterator.close()
                IO["directory_closes"] += 1
            except BaseException as exc:
                CLEANUP.append({"type":type(exc).__name__,"message":str(exc)[:1000]})
                if primary is None:
                    primary = exc
    if primary is not None:
        raise primary
    rows = dict(sorted(rows.items()))
    need(stamp(path.lstat()) == stamp(before), "directory_stable_during_inventory")
    return {"directory": stamp(before), "entries": rows}

def old_source_inventory():
    row = inventory(OLD_SOURCE, 64)
    need(set(row["entries"]) == set(OLD_FILES) | {"SOURCE_FREEZE.json"},
         "preserved_source_v3_exact25_inventory")
    # source_v1 and its runtime lock are outside this read set and remain untouched.
    return row

def source_set():
    row = inventory(SOURCE, 64)
    need(stat.S_IMODE(row["directory"][2])==0o700 and row["directory"][3]==os.getuid(),
         "new_source_owned700_directory")
    need(set(row["entries"]) == set(NEW_FILES) | {"SOURCE_FREEZE.json"},
         "new_exact26_source_inventory")
    return row

def scan_new(expected, deadline):
    source_set()
    out = {}
    for relative, wanted in expected.items():
        _, out[relative] = read_regular(ROOT/relative, wanted, deadline, True)
    need(len(out) == 27, "all27_new_payloads")
    return out

def read_config():
    need(len(sys.argv) == 3 and sys.argv[1] == "--config-sha" and hex64(sys.argv[2]),
         "one_complete_CONFIG_digest")
    chunks, total = [], 0
    while True:
        clock(WORK)
        ask = min(65536, STDIN_CAP-total+1)
        need(ask > 0 and IO["read_calls"] < 1024 and
             IO["read_requested_bytes"]+ask <= READ_CAP, "stdin_read_cap")
        IO["read_calls"] += 1
        IO["read_requested_bytes"] += ask
        raw = os.read(0, ask)
        IO["read_returned_bytes"] += len(raw)
        total += len(raw)
        need(total <= STDIN_CAP, "small_complete_CONFIG")
        if not raw:
            break
        chunks.append(raw)
    raw = b"".join(chunks)
    need(pin(raw)["sha256"] == sys.argv[2], "actual_CONFIG_full_SHA")
    cfg = decode(raw)
    need(type(cfg) is dict and set(cfg) == {
        "schema","approved","host","source_publication","parent_source_index",
        "old_freeze","new_freeze","old_binding","new_binding","new_warm_source"},
        "exact_materialization_CONFIG")
    need(cfg["schema"] == "hepta.minilm.warm-target-source-v4-config.v1"
         and cfg["approved"] is True and cfg["host"] in ("desktop","rog"),
         "Root_selected_source_materialization")
    commit = cfg["source_publication"]
    need(type(commit) is str and len(commit) == 40 and
         set(commit) <= set("0123456789abcdef") and commit != "0"*40,
         "actual_normal_source_publication")
    need(cfg["parent_source_index"] == PARENT_SOURCE_INDEX and
         cfg["old_freeze"] == OLD_FREEZE_PIN and cfg["new_freeze"] == NEW_FREEZE_PIN and
         cfg["old_binding"] == OLD_BINDING_PIN and cfg["new_binding"] == NEW_BINDING_PIN,
         "exact_parent_and_successor_pins")
    item = cfg["new_warm_source"]
    need(type(item) is dict and set(item) == {"pin","raw_utf8"} and
         item["pin"] == NEW_FILES["warm_inventory.py"] and type(item["raw_utf8"]) is str and
         pin(item["raw_utf8"].encode("utf-8")) == NEW_FILES["warm_inventory.py"],
         "exact_frozen_warm_module_source_not_execution")
    executable, minor = ("/usr/bin/python3.12",(3,12)) if cfg["host"]=="desktop" else (
        "/usr/bin/python3.14",(3,14))
    need(sys.executable == executable and sys.version_info[:2] == minor,
         "selected_original_host_controller")
    REPORT.update(config_pin=pin(raw), host=cfg["host"], source_publication=commit)
    return cfg



def prepare_payloads(cfg):
    old_expected = {"source_v3/"+name: wanted for name,wanted in OLD_FILES.items()}
    old_expected["source_v3/SOURCE_FREEZE.json"] = OLD_FREEZE_PIN
    old_expected[OLD_BINDING.name] = OLD_BINDING_PIN
    raw_inputs = {}
    for relative, wanted in old_expected.items():
        raw, observed = read_regular(ROOT/relative, wanted, WORK)
        raw_inputs[relative] = raw
        REPORT["old_inputs_before"][relative] = observed
    need(len(raw_inputs) == 26 and sum(len(v) for v in raw_inputs.values()) == 2202447,
         "complete26_pinned_parent_inputs")
    host_map = decode(raw_inputs["source_v3/HOST_EPOCHS.json"])
    host = host_map["hosts"]["build" if cfg["host"]=="desktop" else "integration"]
    need(host["ready"] is True and host["host_alias"] == cfg["host"]
         and host["hostname"] == os.uname().nodename
         and host["machine"] == os.uname().machine == "x86_64"
         and host["control_version"] == sys.version, "same_selected_host_controller_identity")
    old_freeze = raw_inputs["source_v3/SOURCE_FREEZE.json"]
    f = decode(old_freeze)
    need(type(f) is dict and set(f) == {"schema","source_root","files","numeric_source_files"}
         and f["schema"] == "hepta.minilm.qualification-freeze.v1"
         and f["source_root"] == str(OLD_SOURCE) and f["files"] == OLD_FILES
         and len(f["numeric_source_files"]) == 4, "exact_parent_freeze_with_four_v6_pins")
    payload = {}
    for name, wanted in NEW_FILES.items():
        if name == "warm_inventory.py":
            body = cfg["new_warm_source"]["raw_utf8"].encode("utf-8")
        else:
            body = raw_inputs["source_v3/"+name]
            for row in (item for item in CHANGES if item["name"]==name):
                before, after = row["old_ascii"].encode("ascii"), row["new_ascii"].encode("ascii")
                need(row["count"]==1 and body.count(before)==1, "one_exact_source_splice:"+name)
                body = body.replace(before, after, 1)
        need(pin(body) == wanted, "whole_successor_source_pin:"+name)
        if name.endswith(".json"):
            decode(body)
        payload["source_v4/"+name] = body
    wanted_freeze = dict(f, source_root=str(SOURCE), files=NEW_FILES)
    new_freeze = (json.dumps(wanted_freeze, ensure_ascii=True, separators=(",", ":"),
                             allow_nan=False) + "\n").encode("utf-8")
    need(pin(new_freeze) == NEW_FREEZE_PIN and decode(new_freeze) == wanted_freeze,
         "exact_successor_freeze_preserves_all_four_numeric_sources")
    payload["source_v4/SOURCE_FREEZE.json"] = new_freeze
    old_binding = raw_inputs[OLD_BINDING.name]
    need(old_binding.count(str(OLD_SOURCE).encode("ascii")) == 1, "one_binding_local_source")
    new_binding = old_binding.replace(str(OLD_SOURCE).encode("ascii"), str(SOURCE).encode("ascii"))
    binding = decode(old_binding)
    wanted_binding = dict(binding)
    wanted_binding["runtime"] = dict(binding["runtime"])
    wanted_binding["runtime"]["allowed_roots"] = list(binding["runtime"]["allowed_roots"])
    need(wanted_binding["runtime"]["allowed_roots"][-2:] == [
         str(OLD_SOURCE), str(ROOT/"checkout_v1")], "original_two_local_namespace_roots")
    wanted_binding["runtime"]["allowed_roots"][-2] = str(SOURCE)
    need(pin(new_binding) == NEW_BINDING_PIN and decode(new_binding) == wanted_binding,
         "binding_only_one_local_source_relocation")
    payload[NEW_BINDING.name] = new_binding
    need(len(payload) == 27 and sum(len(v) for v in payload.values()) == 2263799,
         "exact27_successor_payload_bytes")
    for relative, body in payload.items():
        if relative.endswith(".py"):
            clock(WORK)
            code = compile(body, str(ROOT/relative), "exec", dont_inherit=True, optimize=0)
            del code
            REPORT["compile_only"].append({"name":relative,"pin":pin(body)})
    need(len(REPORT["compile_only"]) == 15, "all15_Python_compile_only_before_any_write")
    return payload, {name:pin(raw) for name,raw in payload.items()}



def check_root_delta(before, after, complete):
    old = before["entries"]
    now = after["entries"]
    additions = {"source_v4", NEW_BINDING.name, OUTPUT.name}
    need(set(old) <= set(now) and set(now)-set(old) <= additions, "no_old_root_entry_removed_or_extra_added")
    for name, metadata in old.items():
        need(now[name] == metadata, "old_root_entry_metadata_preserved:"+name)
    if complete:
        need(set(now)-set(old) == additions, "exact_three_new_root_entries")

def main():
    root_fd = source_fd = output_fd = None
    cfg = expected = None
    old_root = None
    primary = None
    made_output = False
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
             and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and os.getpriority(os.PRIO_PROCESS,0) == 10,
             "fixed_isolated_controller_flags")
        cfg = read_config()
        need(ROOT.resolve(strict=True) == ROOT and ROOT.is_dir()
             and not any(p.is_symlink() for p in (ROOT,*ROOT.parents))
             and ROOT.lstat().st_uid == os.getuid(), "same_canonical_owned_existing_root")
        need(all(not os.path.lexists(p) for p in (SOURCE,NEW_BINDING,OUTPUT,
                 ROOT/"build_run_v3",ROOT/"integration_run_v1")),
             "new_outputs_absent_and_no_new_qualification_started")
        old_root = inventory(ROOT,256)
        REPORT["old_root_before"] = old_root
        REPORT["old_inventory_before"] = old_source_inventory()
        payload, expected = prepare_payloads(cfg)
        free = os.statvfs(ROOT)
        REPORT["free_before"] = free.f_bavail*free.f_frsize
        need(REPORT["free_before"] >= FREE_FLOOR+WRITE_CAP,
             "unchanged12GiB_floor_plus_materialization_write_headroom")
        os.umask(0o077)
        root_fd = opened(ROOT, os.O_RDONLY|os.O_DIRECTORY)
        need(stamp(os.fstat(root_fd))==old_root["directory"], "opened_original_root_identity")
        os.mkdir(OUTPUT.name,0o700,dir_fd=root_fd)
        made_output = True
        output_fd = opened(OUTPUT.name,os.O_RDONLY|os.O_DIRECTORY,dir_fd=root_fd)
        os.mkdir(SOURCE.name,0o700,dir_fd=root_fd)
        source_fd = opened(SOURCE.name,os.O_RDONLY|os.O_DIRECTORY,dir_fd=root_fd)
        for fd,path in ((source_fd,SOURCE),(output_fd,OUTPUT)):
            st = os.fstat(fd)
            need(stamp(st)==stamp(path.lstat()), "created_directory_open_path_identity")
            need(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode)==0o700
                 and st.st_uid==os.getuid(), "fresh_owned700_directories")
        for relative in sorted(payload):
            if relative.startswith("source_v4/"):
                write_new(source_fd,SOURCE,Path(relative).name,payload[relative],WORK)
            else:
                need(relative == NEW_BINDING.name,"only_new_binding_sidecar")
                write_new(root_fd,ROOT,relative,payload[relative],WORK)
        for fd in (source_fd,output_fd,root_fd):
            fsynced(fd)
        REPORT["new_scan1"] = scan_new(expected,WORK)
        for relative,row in REPORT["new_scan1"].items():
            need(CREATED[relative]["write_metadata"]==row["metadata"],
                 "written_payload_readback_identity:"+relative)
        need(len(REPORT["new_scan1"])==27 and len(CREATED)==27
             and all(r["complete"] for r in CREATED.values()), "first_whole27_payload_scan")
    except BaseException as exc:
        primary = exc
        note(exc)
    finally:
        for relative, first in REPORT["old_inputs_before"].items():
            try:
                _, last = read_regular(ROOT/relative,first["pin"],FINAL)
                REPORT["old_inputs_after"][relative] = last
                need(first==last,"old_parent_input_unchanged:"+relative)
            except BaseException as exc:
                note(exc)
        if REPORT["old_inventory_before"] is not None:
            try:
                REPORT["old_inventory_after"] = old_source_inventory()
                need(REPORT["old_inventory_before"] == REPORT["old_inventory_after"],
                     "old_source_v3_inventory_preserved")
            except BaseException as exc:
                note(exc)
        if len(REPORT["new_scan1"])==27:
            try:
                REPORT["new_scan2"] = scan_new(expected,FINAL)
                need(REPORT["new_scan1"]==REPORT["new_scan2"], "second_whole27_payload_scan")
            except BaseException as exc:
                note(exc)
        if old_root is not None:
            try:
                REPORT["old_root_after"] = inventory(ROOT,256)
                check_root_delta(old_root,REPORT["old_root_after"],False)
            except BaseException as exc:
                note(exc)
        for fd in (source_fd,output_fd,root_fd):
            primary = closed(fd,primary)
        if primary is not None and REPORT["first_error"] is None:
            note(primary)
    success = (REPORT["first_error"] is None and not CLEANUP and expected is not None
        and len(REPORT["old_inputs_before"])==len(REPORT["old_inputs_after"])==26
        and REPORT["old_inputs_before"]==REPORT["old_inputs_after"]
        and REPORT["new_scan1"]==REPORT["new_scan2"] and len(REPORT["new_scan2"])==27
        and IO["opens"]==IO["closes"])
    receipt_pin = None


    REPORT["pre_receipt_checks_passed"] = success
    REPORT["old_source_preserved"] = (REPORT["old_inventory_before"] is not None
        and REPORT["old_inventory_before"]==REPORT["old_inventory_after"]
        and len(REPORT["old_inputs_before"])==len(REPORT["old_inputs_after"])==26
        and REPORT["old_inputs_before"]==REPORT["old_inputs_after"])
    REPORT["created_prefix"] = {name:dict(row) for name,row in CREATED.items()}
    REPORT["io_before_receipt"] = dict(IO)
    REPORT["elapsed_before_receipt"] = time.monotonic()-START
    REPORT["receipt_scope"] = "immutable snapshot before receipt write/readback/close; terminal summary and H exit also required"
    REPORT["old_freeze_pin"],REPORT["new_freeze_pin"] = OLD_FREEZE_PIN,NEW_FREEZE_PIN
    REPORT["old_binding_pin"],REPORT["new_binding_pin"] = OLD_BINDING_PIN,NEW_BINDING_PIN
    final_fd = None
    if made_output:
        try:
            clock(FINAL)
            need(OUTPUT.resolve(strict=True)==OUTPUT and not OUTPUT.is_symlink(),
                 "same_created_receipt_directory")
            st = OUTPUT.lstat()
            need(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode)==0o700
                 and st.st_uid==os.getuid(), "receipt_directory_owned700")
            body = canonical(REPORT)
            need(len(body)<=RECEIPT_CAP,"bounded_immutable_receipt")
            final_fd = opened(OUTPUT,os.O_RDONLY|os.O_DIRECTORY)
            need(stamp(os.fstat(final_fd))==stamp(st),"receipt_directory_open_identity")
            write_new(final_fd,OUTPUT,RECEIPT,body,FINAL)
            fsynced(final_fd)
            receipt_pin = pin(body)
            _,first = read_regular(OUTPUT/RECEIPT,receipt_pin,FINAL,True)
            _,last = read_regular(OUTPUT/RECEIPT,receipt_pin,FINAL,True)
            need(first==last and first["metadata"]==CREATED[str((OUTPUT/RECEIPT).relative_to(ROOT))]["write_metadata"],
                 "receipt_two_full_reads_and_metadata")
            if success:
                source_set()
                receipt_set = inventory(OUTPUT,4)
                need(set(receipt_set["entries"])=={RECEIPT},"exact_one_receipt_output")
                check_root_delta(old_root,inventory(ROOT,256),True)
                need(all(not os.path.lexists(p) for p in (
                    ROOT/"build_run_v3",ROOT/"integration_run_v1")),
                    "new_original13_attempt_still_not_started")
                free = os.statvfs(ROOT)
                REPORT["free_after"] = free.f_bavail*free.f_frsize
                need(REPORT["free_after"]>=FREE_FLOOR,"unchanged12GiB_final_floor")
        except BaseException as exc:
            success = False
            note(exc,True)
        finally:
            last_error = closed(final_fd,None)
            if last_error is not None:
                success = False
                note(last_error,True)
    else:
        success = False

    try:
        clock(FINAL)
        need(not CLEANUP and IO["opens"]==IO["closes"]
             and IO["directory_scans"]==IO["directory_closes"],"all_explicit_FDs_and_iterators_closed_without_error")
    except BaseException as exc:
        success = False
        note(exc,True)
    summary = {"schema":"hepta.minilm.warm-target-source-v4-terminal.v1",
        "passed":success and REPORT["first_error"] is None,
        "host":REPORT.get("host"),"source":str(SOURCE),"new_binding":str(NEW_BINDING),
        "receipt_path":str(OUTPUT/RECEIPT),"receipt_pin":receipt_pin,
        "payload_count":27,"payload_bytes":2263799,
        "created_complete":sum(int(row["complete"]) for row in CREATED.values()),
        "Python_compile_only":len(REPORT["compile_only"]),
        "old_source_preserved":REPORT["old_source_preserved"],
        "first_error":REPORT["first_error"],"late_error":REPORT["late_error"],
        "cleanup_errors":len(CLEANUP),"io":dict(IO),
        "free_before":REPORT.get("free_before"),"free_after":REPORT.get("free_after"),
        "elapsed_seconds":time.monotonic()-START,
        "Owner_calls":0,"compiler_calls":0,"model_calls":0,"science_calls":0,
        "network":0,"subprocess":0}
    raw = canonical(summary)
    need(len(raw)<=8192,"bounded_terminal_stdout")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if summary["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
