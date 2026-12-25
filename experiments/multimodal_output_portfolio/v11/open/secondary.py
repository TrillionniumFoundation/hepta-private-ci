"""Diagnostic closed-vocabulary acoustic cross-check on decoded AAC.

Requires Debian libpocketsphinx.so.3, libsphinxbase.so.3 and a pinned English
acoustic model. The grammar is fixed for every utterance. No row-specific hints.
"""
import ctypes as C
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from corpus import inputs
from slots import words

PINS = {
    "en-us/README": "53ee8b32166b176d855a7bc9e1d52778091edd78",
    "en-us/feat.params": "d73869ede67dddcb8b46a20db4f82e4098af978e",
    "en-us/mdef": "3c3b496daef797836c4c00486bd2a1cd14a7d1ca",
    "en-us/means": "0f6c18617e2b772b81c94c1b0a203de859f818ec",
    "en-us/noisedict": "620e140a906a494ea0d2d1b0abd2f382c718ef73",
    "en-us/sendump": "4b1ff8019137b574db4d85bd2701aa996cc2e239",
    "en-us/transition_matrices": "e028aff36be75e7ed3f5017b5ab14c2de2d20926",
    "en-us/variances": "8b2bf2f1e2092adeda81c7632f67e252ec6ee576",
    "cmudict-en-us.dict": "5972a9f67843d6b7cfc6b21196a4ba04d1b814de"
}


def check_model(path):
    for name, sha in PINS.items():
        data = (path / name).read_bytes()
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != sha:
            raise ValueError("invalid model component " + name)


def grammar():
    phrases = [r["place"].replace(",", "").lower() for r in inputs()]
    dates = [words(i) for i in range(1950, 2010, 5)]
    # Include any integer up to 100, irrespective of the source facts.
    nums = [words(i) for i in range(101)]
    filler = ("from between to by and the a an in at as of is with over its estimated estimates "
              "about around roughly approximately nearly according people rate rates rose fell "
              "increased decreased declined dropped grew population fertility percent points "
              "for during this period compared recorded saw change total average")
    return ("#JSGF V1.0;\ngrammar estimates;\n"
            "<place> = " + " | ".join(phrases) + ";\n"
            "<date> = " + " | ".join(dates) + ";\n"
            "<amount> = " + " | ".join(nums) + ";\n"
            "public <line> = ( <place> | <date> | <amount> | "
            + " | ".join(filler.split()) + " )+;\n")


P, S, I = C.c_void_p, C.c_char_p, C.c_int


def method(source, name, result, *args):
    fn = getattr(source, name)
    fn.restype, fn.argtypes = result, args
    return fn


class Decoder:
    def __init__(self, model):
        check_model(model)
        api = C.CDLL("libpocketsphinx.so.3")
        sphinx = C.CDLL("libsphinxbase.so.3")
        config = method(sphinx, "cmd_ln_init", P, P, P, I)
        args = method(api, "ps_args", P)()
        cfg = config(None, args, 1, b"-hmm", bytes(model / "en-us"),
                     b"-dict", bytes(model / "cmudict-en-us.dict"), b"-logfn", b"/dev/null",
                     b"-samprate", b"16000", b"-bestpath", b"yes", None)
        if not cfg:
            raise RuntimeError("invalid recognizer configuration")
        self.rec = method(api, "ps_init", P, P)(cfg)
        method(sphinx, "cmd_ln_free_r", I, P)(cfg)
        if not self.rec:
            raise RuntimeError("cannot initialize acoustic model")
        if method(api, "ps_set_jsgf_string", I, P, S, S)(self.rec, b"fixed", grammar().encode()) < 0:
            raise RuntimeError("cannot compile grammar")
        if method(api, "ps_set_search", I, P, S)(self.rec, b"fixed") < 0:
            raise RuntimeError("cannot select grammar")
        self.start = method(api, "ps_start_utt", I, P)
        self.process = method(api, "ps_process_raw", I, P, S, C.c_size_t, I, I)
        self.end = method(api, "ps_end_utt", I, P)
        self.hyp = method(api, "ps_get_hyp", S, P, C.POINTER(C.c_int32))
        self.free = method(api, "ps_free", I, P)

    def recognize(self, pcm):
        if (self.start(self.rec) < 0 or self.process(self.rec, pcm, len(pcm) // 2, 0, 1) < 0
                or self.end(self.rec) < 0):
            raise RuntimeError("failed to decode audio")
        return (self.hyp(self.rec, None) or b"").decode()

    def close(self):
        self.free(self.rec)


def decode_audio(p):
    return subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-threads", "1",
                                    "-i", str(p), "-vn", "-ac", "1", "-ar", "16000",
                                    "-f", "s16le", "-"])


def run(path, root, parts):
    decoder = Decoder(path)
    try:
        for part in parts:
            for row in inputs():
                p = root / part / ("%03d" % row["id"]) / "motion.mp4"
                pcm = decode_audio(p)
                sample = [part, row["id"], decoder.recognize(pcm),
                          hashlib.sha256(p.read_bytes()).hexdigest()]
                print(json.dumps(sample, separators=(",", ":")), flush=True)
    finally:
        decoder.close()


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
