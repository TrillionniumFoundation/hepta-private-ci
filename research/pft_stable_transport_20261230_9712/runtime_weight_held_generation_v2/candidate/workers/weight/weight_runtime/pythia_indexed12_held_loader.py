"""Explicit entry for one held-generation provider; no automatic recovery/retry."""
from .errors import canonical, loads, need
from .pythia_held_contract import PROFILE, load_held_profile
from .pythia_indexed12_contract import PROFILE_NAME
from .pythia_indexed12_loader import _load_pythia_indexed12


def load_pythia_indexed12_held(config, policy, store):
    need(type(config) is dict and set(config) ==
         {"profile", "generation", "assets", "worker_package_sha256", "hepta_root"} and
         config.get("profile") == PROFILE,
         "HELD_CONFIG", "The held provider requires its separate explicit profile")
    load_held_profile({})
    root = store.root / "indexed12-held-session-v1"
    need(not root.exists() and not root.is_symlink(),
         "HELD_RECOVERY_ONLY", "Existing held intent is evidence-only; never reload and resume")
    copied = loads(canonical(config))
    copied["profile"] = PROFILE_NAME
    return _load_pythia_indexed12(copied, policy, store, held=True)
