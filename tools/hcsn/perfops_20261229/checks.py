"""Recompute the import metadata and exercise no-replace placement locally."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from supplement import check, dependencies, output, place, ITEMS
import deps


def verify(source, report):
    expected = json.loads((report/"supplement.json").read_bytes())
    inputs = dependencies(source,source)
    check(output(inputs)==expected, "record")
    recorded = json.loads((report/"scan.json").read_bytes())
    check(recorded["trial"]==deps.TRIAL and recorded["sources"]==6843 and
          recorded["catalog"]==deps.SHA,"scan identity")
    stage = deps.scan((src,(source/"codex-rs"/src).read_text()) for src,*_ in ITEMS.values())
    for key in ("outside", "other_literals"):
        check(json.loads(json.dumps(stage[key]))==recorded[key], "copy matches scan")
    refused = []
    with TemporaryDirectory() as d:
        root = Path(d).resolve()
        for src,*_ in ITEMS.values():
            p = root/"codex-rs"/src
            p.parent.mkdir(parents=True,mode=0o700)
            p.write_bytes((source/"codex-rs"/src).read_bytes())
        check(place(source,root)==inputs, "normal")
        before = [(root/path).stat().st_ino for path in ITEMS]
        check(place(source,root)==inputs and before==[(root/path).stat().st_ino for path in ITEMS],
              "repeat should not replace")
        for target in [*ITEMS, *("codex-rs/"+row[0] for row in ITEMS.values())]:
            p = root/target
            raw = p.read_bytes()
            p.write_bytes(raw[:-1])
            try:
                place(source, root)
            except ValueError:
                refused.append(target)
            check(p.read_bytes()==raw[:-1], "must not repair in place")
            p.write_bytes(raw)
        path = root/deps.CATALOG
        link = path.with_suffix(".copy")
        path.rename(link)
        path.symlink_to(link)
        try:
            place(source, root)
        except ValueError:
            refused.append("symlink")
    check(len(refused)==5,"negative cases")
    return dict(isolated_scan_sources=recorded["sources"], locally_rechecked_importers=2,
                successful_placements=1, equal_replays=1, replacement_refusals=refused,
                scanner_and_placement_test_only=True)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve(),Path(sys.argv[2])),
                     indent=2,sort_keys=True))
