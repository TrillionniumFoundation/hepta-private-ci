"""Pack the count law and reference derivatives used in the long sequence experiment."""

from pathlib import Path
import sys


def package():
    root = Path(__file__).parent
    read = lambda name: (root / ("renewal_" + name + ".py")).read_text()
    base = read("job")
    count = read("group")
    main = read("group_long")
    names = [x for x in main.splitlines() if x.startswith("from renewal_")]
    body = base[base.index("GAIN, BIAS") : base.index("T = (")]
    body += base[base.index("def fields") : base.index("@torch.no_grad()")]
    body += "G=GAIN\n"
    body += count[count.index("def law") : count.index("def variance")]
    code = main.replace(names[0], "import math\n" + body).replace(names[1], "")
    compile(code, "group_job.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(package())
