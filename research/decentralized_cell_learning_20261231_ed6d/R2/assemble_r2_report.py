"""Assemble the updated audit while retaining its fixed earlier sources."""
import hashlib
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent
previous_root = root.parent / "published_delivery" / "final_bundle"
previous = (root.parent / "published_delivery" / "Hepta_Decentralized_Learning_Audit_20261231_ZH.md").read_text()
body = previous[previous.index("## 三、轨迹接入与系统分层"):previous.index("## 十、剩余 blocker 与关闭条件")]
body = body.replace("本轮", "前序研究轮次")
body = re.sub(r"^(#{2,3}) ", lambda match: "#" + match.group(1) + " ", body, flags=re.M)
body = "\n".join(line for line in body.splitlines() if not line.startswith("![")) + "\n"
source_url = "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/"


def fixed_link(match):
    target = match.group(2)
    if re.match(r"^(https?://|#|sandbox:)", target):
        return match.group(0)
    assert (previous_root / target).is_file(), target
    return "[" + match.group(1) + "](" + source_url + target + ")"


body = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", fixed_link, body)
parts = [
    (root / "REPORT_R2_HEAD.md").read_text(),
    (root / "UPSTREAM_8F002_PROGRESS_ZH.md").read_text(),
    (root / "UPSTREAM_E067_PROGRESS_ZH.md").read_text(),
    (root / "UPSTREAM_CURRENT_AND_NEWTON_ZH.md").read_text(),
    (root / "JOINT_TARGET_GEOMETRY_PROGRESS_ZH.md").read_text(),
    (root / "INTEGRATION_AND_TRACKING_PROGRESS_ZH.md").read_text(),
    (root / "LATEST_PROGRESS_AND_POWER_ZH.md").read_text(),
    "## 六、完整架构、理论与 HIA 分析\n\n以下保留已经核对的理论与架构；前序测试本次未重复运行。新增实验及 profile 来源边界以本版第三节为准。新 HIA 和 typed resolver 资格见前两节。\n",
    body,
    (root / "REPORT_R2_TAIL.md").read_text(),
]
destination = root / "Hepta_Decentralized_Learning_Audit_20261231_ZH.md"
destination.write_text("\n".join(parts))
raw = destination.read_bytes()
print(json.dumps({"file": str(destination), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, ensure_ascii=False))
