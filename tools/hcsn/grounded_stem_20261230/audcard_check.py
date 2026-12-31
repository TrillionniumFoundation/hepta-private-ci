"""Synthetic-only transport and reader self-test, without loading sources or a predictor."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audcard_emit as e
import audcard_receive as r


def smoke():
    samples = [[(j+4)%10, (j*3)%10+1] for j in range(40)]
    arms = {"main": samples}
    for name in ("no_audio", "no_image", "silence", "empty", "swap_audio", "swap_image"):
        arms[name] = [[None, None] for _ in range(40)]
    pred = e.key(dict(arms=arms))+b"\n"
    seal = e.sha(pred)
    media = e.key(e.render(pred, seal))+b"\n"
    got = r.consume(media, seal, e.sha(media))
    require = r.need
    for j, answer in enumerate(got["replies"]["main"]):
        require(type(answer) is list and answer[:2] == samples[j], "roundtrip "+str(j))
    require(len(got["controls"]) == 12, "controls")
    return dict(orders=len(samples), media=8*len(samples), controls=got["controls"], bundle_bytes=len(media))


if __name__ == "__main__":
    r.need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 1, "use -IB")
    print(e.key(smoke()).decode("ascii"))
