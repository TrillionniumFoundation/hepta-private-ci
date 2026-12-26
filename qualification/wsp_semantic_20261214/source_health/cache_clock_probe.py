"""Recheck maxima over every configured driver quote cache, without row output.

Unlike the bounded discovery tail, maxima here include every quote-shaped
object outside order/position/execution collections. No native calls or writes.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

CONFIG = Path('/home/alex/.config/heptatrader-laya-resident/b7ac48c539ce1962445c247a39b1c95ffb283d37ec4cb550df86c413f941187b.json')
CONFIG_SHA = '4428063fc149344022ff55e33bfabedac98e7ef5324cd2ccc64a6b6003259bf9'


def main():
    raw = CONFIG.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == CONFIG_SHA
    cfg = json.loads(raw)
    rows = []
    for instrument, root in sorted(cfg['driver_state_directories'].items()):
        for name in ('state.json', 'state.observation.json'):
            path = Path(root)/name
            if not path.is_file():
                continue
            raw = path.read_bytes()
            assert len(raw) <= 1024**2
            obj = json.loads(raw)
            count = 0
            quotes = 0
            maxima = {}
            def visit(v):
                nonlocal count, quotes
                count += 1
                assert count <= 20000, 'CACHE_WALK_BOUND'
                if isinstance(v, dict):
                    if 'bid' in v and 'ask' in v:
                        quotes += 1
                        for key in ('observed_at_ms', 't', 'known_at_ms', 'at_ms'):
                            if type(v.get(key)) is int:
                                maxima[key] = max(maxima.get(key, 0), v[key])
                    for key, value in v.items():
                        if key.lower() not in {'orders', 'positions', 'outbox', 'fills', 'executions'}:
                            visit(value)
                elif isinstance(v, list):
                    for value in v:
                        visit(value)
            visit(obj)
            rows.append({'instrument': instrument, 'file_kind': name,
                         'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw),
                         'visited_objects': count, 'quote_object_count': quotes,
                         'all_quote_metadata_maxima': maxima,
                         'maxima_utc': {key: datetime.fromtimestamp(value/1000, timezone.utc).isoformat()
                                        for key, value in maxima.items()},
                         'walk_complete': True,
                         'market_value_or_order_content_included': False})
    print(json.dumps({'schema': 'hepta.wsp.configured-cache-clock.v1',
                      'at_ms': int(time.time()*1000), 'configuration_sha256': CONFIG_SHA,
                      'driver_caches': rows, 'read_only': True, 'network_requests': 0,
                      'native_calls': 0, 'production_writes': 0,
                      'source_scope': 'Configured driver state and observation cache only; quote metadata, not renewed source authority.'}, indent=2), flush=True)


if __name__ == '__main__':
    main()
