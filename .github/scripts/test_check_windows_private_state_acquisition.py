import unittest

from check_windows_private_state_acquisition import CREATION
from check_windows_private_state_acquisition import SUBSTITUTION
from check_windows_private_state_acquisition import check_result


def fixture(lane):
    failed = {"unchecked-create": CREATION, "path-check-open": SUBSTITUTION}.get(lane)
    lines = [
        f"PASS [ 0.1s] codex-utils-path {name}"
        if name != failed
        else f"FAIL [ 0.1s] codex-utils-path {name}"
        for name in (CREATION, SUBSTITUTION)
    ]
    lines.append(
        "Summary [ 0.2s] 2 tests run: "
        + ("1 passed, 1 failed" if failed else "2 passed")
        + ", 15 skipped"
    )
    lines.append(
        "PRIVATE_STATE_ACQUISITION creation denied=true created="
        + ("true" if lane == "unchecked-create" else "false")
    )
    lines.append(
        "PRIVATE_STATE_ACQUISITION substitution "
        + (
            "swapped=true denied=false redirected=true"
            if lane == "path-check-open"
            else "swapped=true denied=true redirected=false"
        )
    )
    return "\n".join(lines) + "\n"


class AcquisitionOracleTests(unittest.TestCase):
    def test_accepts_exact_fixed_outcomes(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            with self.subTest(lane=lane):
                check_result(lane, 0 if lane == "positive" else 1, fixture(lane))
                check_result(
                    lane,
                    0 if lane == "positive" else 1,
                    fixture(lane).replace("\n", "\r\n"),
                )

    def test_rejects_compile_failure_or_timeout_as_negative(self):
        for output in ("error[E0308]: compiler failed\n", "test timed out\n", ""):
            with self.subTest(output=output), self.assertRaises(RuntimeError):
                check_result("unchecked-create", 1, output)

    def test_rejects_missing_wrong_or_duplicate_evidence(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            output = fixture(lane)
            changes = (
                output.replace(CREATION, "wrong_test"),
                output.replace("2 tests run", "1 tests run"),
                output.replace("swapped=true", "swapped=false"),
                output.replace("created=true", "created=false")
                if lane == "unchecked-create"
                else output.replace("denied=true", "denied=false"),
                "\n".join(
                    line for line in output.splitlines() if "Summary" not in line
                ),
                output
                + "PRIVATE_STATE_ACQUISITION creation denied=true created=false\n",
                output.replace("1 failed", "1 failed, 1 flaky"),
            )
            for changed in changes:
                if changed == output:
                    continue
                with (
                    self.subTest(lane=lane, changed=changed),
                    self.assertRaises(RuntimeError),
                ):
                    check_result(lane, 0 if lane == "positive" else 1, changed)

    def test_rejects_inverted_command_exit(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            with self.subTest(lane=lane), self.assertRaises(RuntimeError):
                check_result(lane, 1 if lane == "positive" else 0, fixture(lane))

    def test_rejects_unknown_negative_control(self):
        with self.assertRaises(RuntimeError):
            check_result("arbitrary-failure", 1, fixture("positive"))

    def test_rejects_signal_exit_even_after_matching_output(self):
        with self.assertRaises(RuntimeError):
            check_result("unchecked-create", -9, fixture("unchecked-create"))


    def test_accepts_nextest_progress_and_repeated_final_status(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            output = fixture(lane)
            lines = output.splitlines()
            for index in range(2):
                lines[index] = lines[index].replace(
                    "] codex-utils-path", f"] ({index + 1}/2) codex-utils-path"
                )
            output = "\n".join(lines + lines[:2]) + "\n"
            output = output.replace("PASS", "\x1b[32;1mPASS\x1b[0m")
            output = output.replace("FAIL", "\x1b[31;1mFAIL\x1b[0m")
            with self.subTest(lane=lane):
                check_result(lane, 0 if lane == "positive" else 1, output)
                check_result(
                    lane,
                    0 if lane == "positive" else 1,
                    output.replace("\n", "\r\n"),
                )


    def test_rejects_inconsistent_progress_or_missing_selected_case(self):
        output = (
            fixture("positive")
            .replace("] codex-utils-path", "] (1/2) codex-utils-path", 1)
            .replace("] codex-utils-path", "] (2/2) codex-utils-path", 1)
        )
        changes = (
            output.replace("(2/2)", "(1/2)"),
            output.replace("(2/2)", "(3/2)"),
            output.replace("(2/2)", "(2/3)"),
            output.replace("(2/2)", "(0/2)"),
            "\n".join(line for line in output.splitlines() if SUBSTITUTION not in line),
            output + f"PASS [ 0.1s] (2/2) codex-utils-path {CREATION}\n",
        )
        for changed in changes:
            with self.subTest(output=changed), self.assertRaises(RuntimeError):
                check_result("positive", 0, changed)



# Copied from run 51227231436, artifact 17619899626, positive.log.
# SHA-256: 75e02b7402ae913ceb7b1b38cf94e56ba57f22ad3381637e082e046a1e26deec
# This parser fixture qualifies no native negative-control execution.
NATIVE_POSITIVE_PROGRESS = """\
        PASS [   0.015s] (1/2) codex-utils-path private_state_windows::directory::tests::rejects_ancestor_substitution_at_retained_open
    PRIVATE_STATE_ACQUISITION substitution swapped=true denied=true redirected=false
        PASS [   0.012s] (2/2) codex-utils-path private_state_windows::directory::tests::rejects_junction_before_creating_private_leaf
    PRIVATE_STATE_ACQUISITION creation denied=true created=false
     Summary [   0.029s] 2 tests run: 2 passed, 36 skipped
        PASS [   0.015s] (1/2) codex-utils-path private_state_windows::directory::tests::rejects_ancestor_substitution_at_retained_open
        PASS [   0.012s] (2/2) codex-utils-path private_state_windows::directory::tests::rejects_junction_before_creating_private_leaf
"""


class ProgressPrefixTests(unittest.TestCase):
    def test_accepts_original_native_positive_progress_and_repeated_status(self):
        result = check_result("positive", 0, NATIVE_POSITIVE_PROGRESS)
        self.assertEqual(result["statuses"], {CREATION: "PASS", SUBSTITUTION: "PASS"})

    def test_preserves_all_three_lane_contracts_with_optional_progress(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            output = fixture(lane)
            progressed = output.replace(
                "] codex-utils-path", "] (1/2) codex-utils-path", 1
            )
            progressed = progressed.replace(
                "] codex-utils-path", "] (2/2) codex-utils-path", 1
            )
            for candidate in (output, progressed, progressed.replace("\n", "\r\n")):
                with self.subTest(lane=lane, output=candidate):
                    self.assertEqual(
                        check_result(lane, 0 if lane == "positive" else 1, candidate),
                        check_result(lane, 0 if lane == "positive" else 1, output),
                    )

    def test_progress_does_not_hide_extra_or_failed_cases(self):
        for changed in (
            NATIVE_POSITIVE_PROGRESS
            + "PASS [ 0.001s] (3/3) codex-utils-path another_test\n",
            NATIVE_POSITIVE_PROGRESS
            + "FAIL [ 0.001s] (3/3) codex-utils-path another_test\n",
            NATIVE_POSITIVE_PROGRESS.replace("PASS [", "FAIL [", 1),
            NATIVE_POSITIVE_PROGRESS.replace(CREATION, "another_test"),
        ):
            with self.subTest(output=changed), self.assertRaises(RuntimeError):
                check_result("positive", 0, changed)

    def test_rejects_non_numeric_or_malformed_progress(self):
        for counter in (
            "(one/2)",
            "(1/two)",
            "(1/2 extra)",
            "1/2",
            "(1/-2)",
            "(1/2/3)",
        ):
            changed = NATIVE_POSITIVE_PROGRESS.replace("(1/2)", counter).replace(
                "(2/2)", counter
            )
            with self.subTest(counter=counter), self.assertRaises(RuntimeError):
                check_result("positive", 0, changed)

    def test_progress_preserves_exit_count_and_native_observation_checks(self):
        for exit_code, changed in (
            (1, NATIVE_POSITIVE_PROGRESS),
            (-9, NATIVE_POSITIVE_PROGRESS),
            (0, NATIVE_POSITIVE_PROGRESS.replace("2 tests run", "3 tests run")),
            (0, NATIVE_POSITIVE_PROGRESS.replace("created=false", "created=true")),
            (0, NATIVE_POSITIVE_PROGRESS.replace("swapped=true", "swapped=false")),
            (
                0,
                NATIVE_POSITIVE_PROGRESS.replace("redirected=false", "redirected=true"),
            ),
        ):
            with (
                self.subTest(exit_code=exit_code, output=changed),
                self.assertRaises(RuntimeError),
            ):
                check_result("positive", exit_code, changed)


# Original composed-source three-case controls. Current two-case native
# output and strict parser regressions above remain unchanged.
from check_windows_private_state_acquisition import CREATE_NEW
from check_windows_private_state_acquisition import check_three_case_result


def three_case_fixture(lane):
    failed = {"unchecked-create": {CREATION, CREATE_NEW}, "path-check-open": {SUBSTITUTION}}.get(lane, set())
    lines = [
        f"PASS [ 0.1s] codex-utils-path {name}"
        if name not in failed
        else f"FAIL [ 0.1s] codex-utils-path {name}"
        for name in (CREATION, SUBSTITUTION, CREATE_NEW)
    ]
    lines.append(
        "Summary [ 0.2s] 3 tests run: "
        + (f"{3 - len(failed)} passed, {len(failed)} failed" if failed else "3 passed")
        + ", 15 skipped"
    )
    lines.append(
        "PRIVATE_STATE_ACQUISITION creation denied=true created="
        + ("true" if lane == "unchecked-create" else "false")
    )
    lines.append(
        "PRIVATE_STATE_ACQUISITION substitution "
        + (
            "swapped=true denied=false redirected=true"
            if lane == "path-check-open"
            else "swapped=true denied=true redirected=false"
        )
    )
    return "\n".join(lines) + "\n"


class ThreeCaseAcquisitionOracleTests(unittest.TestCase):
    def test_accepts_exact_fixed_outcomes(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            with self.subTest(lane=lane):
                check_three_case_result(lane, 0 if lane == "positive" else 1, three_case_fixture(lane))
                check_three_case_result(
                    lane,
                    0 if lane == "positive" else 1,
                    three_case_fixture(lane).replace("\n", "\r\n"),
                )

    def test_accepts_nextest_progress_and_repeated_final_status(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            output = three_case_fixture(lane)
            lines = output.splitlines()
            for index in range(3):
                lines[index] = lines[index].replace(
                    "] codex-utils-path", f"] ({index + 1}/3) codex-utils-path"
                )
            output = "\n".join(lines + lines[:3]) + "\n"
            output = output.replace("PASS", "\x1b[32;1mPASS\x1b[0m")
            output = output.replace("FAIL", "\x1b[31;1mFAIL\x1b[0m")
            with self.subTest(lane=lane):
                check_three_case_result(lane, 0 if lane == "positive" else 1, output)
                check_three_case_result(
                    lane,
                    0 if lane == "positive" else 1,
                    output.replace("\n", "\r\n"),
                )

    def test_rejects_inconsistent_progress_or_missing_selected_case(self):
        output = (
            three_case_fixture("positive")
            .replace("] codex-utils-path", "] (1/3) codex-utils-path", 1)
            .replace("] codex-utils-path", "] (2/3) codex-utils-path", 1)
            .replace("] codex-utils-path", "] (3/3) codex-utils-path", 1)
        )
        changes = (
            output.replace("(2/3)", "(1/3)"),
            output.replace("(2/3)", "(4/3)"),
            output.replace("(2/3)", "(2/4)"),
            output.replace("(2/3)", "(0/3)"),
            "\n".join(line for line in output.splitlines() if SUBSTITUTION not in line),
            output + f"PASS [ 0.1s] (2/3) codex-utils-path {CREATION}\n",
        )
        for changed in changes:
            with self.subTest(output=changed), self.assertRaises(RuntimeError):
                check_three_case_result("positive", 0, changed)

    def test_rejects_compile_failure_or_timeout_as_negative(self):
        for output in ("error[E0308]: compiler failed\n", "test timed out\n", ""):
            with self.subTest(output=output), self.assertRaises(RuntimeError):
                check_three_case_result("unchecked-create", 1, output)

    def test_rejects_missing_wrong_or_duplicate_evidence(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            output = three_case_fixture(lane)
            changes = (
                output.replace(CREATION, "wrong_test"),
                output.replace("3 tests run", "2 tests run"),
                output.replace("swapped=true", "swapped=false"),
                output.replace("created=true", "created=false")
                if lane == "unchecked-create"
                else output.replace("denied=true", "denied=false"),
                "\n".join(
                    line for line in output.splitlines() if "Summary" not in line
                ),
                output
                + "PRIVATE_STATE_ACQUISITION creation denied=true created=false\n",
                output.replace("1 failed", "1 failed, 1 flaky"),
            )
            for changed in changes:
                if changed == output:
                    continue
                with (
                    self.subTest(lane=lane, changed=changed),
                    self.assertRaises(RuntimeError),
                ):
                    check_three_case_result(lane, 0 if lane == "positive" else 1, changed)

    def test_rejects_inverted_command_exit(self):
        for lane in ("positive", "unchecked-create", "path-check-open"):
            with self.subTest(lane=lane), self.assertRaises(RuntimeError):
                check_three_case_result(lane, 1 if lane == "positive" else 0, three_case_fixture(lane))

    def test_rejects_unknown_negative_control(self):
        with self.assertRaises(RuntimeError):
            check_three_case_result("arbitrary-failure", 1, three_case_fixture("positive"))

    def test_rejects_signal_exit_even_after_matching_output(self):
        with self.assertRaises(RuntimeError):
            check_three_case_result("unchecked-create", -9, three_case_fixture("unchecked-create"))


if __name__ == "__main__":
    unittest.main()
