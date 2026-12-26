"""Fail-closed declaration regressions for the Current macOS Bazel resource policy.

The historical test names are retained. Current policy selects HOST_CPUS for
native configurations, 128 for authenticated remote builds, and 30/1 for remote
macOS test scheduling. Native/build job overrides and local-test overrides stay
explicit. These source checks do not substitute for on-host Bazel execution.
"""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
WRAPPER = ROOT / ".github" / "scripts" / "run-bazel-ci.sh"
NATIVE_GUARD = 'if [[ "$ci_config" == *-native ]]; then'
REMOTE_BUILD_GUARD = (
    'elif [[ "$ci_config" == "ci-macos" && -n "${BUILDBUDDY_API_KEY:-}" &&\n'
    '      "${bazel_args[0]}" == "build" ]]; then'
)
GUARD = 'if [[ "${RUNNER_OS:-}" == "macOS" && "${bazel_args[0]}" == "test" ]]; then'
MACOS_JOBS = "post_config_bazel_args+=(--jobs=30)"
LOCAL_TEST_JOBS = "post_config_bazel_args+=(--local_test_jobs=1)"
CAPS = ("default_jobs=HOST_CPUS", "default_jobs=128", MACOS_JOBS, LOCAL_TEST_JOBS)


def guard_body(source: str, guard: str) -> str:
    """Read one complete top-level shell if, including its nested conditions."""
    assert source.count(guard) == 1, f"expected one resource guard: {guard}"
    remainder = source.split(guard, 1)[1]
    assert "\nfi\n" in remainder, "resource guard must be closed"
    return remainder.split("\nfi\n", 1)[0]


def validate_policy(source: str) -> None:
    """Reject unscoped, incomplete, override-losing or filtering resource edits."""
    defaults = guard_body(source, NATIVE_GUARD)
    overrides = guard_body(source, 'if [[ -n "$default_jobs" ]]; then')
    tests = guard_body(source, GUARD)
    assert source.index("post_config_bazel_args=()") < source.index(NATIVE_GUARD)
    assert source.index(NATIVE_GUARD) < source.index('if [[ -n "$default_jobs" ]]; then')
    assert source.index('if [[ -n "$default_jobs" ]]; then') < source.index(GUARD)
    for cap in CAPS:
        assert source.count(cap) == 1, f"missing or duplicated resource policy: {cap}"
    assert REMOTE_BUILD_GUARD in defaults, "remote build budget needs platform, key and build scope"
    native, remote = defaults.split(REMOTE_BUILD_GUARD, 1)
    assert "default_jobs=HOST_CPUS" in native, "native jobs must use the host CPU budget"
    assert "default_jobs=128" in remote, "remote build budget must remain 128"
    for required in (
        "has_jobs_override=0",
        'for arg in "${bazel_args[@]}"; do',
        "--jobs|--jobs=*|-j|-j[0-9]*)",
        "has_jobs_override=1",
        'if [[ $has_jobs_override -eq 0 ]]; then\n'
        '    post_config_bazel_args+=("--jobs=$default_jobs")\n  fi',
    ):
        assert required in overrides, f"native/build jobs override is not preserved: {required}"
    assert (
        'if [[ "$ci_config" != *-native ]]; then\n    ' + MACOS_JOBS + "\n  fi"
    ) in tests, "remote test job cap must not replace the native budget"
    for required in (
        "has_local_test_jobs_override=0",
        'for arg in "${bazel_args[@]}"; do',
        "--local_test_jobs|--local_test_jobs=*)",
        "has_local_test_jobs_override=1",
        'if [[ $has_local_test_jobs_override -eq 0 ]]; then\n    '
        + LOCAL_TEST_JOBS + "\n  fi",
    ):
        assert required in tests, f"local test override is not preserved: {required}"
    for body in (defaults, overrides, tests):
        for forbidden in (
            "--test_tag_filters",
            "--test_filter",
            "--build_tag_filters",
            "CODEX_BAZEL_TEST_SKIP_FILTERS",
            "--flaky_test_attempts",
        ):
            assert forbidden not in body, f"cannot change test selection: {forbidden}"
    # These are the arrays sent through the real wrapper entry point, after rc
    # configuration and before the unchanged target list.
    assert source.index('bazel_run_args+=("--config=${ci_config}")') < source.index(
        'bazel_run_args+=("${post_config_bazel_args[@]}")'
    )
    assert '"${bazel_run_args[@]}" \\' in source
    assert '"${bazel_targets[@]}" \\' in source


class HostedMacosBazelResourceCapsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = WRAPPER.read_text(encoding="utf-8")

    def test_exact_hosted_macos_policy_is_present(self) -> None:
        validate_policy(self.source)

    def test_unscoped_linux_or_missing_github_guard_is_rejected(self) -> None:
        # Current policy is gated by the actual macOS test command, including
        # local runs, rather than the former GITHUB_ACTIONS-only condition.
        for old, mutation in (
            (GUARD, GUARD.replace('"macOS"', '"Linux"')),
            (GUARD, GUARD.replace(' && "${bazel_args[0]}" == "test"', "")),
            (REMOTE_BUILD_GUARD, REMOTE_BUILD_GUARD.replace(' && -n "${BUILDBUDDY_API_KEY:-}"', "")),
            ('if [[ $has_jobs_override -eq 0 ]]; then', "if true; then"),
            ('if [[ $has_local_test_jobs_override -eq 0 ]]; then', "if true; then"),
        ):
            altered = self.source.replace(old, mutation, 1)
            self.assertNotEqual(altered, self.source)
            with self.subTest(mutation=mutation), self.assertRaises(AssertionError):
                validate_policy(altered)

    def test_missing_each_individual_cap_is_rejected(self) -> None:
        for cap in CAPS:
            altered = self.source.replace(cap, "", 1)
            self.assertNotEqual(altered, self.source)
            with self.subTest(cap=cap), self.assertRaises(AssertionError):
                validate_policy(altered)

    def test_caps_outside_guard_are_rejected(self) -> None:
        for cap in (MACOS_JOBS, LOCAL_TEST_JOBS):
            altered = self.source.replace(cap, "", 1).replace(
                "post_config_bazel_args=()", "post_config_bazel_args=()\n" + cap, 1
            )
            self.assertNotEqual(altered, self.source)
            with self.subTest(cap=cap), self.assertRaises(AssertionError):
                validate_policy(altered)

    def test_attempted_test_exclusion_is_rejected(self) -> None:
        altered = self.source.replace(
            MACOS_JOBS,
            MACOS_JOBS + "\n  post_config_bazel_args+=(--test_tag_filters=-native)",
            1,
        )
        self.assertNotEqual(altered, self.source)
        with self.assertRaises(AssertionError):
            validate_policy(altered)


if __name__ == "__main__":
    unittest.main()
