"""Build one-file HeptaRuntime payload; reads only named local input artifacts."""
import argparse
import base64
import hashlib
import json
import pathlib


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=pathlib.Path)
    p.add_argument("--input", action="append", type=pathlib.Path, default=[])
    p.add_argument("arguments", nargs=argparse.REMAINDER)
    args = p.parse_args()
    folder = pathlib.Path(__file__).resolve().parent
    sources = {name: (folder / name).read_text() for name in
               ("model.py", "experiment.py", "prepare_audit.py", "payload.py", "merge.py")}
    hashes = {name: hashlib.sha256(text.encode()).hexdigest() for name, text in sources.items()}
    body = "import sys, types, pathlib, base64\n"
    for path in args.input:
        body += f"pathlib.Path({path.name!r}).write_bytes(base64.b85decode({base64.b85encode(path.read_bytes()).decode()!r}))\n"
    body += "m=types.ModuleType('model'); m.__file__='model.py'; sys.modules['model']=m\n"
    body += f"exec(compile({sources['model.py']!r}, 'model.py', 'exec'), m.__dict__)\n"
    body += f"sys.argv=['experiment.py']+{args.arguments!r}\n"
    body += f"scope={{'__name__':'__main__','__file__':'experiment.py','BUNDLED_SOURCE_HASHES':{hashes!r}}}\n"
    body += f"exec(compile({sources['experiment.py']!r}, 'experiment.py', 'exec'), scope)\n"
    args.output.write_text(body)
    print(json.dumps({"payload": str(args.output), "sha256": hashlib.sha256(body.encode()).hexdigest(),
                      "sources": hashes, "bytes": len(body)}))


if __name__ == "__main__":
    main()
