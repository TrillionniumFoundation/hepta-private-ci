"""Complete frozen parent reuse; no replacement of the prior F/R namespaces."""
from pathlib import Path
import sys
import iw_contract as R


def configure(root, source_sha, forward, replay):
    root = Path(root).resolve(strict=True)
    parent = root / 'dependencies/accepted_parent'
    sys.path.insert(0, str(parent / 'source'))
    sys.path.insert(0, str(parent / 'dependencies/same_point/source'))
    import eg_sources
    own = eg_sources.inventory(root, source_sha)
    import sw_sources
    inherited = sw_sources.configure(parent, R.PARENT_SOURCE, forward, replay)
    for path in (root / 'source').glob('*.py'):
        module = sys.modules.get(path.stem)
        if module is not None and Path(module.__file__).resolve() != path:
            raise ValueError('New iterative source namespace is already occupied')
    sys.path.insert(0, str(root / 'source'))
    return {'own': own, 'inherited': inherited}


def after(root, source_sha, binding):
    from eg_sources import inventory
    from ep_bootstrap import source_after
    from sw_replay_source import source_after as replay_after
    return {'own': inventory(root, source_sha),
        'forward': source_after(Path(binding['provider_root']), R.FORWARD_SOURCE),
        'replay': replay_after(binding['replay_provider_root'])}
