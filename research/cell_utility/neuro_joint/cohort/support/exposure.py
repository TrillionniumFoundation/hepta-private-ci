"""Independent aggregate replay of the three service screens, including domain aliases."""
import json
import sys

from prefix import root
from ..samples import check, history, source_prefix
from .fit import HERE
from .panels import documents, screen, train_index


def audit(repo):
    frozen = json.loads((HERE/"training.json").read_text())["inputs"]
    old, keys, labels, masks = train_index(repo)
    known = set(labels.values())
    targets, seen = {}, set(keys.values())
    for split in ("test", "dev"):
        panel, files = set(), {}
        for file, digest, rows in documents(repo, split):
            files[file] = digest
            for row in rows:
                user = history(row)
                check(user not in seen, "repeat")
                seen.add(user)
                first = source_prefix(row)[0]
                if first in known:
                    panel.add(first)
        check(root(files) == frozen["targets"][split]["files"], "files")
        targets[split] = panel
    hidden = set.union(*targets.values())
    pool, summary = screen(labels, masks, hidden, set(old.local.ravel()) | set(old.held.ravel()))
    observed = frozen["exposure"]
    check(root(sorted(hidden)) == observed["source_digest"] and
          all(observed[k] == v for k, v in summary.items()), "screen")
    clean = [i for row in pool.values() for i in row]
    once = [i for i, key in labels.items() if key not in hidden]
    def domain(key):
        return key.rsplit("_", 1)[0]
    allowed = set.union(*(set.union(*masks[i]) for i in clean))
    def per_service(key):
        related = {k for k in allowed if domain(key) == domain(k)}
        def count(column):
            return sum(key in masks[i][column] for i in once)
        return dict(after_first_calls=count(2), listed=count(0), frames=count(1),
                    excluded_first=sum(s == key for s in labels.values()),
                    residual=sum(key in set.union(*masks[i]) for i in clean),
                    domain_variants=len(related),
                    domain_dialogues=sum(bool(related & set.union(*masks[i])) for i in clean))
    rows = [per_service(k) for k in sorted(hidden, key=root)]
    check(all(r["residual"] == 0 for r in rows), "residual")
    domain_pool = {s for s in allowed if domain(s) in {domain(k) for k in hidden}}
    return dict(service_summary=rows, domain_services=len(domain_pool),
                domain_dialogues=sum(bool(domain_pool & set.union(*masks[i])) for i in clean),
                domain_targets=sum(r["domain_variants"] > 0 for r in rows),
                target_overlap=len(set.intersection(*targets.values())), summary=summary)


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1]), sort_keys=True, indent=1, allow_nan=False))
