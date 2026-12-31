"""Fixed offline evaluation fixtures. Never imported by the PCM veto."""
from hashlib import sha256
import json
import re
import subprocess

VOICES = ("awb", "kal16")
DIGITS = "zero one two three four five six seven eight nine".split()
OTHER = ("""zinc wool tube free farm fine silk snail lake mine
zip warm toy thin fern film sink salt east night
chair boat clock brick desk fruit king lamp roof wave
yellow meadow window paper pencil lantern garden rocket lesson table
ocean human river walnut sunset market tablet island marble beacon
umbrella piano coffee melon purple silver orange planet ticket candle""").split()
ALIAS = {"won":1, "too":2, "for":4, "ate":8}
WORDS = DIGITS + OTHER + list(ALIAS)
if len(WORDS) != 74 or len(set(WORDS)) != 74:
    raise ValueError("panel")


def synth(voice, word):
    if (voice not in VOICES or word not in WORDS+["probe"]
            or not re.fullmatch(r"[a-z]+", word)):
        raise ValueError("fixture")
    cmd = ["ffmpeg","-nostdin","-hide_banner","-loglevel","error",
           "-filter_threads","1","-f","lavfi","-i",f"flite=text={word}:voice={voice}",
           "-ac","1","-ar","16000","-f","s16le","pipe:1"]
    raw = subprocess.check_output(cmd,stdin=subprocess.DEVNULL,timeout=15)
    if len(raw)%2 or not 960 <= len(raw) <= 256000 or len(set(raw)) <= 2:
        raise ValueError("invalid fixture")
    return raw


def probe():
    version = subprocess.check_output(["ffmpeg","-version"],timeout=15).splitlines()[0].decode()
    checks = {}
    for v in VOICES:
        try:
            a = synth(v, "probe")
            b = synth(v, "probe")
            if a != b:
                raise ValueError("unstable voice")
            checks[v] = sha256(a).hexdigest()
        except (subprocess.SubprocessError, ValueError, OSError):
            checks[v] = None
    return dict(ffmpeg=version, checks=checks,
                ready=None not in checks.values() and len(set(checks.values())) == len(VOICES))


if __name__ == "__main__":
    result = probe()
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["ready"] else 1)
