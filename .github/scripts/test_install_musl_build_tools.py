#!/usr/bin/env python3
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("install-musl-build-tools.sh")


@unittest.skipUnless(shutil.which("bash"), "the generated wrappers require bash")
class MuslZigWrapperTests(unittest.TestCase):
    def invoke(self, compiler: str, target: str, args: list[str]) -> list[str]:
        source = SCRIPT.read_text()
        marker = f'  cat >"${{{compiler}}}" <<EOF\n'
        self.assertEqual(source.count(marker), 1)
        body = source.split(marker, 1)[1].split("\nEOF\n", 1)[0]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            recorder = root / "record-zig"
            recorder.write_text('#!/usr/bin/env bash\nprintf "%s\\0" "$@"\n')
            recorder.chmod(0o700)
            generator = (
                f"zig_bin={shlex.quote(str(recorder))}\n"
                f"zig_target={shlex.quote(target)}\n"
                f"cat <<EOF\n{body}\nEOF\n"
            )
            generated = subprocess.run(
                ["bash", "-euo", "pipefail", "-s"],
                input=generator,
                text=True,
                capture_output=True,
                check=True,
                timeout=10,
            )
            wrapper = root / "wrapper"
            wrapper.write_text(generated.stdout)
            result = subprocess.run(
                ["bash", str(wrapper), *args],
                capture_output=True,
                check=True,
                timeout=10,
            )
            self.assertEqual(result.stderr, b"")
            return [value.decode() for value in result.stdout.split(b"\0")[:-1]]

    def test_aarch64_crypto_assembly_preserves_features_and_inputs(self):
        for compiler, driver in (("cc", "cc"), ("cxx", "c++")):
            for optimization in ("-O0", "-O3"):
                with self.subTest(compiler=compiler, optimization=optimization):
                    args = [
                        optimization,
                        "-ffunction-sections",
                        "--target=aarch64-unknown-linux-musl",
                        "-march=armv8-a+crypto",
                        "-pthread",
                        "-o",
                        "object with spaces.o",
                        "-c",
                        "src/sha256_aarch64.S",
                    ]
                    self.assertEqual(
                        self.invoke(compiler, "aarch64-linux-musl", args),
                        [
                            driver,
                            "-target",
                            "aarch64-linux-musl",
                            optimization,
                            "-ffunction-sections",
                            "-mcpu=generic+v8a+crypto",
                            "-Wa,-march=armv8-a+crypto",
                            "-pthread",
                            "-o",
                            "object with spaces.o",
                            "-c",
                            "src/sha256_aarch64.S",
                            "-fno-sanitize=undefined",
                        ],
                    )

    def test_other_cpu_and_architecture_requests_remain_unchanged(self):
        args = ["-march=armv8.2-a+crypto", "-mcpu=cortex_a72", "-c", "source.c"]
        for compiler, driver in (("cc", "cc"), ("cxx", "c++")):
            with self.subTest(compiler=compiler):
                self.assertEqual(
                    self.invoke(compiler, "aarch64-linux-musl", args),
                    [
                        driver,
                        "-target",
                        "aarch64-linux-musl",
                        *args,
                        "-fno-sanitize=undefined",
                    ],
                )

    def test_x86_wrapper_leaves_arm_architecture_request_untranslated(self):
        args = ["-march=armv8-a+crypto", "-c", "source.c"]
        for compiler, driver in (("cc", "cc"), ("cxx", "c++")):
            with self.subTest(compiler=compiler):
                self.assertEqual(
                    self.invoke(compiler, "x86_64-linux-musl", args),
                    [
                        driver,
                        "-target",
                        "x86_64-linux-musl",
                        *args,
                        "-fno-sanitize=undefined",
                    ],
                )

    def test_existing_target_header_and_fortify_transforms_are_preserved(self):
        args = [
            "--target",
            "aarch64-unknown-linux-musl",
            "-target=aarch64-unknown-linux-musl",
            "-target",
            "aarch64-unknown-linux-musl",
            "-I",
            "/usr/include",
            "-I/usr/include/example",
            "-I",
            "project include",
            "-Wp,-U_FORTIFY_SOURCE",
            "-c",
            "source.c",
        ]
        expected = [
            "-idirafter",
            "/usr/include",
            "-idirafter",
            "/usr/include/example",
            "-I",
            "project include",
            "-U_FORTIFY_SOURCE",
            "-c",
            "source.c",
        ]
        for compiler, driver in (("cc", "cc"), ("cxx", "c++")):
            for target in ("aarch64-linux-musl", "x86_64-linux-musl"):
                with self.subTest(compiler=compiler, target=target):
                    self.assertEqual(
                        self.invoke(compiler, target, args),
                        [
                            driver,
                            "-target",
                            target,
                            *expected,
                            "-fno-sanitize=undefined",
                        ],
                    )


if __name__ == "__main__":
    unittest.main()
