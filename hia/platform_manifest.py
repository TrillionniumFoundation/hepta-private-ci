"""Keep platform adapters in an explicit inventory separate from pure HIA modules."""
import hashlib


def require(value, message):
    if not value:
        raise ValueError(message)


def platform_entries(repo, lock, roles):
    names = lock.get("platform_components", [])
    rows = roles.get("platform_components", [])
    require(isinstance(names, list) and isinstance(rows, list), "invalid platform inventory")
    require(names in ([], ["fd_transfer"]), "unknown platform component")
    require(len(rows) == len(names) and {row["module"] for row in rows} == set(names),
            "platform roles and locked components differ")
    require(not set(names).intersection(lock["modules"]), "platform component overlaps pure HIA inventory")
    if not names:
        require("fd_transfer_profile" not in lock, "orphan FD profile")
        return [], {}
    require(lock.get("fd_transfer_profile") == "inherited-fd-transfer-v1", "unsupported FD platform profile")
    row = rows[0]
    require(row["entry_profile"] == lock["fd_transfer_profile"] and
            row["raw_abi_gate"] == "test_fd_transfer_abi.py", "FD profile or ABI gate differs")
    sources = row.get("additional_sources", {})
    expected = {"hia/fd_transfer_syscalls.S", "hia/fd_transfer.contract.json",
                "hia/fd_transfer.provenance.json"}
    require(isinstance(sources, dict) and set(sources) == expected, "FD additional source inventory differs")
    for relative, expected_hash in sources.items():
        actual = hashlib.sha256((repo / relative).read_bytes()).hexdigest()
        require(actual == expected_hash, "FD source changed: " + relative)
    return rows, sources


def native_links(text, platforms):
    import re
    pairs = re.findall(r'\b(link_native(?:_fd)?)\s*\(\s*"([a-z0-9_]+)"\s*\)', text)
    for function, name in pairs:
        require((function == "link_native_fd") == (name in platforms),
                "platform and pure HIA link profiles must stay separate")
    return [name for _, name in pairs]
