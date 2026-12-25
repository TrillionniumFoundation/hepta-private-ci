"""Local-files-only, tokenizer-only admission command; no model or GPU loading."""
import argparse
import hashlib
import json
from pathlib import Path
import traceback

from tokenizer_admission import admit_fixed_tokenizer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Refusing to replace an existing tokenizer-admission receipt")
    result = {"schema": "hepta.ndu.fixed-tokenizer-admission-run.v1", "passed": False,
              "model_calls": 0, "gpu_calls": 0, "remote_downloads": 0,
              "validator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    try:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(args.model_dir, local_files_only=True,
                                                   trust_remote_code=False)
        admission = admit_fixed_tokenizer(tokenizer, args.model_dir)
        result.update(passed=True, admission=admission.receipt)
    except Exception as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error)[:400],
                             "frames": [{"file": Path(row.filename).name, "line": row.lineno,
                                         "function": row.name}
                                        for row in traceback.extract_tb(error.__traceback__)]}
    with args.out.open("x") as handle:
        handle.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps({"passed": result["passed"], "model_calls": 0, "receipt": str(args.out)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
