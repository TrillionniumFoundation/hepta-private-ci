def validate_protocol(cfg):
    """Reject invalid identifiers before output creation or data generation."""
    candidates = cfg.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("candidates must be a nonempty list")
    if not all(isinstance(item, dict) for item in candidates):
        raise ValueError("candidate entries must be objects")
    identifiers = [item.get("name") for item in candidates]
    if not all(isinstance(name, str) and name for name in identifiers):
        raise ValueError("candidate identifiers must be nonempty strings")
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("candidate identifiers must be unique")
    primary = cfg.get("primary_candidate_id")
    if not isinstance(primary, str) or primary not in identifiers:
        raise ValueError("primary_candidate_id must exactly match one candidate")
    if not isinstance(cfg.get("primary_candidate_description"), str):
        raise ValueError("primary_candidate_description must be separate text")
    allowed = set(identifiers)
    allowed.update(item["name"] + "__erase_mem" for item in candidates if item.get("memory"))
    if "pred8" in allowed and "pred8_mem2" in allowed:
        allowed.add("pred8_mem2__routed")
    contrasts = cfg.get("contrasts")
    if not isinstance(contrasts, list) or not contrasts:
        raise ValueError("contrasts must be a nonempty list")
    for pair in contrasts:
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(name, str) for name in pair):
            raise ValueError("each contrast must contain two model identifiers")
        if pair[0] == pair[1] or any(name not in allowed for name in pair):
            raise ValueError("contrast identifiers must be distinct declared outputs")


