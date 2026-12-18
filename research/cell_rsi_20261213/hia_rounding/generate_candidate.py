"""Replace only constant quotient/remainder operations in qualified rounded."""
import argparse
import hashlib
from pathlib import Path

BASELINE = "22d9961785d2065f71bf177cca455c5e94c180e68ecdfa92922a414178c3fd98"


def candidate_source(baseline_file):
    raw = Path(baseline_file).read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASELINE:
        raise ValueError("qualified word/put baseline hash mismatch")
    original = raw.decode()
    start = original.index("fn rounded(")
    end = original.index("\nend\n", start) + len("\nend\n")
    body = original[start:end]
    replacements = [
        (
            "  v3:i64 = int.div.checked(v1,v2)\n"
            "  v4:i64 = int.rem.checked(v1,v2)\n",
            '  v30:i64 = const() {"value":24}\n'
            "  v3:i64 = int.shr.checked(v1,v30)\n"
            '  v31:i64 = const() {"value":16777215}\n'
            "  v4:i64 = bit.and(v1,v31)\n",
        ),
        ('  v15:i64 = const() {"value":2}\n',
         '  v15:i64 = const() {"value":1}\n'),
        ("  v17:i64 = int.rem.checked(v14,v15)\n",
         "  v17:i64 = bit.and(v14,v15)\n"),
    ]
    for before, after in replacements:
        if body.count(before) != 1:
            raise ValueError("rounded source contract drift")
        body = body.replace(before, after, 1)
    return original[:start] + body + original[end:]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(candidate_source(args.baseline_file))
