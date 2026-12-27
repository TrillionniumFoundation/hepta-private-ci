"""Post-hoc, speech-only study of a uniform place-first sentence."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from corpus import inputs, ROOT
from speech import BASE, lines, wav
from slots import parse


def transcripts(part):
    header, *samples = map(json.loads, (ROOT / (part + "_asr.jsonl")).read_text().splitlines())
    assert header["whisper_base_sha1"] == BASE
    return samples


def evaluate():
    result = {}
    reference = None
    for part in ("location", "patch", "template", "exact"):
        failed = []
        for row, line, (p, i, txt, sha) in zip(inputs(), lines(part), transcripts(part), strict=True):
            assert all(parse(row, line)) and row["id"] == i and p == part
            if part == "location":
                with TemporaryDirectory() as directory:
                    f = Path(directory, "voice.wav")
                    wav(f, line)
                    assert sha256(f.read_bytes()).hexdigest() == sha
            if not all(parse(row, txt)):
                failed.append(i)
        if reference is None:
            reference = set(failed)
        result[part] = dict(correct=60 - len(failed), misses=failed,
                            fixed_by_location=sorted(set(failed) - reference),
                            lost_by_location=sorted(reference - set(failed)))
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(), separators=(",", ":")))
