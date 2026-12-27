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

