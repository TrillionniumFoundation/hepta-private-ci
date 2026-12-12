"""Physical file controls for the verifier; none of the fixture scripts execute."""
import json
from pathlib import Path
import tempfile

from wheel_payload import verify_payload


def require(ok, message):
    if not ok:
        raise ValueError(message)


results = []
with tempfile.TemporaryDirectory(prefix="wheel-payload-controls-") as temporary:
    def case(name, member, original, actual, scheme, relative, succeeds, rewritten=False):
        root = Path(temporary) / name
        paths = {key: str(root / key) for key in ["purelib", "platlib", "data", "scripts"]}
        target = Path(paths[scheme]) / relative
        target.parent.mkdir(parents=True)
        target.write_bytes(actual)
        try:
            path, observed, transformation = verify_payload(
                member, original, "purelib", paths, "/fixed/venv/bin/python", "utf-8", "\n")
        except ValueError as error:
            require(not succeeds, name + " unexpectedly refused: " + str(error))
            results.append({"name": name, "status": "PASS", "refusal": str(error)})
        else:
            require(succeeds, name + " unexpectedly accepted")
            require(path == target and observed == actual and transformation ==
                    {"scheme": scheme, "shebang_rewritten": rewritten}, name + " receipt")
            results.append({"name": name, "status": "PASS"})

    case("rewritten_script", "fixture.data/scripts/tool", b"#!python\nfixture body\n",
         b"#!/fixed/venv/bin/python\nfixture body\n", "scripts", "tool", True, True)
    case("pythonw_prefix", "fixture.data/scripts/tool", b"#!pythonw\nfixture body\n",
         b"#!/fixed/venv/bin/python\nfixture body\n", "scripts", "tool", True, True)
    case("crlf_first_line", "fixture.data/scripts/tool", b"#!python\r\nfixture body\r\n",
         b"#!/fixed/venv/bin/python\nfixture body\r\n", "scripts", "tool", True, True)
    case("no_lf_first_line", "fixture.data/scripts/tool", b"#!python",
         b"#!/fixed/venv/bin/python\n", "scripts", "tool", True, True)
    case("other_shebang", "fixture.data/scripts/tool", b"#!/usr/bin/env python\nbody\n",
         b"#!/usr/bin/env python\nbody\n", "scripts", "tool", True)
    case("root_file_unchanged", "module.py", b"#!python\nbody\n", b"#!python\nbody\n",
         "purelib", "module.py", True)
    case("data_file_unchanged", "fixture.data/data/share/item", b"#!python\nbody\n",
         b"#!python\nbody\n", "data", "share/item", True)
    case("body_mismatch", "fixture.data/scripts/tool", b"#!python\noriginal\n",
         b"#!/fixed/venv/bin/python\nchanged\n", "scripts", "tool", False)
    case("interpreter_mismatch", "fixture.data/scripts/tool", b"#!python\nbody\n",
         b"#!/different/python\nbody\n", "scripts", "tool", False)
    case("unrewritten_python", "fixture.data/scripts/tool", b"#!python\nbody\n",
         b"#!python\nbody\n", "scripts", "tool", False)
    case("wrong_install_location", "fixture.data/scripts/tool", b"#!python\nbody\n",
         b"#!/fixed/venv/bin/python\nbody\n", "purelib", "tool", False)
    case("unsupported_scheme", "fixture.data/headers/file.h", b"header", b"header",
         "data", "file.h", False)

require(len(results) == 12 and all(item["status"] == "PASS" for item in results), "control denominator")
print(json.dumps({"status": "WHEEL_PAYLOAD_CONTROLS_PASS", "controls": results,
                  "controls_passed": len(results), "fixture_script_executions": 0,
                  "official_generator_calls": 0, "task_executions": 0, "model_executions": 0,
                  "docker_executions": 0}))
