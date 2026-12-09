"""Recheck reported science without repeating protected optimization."""
import gzip, hashlib, json, subprocess, sys
from pathlib import Path
def main():
    root=Path(__file__).resolve().parent
    packet=root/'metric-science.json.gz';runtime=json.loads((root/'metric-runtime.json').read_bytes())
    assert hashlib.sha256(packet.read_bytes()).hexdigest()==runtime['packet_sha']
    assert len(packet.read_bytes())==runtime['bytes']
    out=subprocess.run([sys.executable,str(root/'verify_results.py'),str(packet)],check=True,capture_output=True)
    expected=json.loads((root/'RESULTS.json').read_bytes())
    assert json.loads(out.stdout)==expected
    print('Verified geometry, all archived tours, first-deployment feedback identity, budgets, decisions, and both paired bounds.')
if __name__=='__main__':main()
