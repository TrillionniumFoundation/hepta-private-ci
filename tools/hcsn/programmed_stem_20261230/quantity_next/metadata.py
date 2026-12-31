"""Check the candidate inventory. This program does not fetch or open problem files."""
import hashlib
import json
from pathlib import Path
import re

D = Path(__file__).resolve().parent


def inventory():
    files = json.loads((D/"SOURCES.json").read_bytes())
    policy = json.loads((D/"PROTOCOL.json").read_bytes())
    assert files["protocol"] == policy["version"] == "qnext/1"
    assert len(set(policy["arms"])) == 9 and policy["primary"] in policy["arms"]
    output = {}
    for lang, expected, total in [("en", 47, 4406781), ("zh", 4, 519097)]:
        source = files["repos"][lang]
        rows = source["blobs"]
        assert len(rows)==expected and len({x["path"] for x in rows})==expected
        assert all(re.fullmatch("[0-9a-f]{40}",value) for value in [
            source["revision"],source["metadata_blob"],source["license_blob"],*(x["sha"] for x in rows)])
        assert all(x["size"]>0 and not Path(x["path"]).is_absolute() and ".." not in Path(x["path"]).parts for x in rows)
        assert sum(x["size"] for x in rows)==total
        if lang=="en":
            assert all(re.fullmatch(r"modules/m[0-9]+/index[.]cnxml",x["path"]) for x in rows)
        else:
            assert all("2010-2022_Math_" in x["path"] and x["path"].endswith(".json") for x in rows)
        re.compile(policy["forbidden_"+lang])
        output[lang] = dict(files=len(rows),bytes_in_tree=total,largest=max(x["size"] for x in rows))
    return dict(mode="inventory only",problem_files_opened=0,unfiltered_rows=None,
                eligible_rows=None,panels=output)


if __name__=="__main__":
    if not __debug__:raise ValueError
    print(json.dumps(inventory(),sort_keys=True,indent=2))
