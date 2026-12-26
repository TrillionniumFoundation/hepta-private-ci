"""Check continuity across a new Rust image, exact process isolation and all account variants."""
import json
from pathlib import Path
import sys

from cache_tasks import require
from settle_payer_review import read
from settle_terminal_check import main as prior
from settle_terminal_check import trials

IMAGE = "16f4067920279293122e432b699f548065b07355623b4699569d8b0cde47e2a8"


def check(paths):
    require(len(paths) in (0,4),"archive baseline isolated resident")
    build = read("release_build")
    old = read("build")
    require(build["same_image"] is False and build["sha"]==IMAGE!=old["sha"],"rebuild")
    require(all(old[k]==build[k] for k in ("profile","dependencies")) and build["build_count"]==1,"scope")
    suite = read("isolate")
    require(suite["sha"]==IMAGE and len(set(suite["passed"]))==len(suite["passed"])==24,"suite")
    require("learning_fit::cache::cold_reader_waits_for_both_terminal_files" in suite["passed"] and
            suite["external"]==["learning_fit::cache::calendar_refresh_with_external_questions"] and
            not set(suite["external"]).intersection(suite["passed"]),"tests")
    methods = ["baseline","isolated","resident"]
    current = trials(["release_"+k for k in methods],IMAGE,build,paths)
    earlier = prior([])["complete"]
    for method in methods:
        require(all(current[method][key]==earlier[method][key] for key in
                    ("slots","actions","crashes","charges","physical","adopt","retain")),"change")
    return dict(profile=build["profile"],image=IMAGE,methods=current,regular_tests=len(suite["passed"]),
                controlled_slots=sum(v["slots"] for v in current.values()),quota=False)


if __name__=="__main__":
    print(json.dumps(check(list(map(Path,sys.argv[1:]))),sort_keys=True,indent=2))
