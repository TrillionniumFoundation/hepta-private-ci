"""Only the eight fixed rows are decoded. No query, score or answer is imported."""
from hashlib import sha256
from pathlib import Path
import base64,struct
PACKET=Path(__file__).resolve().parent.parent/"table_bridge"/"PAYLOAD.base64"
ID="07f76b51c2044b7f267fbaa3d43df1625aa408d8b6b9d9668b981294fd784273"


def prompts():
    data=base64.b64decode(b"".join(PACKET.read_bytes().split()),validate=True)
    if len(data)!=1428 or data[:8]!=b"HTRBR001" or sha256(data).hexdigest()!=ID:
        raise ValueError("different packet")
    rows=[struct.unpack_from("<4i",data,52+16*i) for i in range(8)]
    a,b,c,d,e,f,g,h=rows
    return (
        f"Add {a[2]} and {b[2]}",
        f"Subtract {b[2]} from {a[2]}",
        f"{a[1]} 乘以 {c[1]}",
        f"Divide {b[2]} by {b[1]}",
        f"Add {a[1]} and {b[1]}, if the result is at least 23, add {c[1]} otherwise subtract {f[1]}",
        f"{d[2]} 减去 {f[2]}，如果结果至少 {c[1]}，则加上 {e[1]}，否则乘以 {g[1]}",
    )
