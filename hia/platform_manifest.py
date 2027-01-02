"""Keep platform adapters in an explicit inventory separate from pure HIA modules."""
import hashlib

from fd_archive import PROFILES


def require(value, message):
    if not value:
        raise ValueError(message)


def platform_entries(repo, lock, roles):
    names = lock.get("platform_components", [])
    rows = roles.get("platform_components", [])
    require(isinstance(names, list) and isinstance(rows, list), "invalid platform inventory")
    require(names in ([], ["fd_transfer"], ["fd_transfer", "fd_sync"]), "unknown platform component")
    require(len(rows) == len(names) and {row["module"] for row in rows} == set(names),
            "platform roles and locked components differ")
    require(not set(names).intersection(lock["modules"]), "platform component overlaps pure HIA inventory")
    require(all(name in names or name + "_profile" not in lock for name in PROFILES), "orphan FD profile")
    captured = {}
    for row in rows:
        name = row["module"]
        profile = PROFILES[name][0]
        require(lock.get(name + "_profile") == profile, "unsupported FD platform profile")
        require(row["entry_profile"] == profile and row["raw_abi_gate"] == "test_" + name + "_abi.py",
                "FD profile or ABI gate differs")
        sources = row.get("additional_sources", {})
        expected = {"hia/" + name + suffix for suffix in ("_syscalls.S", ".contract.json", ".provenance.json")}
        require(isinstance(sources, dict) and set(sources) == expected, "FD additional source inventory differs")
        for relative, expected_hash in sources.items():
            require(hashlib.sha256((repo / relative).read_bytes()).hexdigest() == expected_hash,
                    "FD source changed: " + relative)
        captured.update(sources)
    return rows, captured



def native_links(text, platforms):
    import re
    pairs = re.findall(
        r'((?<![\w:#])(?:::)?(?:(?:r#)?[^\W\d]\w*\s*::\s*)*link_owned_native'
        r'|\blink_native(?:_fd)?)'
        r'\s*\(\s*"([a-z0-9_]+)"\s*\)', text)
    owned = {"gaussian_pairwise_frame": "gaussian_owned::link_owned_native",
             "gaussian_pairwise_forecast": "gaussian_forecast_owned::link_owned_native"}
    for function, name in pairs:
        if function.endswith("link_owned_native") or name in owned:
            require(function == owned.get(name) and name not in platforms,
                    "only the explicit Gaussian owned link is admitted")
        else:
            require((function == "link_native_fd") == (name in platforms),
                    "platform and pure HIA link profiles must stay separate")
    return [name for _, name in pairs]
