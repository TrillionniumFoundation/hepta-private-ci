"""Run the pinned public mathematical fixture without claiming guard coverage."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import resource
import runpy
import sys
import time

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "upstream"
NAMES = ["test_prompt_guides_clean_and_matched", "test_math_correctness"]


def main():
    protocol = {"schema": "hepta.wsp.toolkit-official-small.v1",
                "upstream_commit": "ca2afba7a241038b22952af3921e6131fb4e285f",
                "functions": NAMES, "guard_tests_included": False,
                "large_checkpoint_downloads": 0,
                "sources": {str(p.relative_to(UPSTREAM)): sha256(p.read_bytes()).hexdigest()
                    for p in sorted([*UPSTREAM.glob("src/wsp_toolkit/*.py"),
                                     UPSTREAM / "tests/test_wsp_toolkit_guard.py"])}}
    with (ROOT / "OFFICIAL_SMALL_PROTOCOL.json").open("x") as stream:
        json.dump(protocol, stream, sort_keys=True, indent=2)
        stream.write("\n")
    started, cpu = time.monotonic(), time.process_time()
    captured = io.StringIO()
    reports = []
    with redirect_stdout(captured):
        functions = runpy.run_path(str(UPSTREAM / "tests/test_wsp_toolkit_guard.py"),
                                  run_name="official_fixture_import")
        for name in NAMES:
            before = time.monotonic()
            try:
                functions[name]()
                reports.append({"function": name, "passed": True,
                                "wall_seconds": time.monotonic()-before})
            except Exception as exc:
                reports.append({"function": name, "passed": False,
                                "error": type(exc).__name__, "message": str(exc),
                                "wall_seconds": time.monotonic()-before})
    result = {"schema": "hepta.wsp.toolkit-official-small-result.v1", "reports": reports,
              "stdout": captured.getvalue(), "cpu_seconds": time.process_time()-cpu,
              "wall_seconds": time.monotonic()-started,
              "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "python": sys.version, "guard_compliance_reproduced": False,
              "full_paper_222_run_reproduction": False,
              "official_source_modified": False}
    with (ROOT / "OFFICIAL_SMALL_RESULT.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if all(row["passed"] for row in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
