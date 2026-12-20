"""Copy only fixed original bytes into a new asset directory; never execute models."""

import argparse
import io
from pathlib import Path
import subprocess
import zipfile

from boundary_support import canonical, digest, need, parse


ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--original-zips", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    contract = parse((ROOT / "INPUT_CONTRACT.json").read_bytes())
    out = Path(args.output).absolute()
    out.mkdir(parents=False, exist_ok=False)
    report = {"schema": "hepta.actor-budget-boundary-preparation.v1", "complete": False,
              "scientific_code_executed": False, "files": {}}
    code = 1
    try:
        archives = {}
        for key, row in contract["archives"].items():
            raw = (Path(args.original_zips) / row["name"]).read_bytes()
            need(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "complete original ZIP identity")
            archive = zipfile.ZipFile(io.BytesIO(raw))
            need(len(archive.namelist()) == len(set(archive.namelist())), "unique original members")
            archives[key] = archive
        for name, pin in contract["assets"].items():
            source = pin["origin"]
            if source["kind"] == "archive":
                body = archives[source["archive"]].read(source["member"])
                if "json_field" in source:
                    body = canonical(parse(body)[source["json_field"]])
            else:
                need(source["kind"] == "git" and len(source["blob"]) == 40, "fixed Git object origin")
                body = subprocess.check_output(["git", "cat-file", "blob", source["blob"]],
                                               cwd=args.repo, timeout=60)
            need(len(body) == pin["bytes"] and digest(body) == pin["sha256"], "complete copied asset identity")
            destination = out / name
            need(all(p not in ("", ".", "..") for p in name.split("/")), "safe fixed relative asset path")
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(body)
            report["files"][name] = {"bytes": len(body), "sha256": digest(body)}
        report["complete"] = True
        code = 0
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        (out / "PREPARATION.json").write_bytes(canonical(report))
        print(canonical({"complete": code == 0, "assets_copied": len(report["files"]),
                         "output": str(out), "error": report.get("error")}).decode(), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
