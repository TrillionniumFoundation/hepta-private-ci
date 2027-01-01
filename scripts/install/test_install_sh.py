#!/usr/bin/env python3

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import textwrap
import unittest


INSTALL_SCRIPT = Path(__file__).with_name("install.sh")
VERSION = "0.142.5"
MISMATCH_VERSION = "0.145.0"


class InstallShTest(unittest.TestCase):
    def test_metadata_fetch_failure_is_not_reported_as_missing_assets(self) -> None:
        result, requests = run_installer(VERSION, metadata_failure=True)

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            requests,
            [
                "https://api.github.com/repos/openai/codex/releases/tags/"
                f"rust-v{VERSION}"
            ],
        )
        self.assertIn(
            f"Could not fetch GitHub release metadata for Codex {VERSION}",
            result.stderr,
        )
        self.assertNotIn("Could not find Codex package", result.stderr)

    def test_exact_release_opt_out_uses_github_metadata_once(self) -> None:
        result, requests = run_installer(VERSION, use_mirror=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            requests,
            [
                "https://api.github.com/repos/openai/codex/releases/tags/"
                f"rust-v{VERSION}",
                "https://github.com/openai/codex/releases/download/"
                f"rust-v{VERSION}/codex-package_SHA256SUMS",
            ],
        )
        self.assertIn(f"Resolved version: {VERSION}", result.stdout)

    def test_alpha_hotfix_release_is_valid(self) -> None:
        version = "0.145.0-alpha.23.1"
        result, requests = run_installer(version)

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            requests,
            [
                "https://api.github.com/repos/openai/codex/releases/tags/"
                f"rust-v{version}",
                "https://github.com/openai/codex/releases/download/"
                f"rust-v{version}/codex-package_SHA256SUMS",
            ],
        )
        self.assertIn(f"Resolved version: {version}", result.stdout)

    def test_latest_release_reuses_version_metadata(self) -> None:
        result, requests = run_installer("latest")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            requests,
            [
                "https://api.github.com/repos/openai/codex/releases/latest",
                "https://github.com/openai/codex/releases/download/"
                f"rust-v{VERSION}/codex-package_SHA256SUMS",
            ],
        )
        self.assertIn(f"Resolved version: {VERSION}", result.stdout)

    def test_compact_metadata_is_independent_of_field_order(self) -> None:
        result, requests = run_installer(
            "latest", metadata_json=release_metadata(compact=True, reorder=True)
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            requests,
            [
                "https://api.github.com/repos/openai/codex/releases/latest",
                "https://github.com/openai/codex/releases/download/"
                f"rust-v{VERSION}/codex-package_SHA256SUMS",
            ],
        )
        self.assertIn(f"Resolved version: {VERSION}", result.stdout)

    def test_json_like_strings_and_nested_fields_do_not_define_assets(self) -> None:
        result, requests = run_installer(
            VERSION, metadata_json=legacy_release_metadata_with_decoys()
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(requests), 2)
        self.assertIn("/codex-npm-", requests[1])
        self.assertNotIn("codex-package_SHA256SUMS", requests[1])

    def test_macos_install_exposes_code_mode_host_beside_codex(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(root)

            result, _requests = run_installer_in(
                root,
                VERSION,
                metadata_json=metadata_json,
                archive_path=archive_path,
                checksum_path=checksum_path,
                force_macos=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            install_bin = root / "install-bin"
            current = root / "codex-home" / "packages" / "standalone" / "current"
            codex_path = install_bin / "codex"
            host_path = install_bin / "codex-code-mode-host"
            self.assertEqual(os.readlink(codex_path), str(current / "bin" / "codex"))
            self.assertEqual(
                os.readlink(host_path),
                str(current / "bin" / "codex-code-mode-host"),
            )
            self.assertTrue(os.access(host_path, os.X_OK))

    def test_activation_restores_prior_links_on_failure_and_commits_on_success(
        self,
    ) -> None:
        for prior_layout, next_layout in (
            (None, "package"),
            ("package", "package"),
            ("legacy", "package"),
            ("package", "legacy"),
        ):
            for fail_visible_command in (True, False):
                with self.subTest(
                    prior=prior_layout,
                    next=next_layout,
                    fail_visible_command=fail_visible_command,
                ):
                    with tempfile.TemporaryDirectory() as temp_dir:
                        root = Path(temp_dir)
                        current = (
                            root / "codex-home" / "packages" / "standalone" / "current"
                        )
                        visible_codex = root / "install-bin" / "codex"
                        visible_host = root / "install-bin" / "codex-code-mode-host"
                        paths = (current, visible_codex, visible_host)
                        if prior_layout is not None:
                            create_installed_release(root, prior_layout)
                        prior_links = tuple(read_link_or_absent(path) for path in paths)

                        if next_layout == "package":
                            archive, checksum, metadata = create_package_release(
                                root, fail_visible_command=fail_visible_command
                            )
                            installer_args = {
                                "archive_path": archive,
                                "checksum_path": checksum,
                            }
                        else:
                            archive, metadata = create_legacy_release(
                                root, fail_visible_command=fail_visible_command
                            )
                            installer_args = {"legacy_archive_path": archive}
                        result, _requests = run_installer_in(
                            root,
                            VERSION,
                            metadata_json=metadata,
                            force_macos=True,
                            **installer_args,
                        )

                        if fail_visible_command:
                            self.assertNotEqual(result.returncode, 0)
                            self.assertIn(
                                "fixture: visible command failed",
                                result.stderr,
                            )
                            self.assertEqual(
                                tuple(read_link_or_absent(path) for path in paths),
                                prior_links,
                            )
                            self.assertNotIn("installed successfully", result.stdout)
                        else:
                            self.assertEqual(result.returncode, 0, result.stderr)
                            release_dir = (
                                current.parent
                                / "releases"
                                / f"{VERSION}-aarch64-apple-darwin"
                            )
                            codex_relative = (
                                "bin/codex" if next_layout == "package" else "codex"
                            )
                            self.assertEqual(os.readlink(current), str(release_dir))
                            self.assertEqual(
                                os.readlink(visible_codex),
                                str(current / codex_relative),
                            )
                            self.assertEqual(
                                read_link_or_absent(visible_host),
                                str(current / "bin/codex-code-mode-host")
                                if next_layout == "package"
                                else None,
                            )
                        if prior_layout is not None:
                            prior_release = (
                                current.parent
                                / "releases"
                                / "0.100.0-aarch64-apple-darwin"
                            )
                            prior_binary = prior_release / (
                                "bin/codex" if prior_layout == "package" else "codex"
                            )
                            self.assertEqual(
                                prior_binary.read_text(encoding="utf-8"),
                                "#!/bin/sh\nprintf 'codex-cli 0.100.0\\n'\n",
                            )

    def test_same_release_replacement_restores_contents_and_reopens(self) -> None:
        for prior_layout, next_layout in (
            ("package", "package"),
            ("legacy", "legacy"),
            ("legacy", "package"),
            ("package", "legacy"),
        ):
            for fail_visible_command in (True, False):
                with self.subTest(
                    prior=prior_layout,
                    next=next_layout,
                    fail_visible_command=fail_visible_command,
                ):
                    with tempfile.TemporaryDirectory() as temp_dir:
                        root = Path(temp_dir)
                        release_dir = create_same_version_installed_release(
                            root,
                            prior_layout,
                        )
                        current = release_dir.parent.parent / "current"
                        visible_codex = root / "install-bin" / "codex"
                        visible_host = root / "install-bin" / "codex-code-mode-host"
                        paths = (current, visible_codex, visible_host)
                        prior_links = tuple(read_link_or_absent(path) for path in paths)
                        prior_contents = snapshot_release_tree(release_dir)
                        committed_contents = None

                        for attempt, should_fail in (
                            ("replace", fail_visible_command),
                            ("reopen", False),
                        ):
                            inputs = root / attempt
                            inputs.mkdir()
                            if next_layout == "package":
                                archive, checksum, metadata = create_package_release(
                                    inputs,
                                    fail_visible_command=should_fail,
                                )
                                installer_args = {
                                    "archive_path": archive,
                                    "checksum_path": checksum,
                                }
                            else:
                                archive, metadata = create_legacy_release(
                                    inputs,
                                    fail_visible_command=should_fail,
                                )
                                installer_args = {"legacy_archive_path": archive}
                            result, _requests = run_installer_in(
                                root,
                                VERSION,
                                metadata_json=metadata,
                                force_macos=True,
                                **installer_args,
                            )

                            if should_fail:
                                self.assertNotEqual(result.returncode, 0)
                                self.assertIn(
                                    "fixture: visible command failed",
                                    result.stderr,
                                )
                                self.assertEqual(
                                    snapshot_release_tree(release_dir),
                                    prior_contents,
                                )
                                self.assertEqual(
                                    tuple(read_link_or_absent(path) for path in paths),
                                    prior_links,
                                )
                                self.assertNotIn(
                                    "installed successfully",
                                    result.stdout,
                                )
                            else:
                                self.assertEqual(result.returncode, 0, result.stderr)
                                codex_relative = (
                                    "bin/codex" if next_layout == "package" else "codex"
                                )
                                self.assertEqual(
                                    tuple(read_link_or_absent(path) for path in paths),
                                    (
                                        str(release_dir),
                                        str(current / codex_relative),
                                        str(current / "bin/codex-code-mode-host")
                                        if next_layout == "package"
                                        else None,
                                    ),
                                )
                                self.assertEqual(
                                    (release_dir / codex_relative).read_text(),
                                    codex_fixture_script(fail_visible_command=False),
                                )
                                self.assertFalse((release_dir / "preserved").exists())
                                contents = snapshot_release_tree(release_dir)
                                if committed_contents is not None:
                                    self.assertEqual(contents, committed_contents)
                                committed_contents = contents
                            visible = subprocess.run(
                                [str(visible_codex), "--version"],
                                capture_output=True,
                                check=False,
                                text=True,
                            )
                            self.assertEqual(visible.returncode, 0, visible.stderr)
                            self.assertEqual(visible.stdout, f"codex-cli {VERSION}\n")
                            self.assertEqual(
                                list(release_dir.parent.glob(".rollback.*")),
                                [],
                            )

    def test_same_release_rename_failures_preserve_previous_contents(self) -> None:
        for failure in ("replace", "restore"):
            with self.subTest(failure=failure):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    release_dir = create_same_version_installed_release(root, "package")
                    previous = snapshot_release_tree(release_dir)
                    current = release_dir.parent.parent / "current"
                    paths = (
                        current,
                        root / "install-bin" / "codex",
                        root / "install-bin" / "codex-code-mode-host",
                    )
                    prior_links = tuple(read_link_or_absent(path) for path in paths)
                    bin_dir = root / "bin"
                    bin_dir.mkdir()
                    failed_source = (
                        "*/.staging.*"
                        if failure == "replace"
                        else "*/.rollback.*/release"
                    )
                    write_executable(
                        bin_dir / "mv",
                        "#!/bin/sh\n"
                        f'case "$1" in {failed_source})\n'
                        f"  echo 'fixture: {failure} rename failed' >&2\n"
                        "  exit 31 ;;\n"
                        "esac\n"
                        'exec /bin/mv "$@"\n',
                    )
                    archive, checksum, metadata = create_package_release(
                        root,
                        fail_visible_command=failure == "restore",
                    )
                    result, _requests = run_installer_in(
                        root,
                        VERSION,
                        metadata_json=metadata,
                        archive_path=archive,
                        checksum_path=checksum,
                        force_macos=True,
                    )

                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f"fixture: {failure} rename failed", result.stderr)
                    self.assertEqual(
                        tuple(read_link_or_absent(path) for path in paths),
                        prior_links,
                    )
                    backups = list(release_dir.parent.glob(".rollback.*"))
                    if failure == "replace":
                        self.assertEqual(snapshot_release_tree(release_dir), previous)
                        self.assertEqual(backups, [])
                        self.assertIn("restoring previous release from", result.stderr)
                    else:
                        self.assertEqual(len(backups), 1)
                        self.assertEqual(
                            snapshot_release_tree(backups[0] / "release"),
                            previous,
                        )
                        self.assertIn(
                            f"Retained release snapshot directory at {backups[0]}",
                            result.stderr,
                        )
                        self.assertNotIn("installed successfully", result.stdout)
                        snapshots = list((root / "tmp").iterdir())
                        self.assertEqual(len(snapshots), 1)
                        self.assertIn(
                            f"Retained activation snapshot at {snapshots[0]}",
                            result.stderr,
                        )

    def test_releases_latest_installs_verified_package_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(root)

            result, requests = run_installer_in(
                root,
                "latest",
                metadata_json=metadata_json,
                archive_path=archive_path,
                checksum_path=checksum_path,
                force_macos=True,
                use_mirror=None,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                requests,
                [
                    "https://releases.openai.com/codex/channels/latest",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package_SHA256SUMS",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                ],
            )

    def test_releases_unusable_metadata_falls_back_to_github(self) -> None:
        unusable_metadata = {
            "html": "<html>proxy error</html>",
            "empty": "",
            "malformed_json": '{"tag_name":',
            "missing_tag": json.dumps({"assets": []}),
            "missing_assets": json.dumps(
                {"tag_name": f"rust-v{VERSION}", "assets": []}
            ),
            "invalid_checksum_digest": json.dumps(
                {
                    "tag_name": f"rust-v{VERSION}",
                    "assets": [
                        {
                            "name": "codex-package-aarch64-apple-darwin.tar.gz",
                            "digest": "sha256:" + "a" * 64,
                        },
                        {
                            "name": "codex-package_SHA256SUMS",
                            "digest": "sha256:" + "z" * 64,
                        },
                    ],
                }
            ),
            "invalid_version": json.dumps({"tag_name": "rust-vinvalid"}),
        }

        for name, releases_metadata_json in unusable_metadata.items():
            with self.subTest(metadata=name):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    archive_path, checksum_path, metadata_json = create_package_release(
                        root
                    )

                    result, requests = run_installer_in(
                        root,
                        "latest",
                        metadata_json=metadata_json,
                        releases_metadata_json=releases_metadata_json,
                        archive_path=archive_path,
                        checksum_path=checksum_path,
                        force_macos=True,
                        use_mirror=None,
                    )

                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(
                        requests,
                        [
                            "https://releases.openai.com/codex/channels/latest",
                            "https://api.github.com/repos/openai/codex/releases/latest",
                            "https://github.com/openai/codex/releases/download/"
                            f"rust-v{VERSION}/codex-package_SHA256SUMS",
                            "https://github.com/openai/codex/releases/download/"
                            f"rust-v{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                        ],
                    )
                    self.assertIn("falling back to GitHub Releases", result.stderr)

    def test_releases_exact_metadata_version_mismatch_falls_back_to_github(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(root)
            releases_metadata = json.loads(metadata_json)
            releases_metadata["tag_name"] = f"rust-v{MISMATCH_VERSION}"

            result, requests = run_installer_in(
                root,
                VERSION,
                metadata_json=metadata_json,
                releases_metadata_json=json.dumps(releases_metadata),
                archive_path=archive_path,
                checksum_path=checksum_path,
                force_macos=True,
                use_mirror=None,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                requests,
                [
                    f"https://releases.openai.com/codex/releases/{VERSION}/release.json",
                    "https://api.github.com/repos/openai/codex/releases/tags/"
                    f"rust-v{VERSION}",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package_SHA256SUMS",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                ],
            )
            self.assertIn("falling back to GitHub Releases", result.stderr)

    def test_releases_asset_download_falls_back_to_github(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(root)

            result, requests = run_installer_in(
                root,
                "latest",
                metadata_json=metadata_json,
                archive_path=archive_path,
                checksum_path=checksum_path,
                force_macos=True,
                use_mirror=None,
                releases_mode="asset_fallback",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                requests,
                [
                    "https://releases.openai.com/codex/channels/latest",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package_SHA256SUMS",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package_SHA256SUMS",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                ],
            )
            self.assertIn("retrying from GitHub Releases", result.stderr)

    def test_releases_corrupt_assets_fall_back_to_github(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(root)

            result, requests = run_installer_in(
                root,
                "latest",
                metadata_json=metadata_json,
                archive_path=archive_path,
                checksum_path=checksum_path,
                force_macos=True,
                use_mirror=None,
                releases_mode="corrupt_assets",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                requests,
                [
                    "https://releases.openai.com/codex/channels/latest",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package_SHA256SUMS",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package_SHA256SUMS",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                ],
            )
            self.assertIn("checksum did not match expected digest", result.stderr)
            self.assertIn("retrying from GitHub Releases", result.stderr)

    def test_releases_wrong_checksum_digest_uses_github_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(root)
            mirror_metadata = json.loads(metadata_json)
            for release_asset in mirror_metadata["assets"]:
                if release_asset["name"] == "codex-package_SHA256SUMS":
                    release_asset["digest"] = "sha256:" + "0" * 64

            result, requests = run_installer_in(
                root,
                "latest",
                metadata_json=metadata_json,
                releases_metadata_json=json.dumps(mirror_metadata),
                archive_path=archive_path,
                checksum_path=checksum_path,
                force_macos=True,
                use_mirror=None,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                requests,
                [
                    "https://releases.openai.com/codex/channels/latest",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package_SHA256SUMS",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package_SHA256SUMS",
                    "https://api.github.com/repos/openai/codex/releases/tags/"
                    f"rust-v{VERSION}",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                ],
            )
            self.assertIn("checksum did not match expected digest", result.stderr)

    def test_releases_incomplete_checksum_manifest_falls_back_to_github(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(root)
            mirror_checksum_path = root / "mirror-SHA256SUMS"
            mirror_checksum_path.write_text(
                f"{'a' * 64}  codex-package-other-platform.tar.gz\n",
                encoding="utf-8",
            )
            mirror_metadata = json.loads(metadata_json)
            for release_asset in mirror_metadata["assets"]:
                if release_asset["name"] == "codex-package_SHA256SUMS":
                    release_asset["digest"] = (
                        "sha256:"
                        + hashlib.sha256(mirror_checksum_path.read_bytes()).hexdigest()
                    )

            result, requests = run_installer_in(
                root,
                "latest",
                metadata_json=metadata_json,
                releases_metadata_json=json.dumps(mirror_metadata),
                archive_path=archive_path,
                checksum_path=checksum_path,
                releases_checksum_path=mirror_checksum_path,
                force_macos=True,
                use_mirror=None,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                requests,
                [
                    "https://releases.openai.com/codex/channels/latest",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package_SHA256SUMS",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package_SHA256SUMS",
                    "https://api.github.com/repos/openai/codex/releases/tags/"
                    f"rust-v{VERSION}",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                ],
            )
            self.assertIn("retrying from GitHub Releases", result.stderr)

    def test_releases_corrupt_github_fallback_still_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(root)

            result, requests = run_installer_in(
                root,
                "latest",
                metadata_json=metadata_json,
                archive_path=archive_path,
                checksum_path=checksum_path,
                force_macos=True,
                use_mirror=None,
                releases_mode="corrupt_checksum_and_github",
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(
                requests,
                [
                    "https://releases.openai.com/codex/channels/latest",
                    f"https://releases.openai.com/codex/releases/{VERSION}/codex-package_SHA256SUMS",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-package_SHA256SUMS",
                    "https://api.github.com/repos/openai/codex/releases/tags/"
                    f"rust-v{VERSION}",
                ],
            )
            self.assertIn("checksum did not match expected digest", result.stderr)

    def test_releases_exact_rejects_wrong_binary_version(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, checksum_path, metadata_json = create_package_release(
                root,
                metadata_version=MISMATCH_VERSION,
            )

            result, requests = run_installer_in(
                root,
                MISMATCH_VERSION,
                metadata_json=metadata_json,
                archive_path=archive_path,
                checksum_path=checksum_path,
                force_macos=True,
                use_mirror=True,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(
                requests,
                [
                    f"https://releases.openai.com/codex/releases/{MISMATCH_VERSION}/release.json",
                    f"https://releases.openai.com/codex/releases/{MISMATCH_VERSION}/codex-package_SHA256SUMS",
                    f"https://releases.openai.com/codex/releases/{MISMATCH_VERSION}/codex-package-aarch64-apple-darwin.tar.gz",
                ],
            )
            self.assertIn(
                f"did not report expected version {MISMATCH_VERSION}",
                result.stderr,
            )
            self.assertNotIn("installed successfully", result.stdout)

    def test_releases_exact_legacy_fallback_reuses_offline_install(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            archive_path, metadata_json = create_legacy_release(root)

            first_result, first_requests = run_installer_in(
                root,
                VERSION,
                metadata_json=metadata_json,
                legacy_archive_path=archive_path,
                force_macos=True,
                use_mirror=True,
                releases_mode="channel_failure",
            )

            self.assertEqual(first_result.returncode, 0, first_result.stderr)
            self.assertEqual(
                first_requests,
                [
                    f"https://releases.openai.com/codex/releases/{VERSION}/release.json",
                    "https://api.github.com/repos/openai/codex/releases/tags/"
                    f"rust-v{VERSION}",
                    "https://github.com/openai/codex/releases/download/"
                    f"rust-v{VERSION}/codex-npm-darwin-arm64-{VERSION}.tgz",
                ],
            )

            (root / "requests.log").unlink()
            second_result, second_requests = run_installer_in(
                root,
                VERSION,
                metadata_json=metadata_json,
                force_macos=True,
                use_mirror=True,
                releases_mode="channel_failure",
            )

            self.assertEqual(second_result.returncode, 0, second_result.stderr)
            self.assertEqual(
                second_requests,
                [
                    f"https://releases.openai.com/codex/releases/{VERSION}/release.json",
                    "https://api.github.com/repos/openai/codex/releases/tags/"
                    f"rust-v{VERSION}",
                ],
            )
            self.assertNotIn("Downloading Codex CLI", second_result.stdout)


def run_installer(
    release: str,
    *,
    metadata_failure: bool = False,
    metadata_json: str | None = None,
    use_mirror: bool | None = False,
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    with tempfile.TemporaryDirectory() as temp_dir:
        return run_installer_in(
            Path(temp_dir),
            release,
            metadata_failure=metadata_failure,
            metadata_json=metadata_json,
            use_mirror=use_mirror,
        )


def run_installer_in(
    root: Path,
    release: str,
    *,
    metadata_failure: bool = False,
    metadata_json: str | None = None,
    releases_metadata_json: str | None = None,
    archive_path: Path | None = None,
    checksum_path: Path | None = None,
    releases_checksum_path: Path | None = None,
    legacy_archive_path: Path | None = None,
    force_macos: bool = False,
    use_mirror: bool | None = False,
    releases_mode: str = "",
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    bin_dir = root / "bin"
    bin_dir.mkdir(exist_ok=True)
    request_log = root / "requests.log"
    fake_curl = bin_dir / "curl"
    fake_curl.write_text(
        textwrap.dedent(
            """\
            #!/bin/sh
            url=""
            output=""
            previous=""
            for arg in "$@"; do
              case "$arg" in
                https://*) url="$arg" ;;
              esac
              if [ "$previous" = "-o" ]; then
                output="$arg"
              fi
              previous="$arg"
            done
            printf '%s\n' "$url" >>"$CODEX_TEST_REQUEST_LOG"

            case "$url" in
              https://api.github.com/*)
                if [ "$CODEX_TEST_METADATA_FAILURE" = "1" ]; then
                  echo "curl: (22) The requested URL returned error: 403" >&2
                  exit 22
                fi
                printf '%s\n' "$CODEX_TEST_METADATA_JSON"
                ;;
              https://releases.openai.com/codex/channels/latest|https://releases.openai.com/codex/releases/*/release.json)
                if [ "$CODEX_TEST_RELEASES_MODE" = "channel_failure" ]; then
                  exit 22
                fi
                printf '%s\n' "$CODEX_TEST_RELEASES_METADATA_JSON"
                ;;
              https://releases.openai.com/codex/releases/*/codex-package_SHA256SUMS)
                if [ "$CODEX_TEST_RELEASES_MODE" = "asset_fallback" ]; then
                  exit 22
                fi
                if [ "$CODEX_TEST_RELEASES_MODE" = "corrupt_assets" ] ||
                  [ "$CODEX_TEST_RELEASES_MODE" = "corrupt_checksum_and_github" ]; then
                  printf '<html>proxy error</html>\n' >"$output"
                  exit 0
                fi
                if [ -n "$CODEX_TEST_RELEASES_CHECKSUM_PATH" ]; then
                  cp "$CODEX_TEST_RELEASES_CHECKSUM_PATH" "$output"
                else
                  exit 22
                fi
                ;;
              https://releases.openai.com/codex/releases/*/codex-package-*.tar.gz)
                if [ "$CODEX_TEST_RELEASES_MODE" = "asset_fallback" ]; then
                  exit 22
                fi
                if [ "$CODEX_TEST_RELEASES_MODE" = "corrupt_assets" ]; then
                  printf '<html>proxy error</html>\n' >"$output"
                  exit 0
                fi
                if [ -n "$CODEX_TEST_ARCHIVE_PATH" ]; then
                  cp "$CODEX_TEST_ARCHIVE_PATH" "$output"
                else
                  exit 22
                fi
                ;;
              https://github.com/openai/codex/releases/download/*/codex-package_SHA256SUMS)
                if [ "$CODEX_TEST_RELEASES_MODE" = "corrupt_checksum_and_github" ]; then
                  printf '<html>proxy error</html>\n' >"$output"
                  exit 0
                fi
                if [ -n "$CODEX_TEST_CHECKSUM_PATH" ]; then
                  cp "$CODEX_TEST_CHECKSUM_PATH" "$output"
                else
                  exit 22
                fi
                ;;
              https://github.com/openai/codex/releases/download/*/codex-package-*.tar.gz)
                if [ -n "$CODEX_TEST_ARCHIVE_PATH" ]; then
                  cp "$CODEX_TEST_ARCHIVE_PATH" "$output"
                else
                  exit 22
                fi
                ;;
              https://github.com/openai/codex/releases/download/*/codex-npm-*.tgz)
                if [ -n "$CODEX_TEST_LEGACY_ARCHIVE_PATH" ]; then
                  cp "$CODEX_TEST_LEGACY_ARCHIVE_PATH" "$output"
                else
                  exit 22
                fi
                ;;
              *)
                exit 22
                ;;
            esac
            """
        ),
        encoding="utf-8",
    )
    fake_curl.chmod(0o755)
    write_executable(
        bin_dir / "mktemp",
        "#!/bin/sh\n"
        'if [ "$#" -eq 1 ] && [ "$1" = "-d" ]; then\n'
        '  set -- -d "$CODEX_TEST_TMP_DIR/tmp.XXXXXXXXXX"\n'
        "fi\n"
        'PATH=/usr/bin:/bin exec mktemp "$@"\n',
    )
    if force_macos:
        fake_uname = bin_dir / "uname"
        fake_uname.write_text(
            "#!/bin/sh\n"
            'case "$1" in\n'
            "  -s) printf 'Darwin\\n' ;;\n"
            "  -m) printf 'arm64\\n' ;;\n"
            "esac\n",
            encoding="utf-8",
        )
        fake_uname.chmod(0o755)

    installer_tmp_dir = root / "tmp"
    installer_tmp_dir.mkdir(exist_ok=True)
    home = root / "home"
    home.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.update(
        {
            "CODEX_HOME": str(root / "codex-home"),
            "CODEX_INSTALL_DIR": str(root / "install-bin"),
            "CODEX_NON_INTERACTIVE": "1",
            "CODEX_RELEASE": release,
            "CODEX_TEST_ARCHIVE_PATH": str(archive_path or ""),
            "CODEX_TEST_CHECKSUM_PATH": str(checksum_path or ""),
            "CODEX_TEST_RELEASES_CHECKSUM_PATH": str(
                releases_checksum_path or checksum_path or ""
            ),
            "CODEX_TEST_LEGACY_ARCHIVE_PATH": str(legacy_archive_path or ""),
            "CODEX_TEST_METADATA_FAILURE": "1" if metadata_failure else "0",
            "CODEX_TEST_METADATA_JSON": (
                metadata_json if metadata_json is not None else release_metadata()
            ),
            "CODEX_TEST_RELEASES_METADATA_JSON": (
                releases_metadata_json
                if releases_metadata_json is not None
                else metadata_json
                if metadata_json is not None
                else release_metadata()
            ),
            "CODEX_TEST_RELEASES_MODE": releases_mode,
            "CODEX_TEST_REQUEST_LOG": str(request_log),
            "HOME": str(home),
            "TMPDIR": str(installer_tmp_dir),
            "CODEX_TEST_TMP_DIR": str(installer_tmp_dir),
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "SHELL": "/bin/sh",
        }
    )
    if use_mirror is None:
        env.pop("CODEX_INSTALLER_USE_RELEASES_OPENAI_COM", None)
    else:
        env["CODEX_INSTALLER_USE_RELEASES_OPENAI_COM"] = (
            "TRUE" if use_mirror else "false"
        )
    result = subprocess.run(
        ["/bin/sh", str(INSTALL_SCRIPT)],
        capture_output=True,
        check=False,
        env=env,
        text=True,
    )
    requests = (
        request_log.read_text(encoding="utf-8").splitlines()
        if request_log.exists()
        else []
    )
    return result, requests


def create_package_release(
    root: Path,
    *,
    metadata_version: str = VERSION,
    fail_visible_command: bool = False,
) -> tuple[Path, Path, str]:
    package_dir = root / "package"
    (package_dir / "bin").mkdir(parents=True)
    (package_dir / "codex-path").mkdir()
    (package_dir / "codex-package.json").write_text("{}\n", encoding="utf-8")
    write_executable(
        package_dir / "bin" / "codex",
        codex_fixture_script(fail_visible_command=fail_visible_command),
    )
    write_executable(
        package_dir / "bin" / "codex-code-mode-host",
        "#!/bin/sh\nexit 0\n",
    )
    write_executable(package_dir / "codex-path" / "rg", "#!/bin/sh\nexit 0\n")

    asset = "codex-package-aarch64-apple-darwin.tar.gz"
    archive_path = root / asset
    with tarfile.open(archive_path, "w:gz") as archive:
        for path in package_dir.iterdir():
            archive.add(path, arcname=path.name)

    archive_digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    checksum_path = root / "codex-package_SHA256SUMS"
    checksum_path.write_text(f"{archive_digest}  {asset}\n", encoding="utf-8")
    checksum_digest = hashlib.sha256(checksum_path.read_bytes()).hexdigest()
    metadata_json = json.dumps(
        {
            "assets": [
                {"name": asset, "digest": f"sha256:{archive_digest}"},
                {
                    "name": "codex-package_SHA256SUMS",
                    "digest": f"sha256:{checksum_digest}",
                },
            ],
            "tag_name": f"rust-v{metadata_version}",
        },
        indent=2,
    )
    return archive_path, checksum_path, metadata_json


def create_legacy_release(
    root: Path, *, fail_visible_command: bool = False
) -> tuple[Path, str]:
    package_dir = root / "legacy-package"
    vendor_dir = package_dir / "package" / "vendor" / "aarch64-apple-darwin"
    (vendor_dir / "codex").mkdir(parents=True)
    (vendor_dir / "path").mkdir()
    write_executable(
        vendor_dir / "codex" / "codex",
        codex_fixture_script(fail_visible_command=fail_visible_command),
    )
    write_executable(vendor_dir / "path" / "rg", "#!/bin/sh\nexit 0\n")

    asset = f"codex-npm-darwin-arm64-{VERSION}.tgz"
    archive_path = root / asset
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(package_dir / "package", arcname="package")

    archive_digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    metadata_json = json.dumps(
        {
            "assets": [{"name": asset, "digest": f"sha256:{archive_digest}"}],
            "tag_name": f"rust-v{VERSION}",
        },
        indent=2,
    )
    return archive_path, metadata_json


def codex_fixture_script(*, fail_visible_command: bool) -> str:
    script = "#!/bin/sh\n"
    if fail_visible_command:
        script += (
            'if [ "$0" = "$CODEX_INSTALL_DIR/codex" ]; then\n'
            "  echo 'fixture: visible command failed' >&2\n"
            "  exit 23\n"
            "fi\n"
        )
    return script + f"printf 'codex-cli {VERSION}\\n'\n"


def create_installed_release(root: Path, layout: str) -> None:
    standalone = root / "codex-home" / "packages" / "standalone"
    release = standalone / "releases" / "0.100.0-aarch64-apple-darwin"
    visible = root / "install-bin"
    visible.mkdir()
    codex_relative = "bin/codex" if layout == "package" else "codex"
    binary = release / codex_relative
    binary.parent.mkdir(parents=True)
    write_executable(binary, "#!/bin/sh\nprintf 'codex-cli 0.100.0\\n'\n")
    current = standalone / "current"
    current.symlink_to("releases/" + release.name)
    (visible / "codex").symlink_to(current / codex_relative)
    if layout == "package":
        host = release / "bin" / "codex-code-mode-host"
        write_executable(host, "#!/bin/sh\nexit 0\n")
        (release / "codex").symlink_to("bin/codex")
        (visible / "codex-code-mode-host").symlink_to(
            current / "bin/codex-code-mode-host"
        )


def create_same_version_installed_release(root: Path, layout: str) -> Path:
    create_installed_release(root, layout)
    standalone = root / "codex-home" / "packages" / "standalone"
    previous = standalone / "releases" / "0.100.0-aarch64-apple-darwin"
    release = previous.with_name(f"{VERSION}-aarch64-apple-darwin")
    previous.rename(release)
    codex_relative = "bin/codex" if layout == "package" else "codex"
    write_executable(
        release / codex_relative,
        f"#!/bin/sh\nprintf 'codex-cli {VERSION}\\n'\n# previous release\n",
    )
    marker = release / "preserved" / "contents"
    marker.parent.mkdir()
    marker.write_bytes(b"previous release contents\n")
    marker.chmod(0o640)
    (release / "preserved-link").symlink_to("preserved/contents")
    current = standalone / "current"
    current.unlink()
    current.symlink_to("releases/" + release.name)
    return release


def snapshot_release_tree(root: Path) -> dict[str, tuple[str, int, bytes | str | None]]:
    result = {}
    for path in [root, *sorted(root.rglob("*"))]:
        if path.is_symlink():
            kind, content = "symlink", os.readlink(path)
        elif path.is_dir():
            kind, content = "directory", None
        else:
            kind, content = "file", path.read_bytes()
        result[str(path.relative_to(root))] = (
            kind,
            path.lstat().st_mode & 0o777,
            content,
        )
    return result


def read_link_or_absent(path: Path) -> str | None:
    if path.is_symlink():
        return os.readlink(path)
    if path.exists():
        raise AssertionError(f"Expected a symlink or absent path: {path}")
    return None


def write_executable(path: Path, contents: str) -> None:
    path.write_text(contents, encoding="utf-8")
    path.chmod(0o755)


def release_metadata(*, compact: bool = False, reorder: bool = False) -> str:
    assets = [
        asset_metadata(
            f"codex-package-{target}.tar.gz",
            f"sha256:{'a' * 64}",
            reorder=reorder,
        )
        for target in (
            "aarch64-apple-darwin",
            "x86_64-apple-darwin",
            "aarch64-unknown-linux-musl",
            "x86_64-unknown-linux-musl",
        )
    ]
    assets.append(
        asset_metadata(
            "codex-package_SHA256SUMS",
            f"sha256:{'b' * 64}",
            reorder=reorder,
        )
    )
    separators = (",", ":") if compact else None
    return json.dumps(
        {"assets": assets, "body": "braces: { } [ ]", "tag_name": f"rust-v{VERSION}"},
        indent=None if compact else 2,
        separators=separators,
    )


def asset_metadata(name: str, digest: str, *, reorder: bool) -> dict[str, str]:
    if reorder:
        return {"digest": digest, "name": name}
    return {"name": name, "digest": digest}


def legacy_release_metadata_with_decoys() -> str:
    fake_digest = f"sha256:{'0' * 64}"
    assets = [
        {
            "metadata": {
                "name": "codex-package-x86_64-unknown-linux-musl.tar.gz",
                "digest": fake_digest,
            },
            "digest": f"sha256:{'c' * 64}",
            "name": f"codex-npm-{target}-{VERSION}.tgz",
        }
        for target in ("darwin-arm64", "darwin-x64", "linux-arm64", "linux-x64")
    ]
    return json.dumps(
        {
            "body": (
                f'fake: {{"name":"codex-package_SHA256SUMS","digest":"{fake_digest}"}}'
            ),
            "assets": assets,
            "tag_name": f"rust-v{VERSION}",
        },
        separators=(",", ":"),
    )


if __name__ == "__main__":
    unittest.main()
