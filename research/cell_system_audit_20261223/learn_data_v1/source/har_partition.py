"""Subject-disjoint selection fixed before any observed task utility."""
from collections import defaultdict
from har_numeric import require

CLASSES = {2: 1, 3: 0}

def parse_integer_column(raw, lower, upper, name):
    require(raw.isascii() and len(raw) <= 1024 * 1024, name + " encoding/extent")
    lines = raw.decode("ascii").splitlines()
    require(0 < len(lines) <= 20000, name + " row count")
    values = []
    for line in lines:
        token = line.strip()
        require(token.isascii() and token.isdecimal() and len(token) <= 3, name + " integer syntax")
        value = int(token)
        require(lower <= value <= upper, name + " range")
        values.append(value)
    return values

def _key(split, row):
    return split + ":" + str(row).zfill(5)

def partition(train_subjects, train_labels, test_subjects, test_labels):
    require(len(train_subjects) == len(train_labels), "train row alignment")
    require(len(test_subjects) == len(test_labels), "test row alignment")
    train = sorted(set(train_subjects))
    test = sorted(set(test_subjects))
    require(len(train) == 21 and len(test) == 9, "official 21/9 subject partition")
    require(set(train).isdisjoint(test) and set(train) | set(test) == set(range(1, 31)),
            "disjoint complete thirty-subject partition")
    groups = {"T": [], "V1": [], "V2": [], "E": test}
    for rank, subject in enumerate(train):
        role = "V1" if rank % 7 == 5 else "V2" if rank % 7 == 6 else "T"
        groups[role].append(subject)
    rows = {"train": defaultdict(list), "test": defaultdict(list)}
    metadata = {}
    for split, subjects, labels in (("train", train_subjects, train_labels),
                                    ("test", test_subjects, test_labels)):
        for row, (subject, label) in enumerate(zip(subjects, labels)):
            require(1 <= subject <= 30 and 1 <= label <= 6, "row metadata range")
            if row % 2 == 0 and label in CLASSES:
                rows[split][(subject, label)].append(row)
                key = _key(split, row)
                metadata[key] = {"id": key, "split": split, "row_index_zero_based": row,
                                 "original_file_line_one_based": row + 1,
                                 "subject": subject, "original_label": label,
                                 "target": CLASSES[label]}
    by_class = {"T1": {}, "T2": {}}
    for label in CLASSES:
        ordered, positions = [], {subject: 0 for subject in groups["T"]}
        while len(ordered) < 256:
            progress = False
            for subject in groups["T"]:
                available = rows["train"][(subject, label)]
                index = positions[subject]
                if index < len(available):
                    ordered.append(_key("train", available[index]))
                    positions[subject] += 1
                    progress = True
                    if len(ordered) == 256:
                        break
            require(progress, "insufficient even training rows; no fallback")
        by_class["T1"][label], by_class["T2"][label] = ordered[:128], ordered[128:]
    roles = {
        "T1": by_class["T1"][2] + by_class["T1"][3],
        "T2": by_class["T2"][2] + by_class["T2"][3],
        "G2": by_class["T1"][2][:64] + by_class["T1"][3][:64]
              + by_class["T2"][2][:64] + by_class["T2"][3][:64],
    }
    for role in ("V1", "V2", "E"):
        split, cap = ("test", 64) if role == "E" else ("train", 32)
        selected = []
        for subject in groups[role]:
            for label in CLASSES:
                available = rows[split][(subject, label)]
                require(len(available) >= 16, "insufficient " + role + " subject/class even rows")
                selected += [_key(split, row) for row in available[:cap]]
        roles[role] = sorted(selected, key=lambda key: (metadata[key]["subject"],
                                                        metadata[key]["row_index_zero_based"]))
    primary = ("T1", "T2", "V1", "V2", "E")
    seen = set()
    for role in primary:
        require(len(roles[role]) == len(set(roles[role])), "duplicate role record")
        require(seen.isdisjoint(roles[role]), "overlapping primary role records")
        seen.update(roles[role])
    require(len(roles["G2"]) == 256 and len(set(roles["G2"])) == 256,
            "generation2 exact unique retention/recent mixture")
    require(set(roles["G2"]) <= set(roles["T1"]) | set(roles["T2"]), "generation2 training scope")
    selected_metadata = {key: metadata[key] for key in sorted(seen)}
    return {"subjects": groups, "roles": roles, "records": selected_metadata,
            "selection": "zero-based row parity within each original split file; never reset at subject/class boundaries",
            "feature_order": "channel-major interleaved signed_mean, mean_absolute",
            "validation_order": "subject then original row, without target/class fields in inputs"}
