"""Exact original 164-member menu validation, with direct-initial preflight."""
from protocol import SEEDS, ARMS, RADIUS_POWERS, CONTEXTS, decode, pin


def validate_menu(inputs):
    public_bytes = inputs.read("PUBLIC_INPUT.original.json")
    menu_bytes = inputs.read("MENU.json")
    proposal_index_bytes = inputs.read("output/PROPOSAL_INDEX.json")
    public, menu, index = map(decode, (public_bytes, menu_bytes, proposal_index_bytes))
    contexts = public["contexts"]
    if ([c["id"] for c in contexts] != list(CONTEXTS)
            or [c["split"] for c in contexts] != ["train", "train", "eval", "eval"]
            or menu["seeds"] != list(SEEDS) or menu["arms"] != list(ARMS)
            or menu["radius_powers"] != list(RADIUS_POWERS)
            or menu["context_order"] != list(CONTEXTS)):
        raise ValueError("complete original context/seed/arm/radius order")
    expected_proposals = [(seed, arm, power) for seed in SEEDS for arm in ARMS
                          for power in RADIUS_POWERS]
    proposals, cases = menu["proposals"], menu["cases"]
    if len(proposals) != 16 or len(cases) != 64 or len(index["proposals"]) != 16:
        raise ValueError("fixed 16-proposal / 64-context input")
    indexed = {row["id"]: row for row in index["proposals"]}
    if len(indexed) != 16:
        raise ValueError("unique original proposal index")
    expected_names = {"PUBLIC_INPUT.original.json", "MENU.json", "output/PROPOSAL_INDEX.json",
                      "INPUT_ARCHIVE_INDEX.json"}
    for number, (proposal, identity) in enumerate(zip(proposals, expected_proposals)):
        seed, arm, power = identity
        identifier = "s" + str(seed) + "-" + arm + "-r" + str(power)
        if (proposal["index"] != number or proposal["id"] != identifier
                or (proposal["seed"], proposal["arm"], proposal["radius_power"]) != identity
                or proposal["record_file"] != "candidates/" + identifier + ".json"
                or proposal["parameter_file"] != "candidates/" + identifier + ".f64le"):
            raise ValueError("original proposal identity/order/path")
        for field, path in (("record", proposal["record_file"]),
                            ("parameters", proposal["parameter_file"])):
            name = "output/" + path
            entry = indexed[identifier][field]
            if (entry["relative"] != path or inputs.expected[name] !=
                    {"bytes": entry["bytes"], "sha256": entry["sha256"]}):
                raise ValueError("proposal-index original member pin")
            expected_names.add(name)
        for context_index, context in enumerate(contexts):
            case_index = 4 * number + context_index
            row = cases[case_index]
            case_id = identifier + "-" + context["id"]
            if (row["index"] != case_index or row["id"] != case_id
                    or row["proposal_id"] != identifier or row["context_index"] != context_index
                    or row["context_id"] != context["id"] or row["split"] != context["split"]
                    or (row["seed"], row["arm"], row["radius_power"]) != identity
                    or row["result_file"] != "cases/" + case_id + ".json"
                    or row["solve_file"] != "solves/" + case_id + ".json"):
                raise ValueError("original full context identity/order/path")
            expected_names.update({"output/" + row["result_file"], "output/" + row["solve_file"]})
    if set(inputs.expected) != expected_names:
        raise ValueError("menu must account for all 164 admitted members")
    return public, menu, {"public": pin(public_bytes), "menu": pin(menu_bytes),
                          "proposal_index": pin(proposal_index_bytes)}


def preflight_initial_words(inputs, menu, report):
    """Saved-text identity only; the later InitialPoint performs paid admission."""
    import re
    from radial_input import _snapshot_record
    pattern = re.compile(r"[0-9a-f]{16}\Z")
    if type(report) is not dict or report:
        raise ValueError("empty caller-owned initial preflight receipt")
    report.update({"complete": False, "proposals": [], "seeds": [],
                   "new_NN_or_interval_calls": 0,
                   "scope": "word equality and original byte identity, not interval evaluation"})
    initial_by_seed = {}
    for row in menu["proposals"]:
        raw = inputs.read("output/" + row["record_file"])
        parameters = inputs.read("output/" + row["parameter_file"])
        source = _snapshot_record(decode(raw))
        expected = {key: row[key] for key in ("id", "seed", "arm", "radius_power")}
        if source["definition"] != expected:
            raise ValueError("all-originals initial preflight proposal identity")
        initial = tuple(source["initial_parameter_words"])
        if any(not pattern.fullmatch(w) or ((int(w, 16) >> 52) & 2047) == 2047
               for w in initial):
            raise ValueError("finite canonical original initial words")
        if row["seed"] in initial_by_seed and initial_by_seed[row["seed"]] != initial:
            raise ValueError("initial words differ within a frozen seed")
        initial_by_seed[row["seed"]] = initial
        if b"".join(bytes.fromhex(w)[::-1] for w in source["parameter_words"]) != parameters:
            raise ValueError("endpoint bytes differ in initial preflight")
        report["proposals"].append({"id": row["id"], "proposal": pin(raw),
                                     "endpoint": pin(parameters), "initial_words_equal": True})
    if list(initial_by_seed) != list(SEEDS) or len(report["proposals"]) != 16:
        raise ValueError("complete fixed two-seed preflight")
    for seed in SEEDS:
        raw = b"".join(bytes.fromhex(w)[::-1] for w in initial_by_seed[seed])
        report["seeds"].append({"seed": seed, "proposal_count": 8,
                                "initial_80_f64le": pin(raw), "all_eight_words_identical": True})
    report["complete"] = True
    return report

