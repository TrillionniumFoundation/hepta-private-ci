from pathlib import Path; assert not Path('/workspace/.git').exists(); assert not Path('/home/runner/work').exists(); p=Path('/workspace/.hepta-write-probe'); failed=False
try: p.write_bytes(b'x')
except OSError: failed=True
assert failed