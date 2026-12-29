"""Only test stat for config file candidates. No config content is loaded."""
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
def source():
    raw=(HERE/'port_probe.py').read_text()
    assert raw.count("'/etc/codex',")==1
    raw=raw.replace("'/etc/codex',","'/etc/codex/config.toml','/etc/codex/requirements.toml','/etc/codex/managed_config.toml',")
    return raw
def build():
    v=source().replace("Path(__file__).with_name('guard.in').read_text()",repr((HERE/'guard.in').read_text()))
    return v.encode()
if __name__=='__main__':
    import sys
    script=build()
    with Path(sys.argv[1]).open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
