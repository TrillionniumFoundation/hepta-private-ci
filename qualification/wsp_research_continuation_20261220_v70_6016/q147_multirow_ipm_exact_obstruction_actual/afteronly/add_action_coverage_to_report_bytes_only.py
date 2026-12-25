from pathlib import Path
import hashlib,os,difflib
C=Path("/home/agent/wsp601614-q147-multirow-ipm-closeout-20261221-v1")
p=C/"REPORT_Q147_IPM_EXACT_OBSTRUCTION_ZH.md"
old=p.read_bytes()
assert hashlib.sha256(old).hexdigest()=="e2a0da57b0f9c17ef1a0347adbb1a54fb421e3624ab1c5d5559e9a6202af2f74"
add="""### 动作0–5完整覆盖及独立读出限制

另按99条原身份逐条计数，得到下表；合计每条行恰有一个 target/witness 与一个 opponent。

| action | target/witness 行数 | opponent 行数 | 任一角色出现的行数 |
|---|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 40 | 48 | 88 |
| 2 | 30 | 29 | 59 |
| 3 | 0 | 0 | 0 |
| 4 | 13 | 12 | 25 |
| 5 | 16 | 10 | 26 |

原编译布局的三个 continuation head 对应 actions1、2、3。因此 **action3 完全没有参与本99行支持**；action0同样未出现。在保持特征、其他动作输出及原目标比较不变的线性合同中，只改变 action3 的独立读出，甚至只为这个动作增加独立特征，都不会改变上述99条矛盾行。这个结论不包括共享 body 变化、改变 target、完整 F64 Actor 或重新定义 NDU 目标。

完整原行索引计数见 [SUPPORT_ACTION_COVERAGE.json](../afteronly/SUPPORT_ACTION_COVERAGE.json)；只读标签，没有新增系数/乘子/gap/rank 运算。新编辑方向的纸面推导另有 [独立静态审阅](../afteronly/DUAL_WEIGHT_REPAIR_THEOREM_STATIC_REVIEW_ZH.md)。

"""
anchor="在这些映射中，真正的原 root=0 身份共4个"
text=old.decode()
assert text.count(anchor)==1
new=text.replace(anchor,add+anchor).encode()
def put(dst,data):
 dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.exists():
  assert dst.read_bytes()==data
 else:
  with dst.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
put(C/"history"/"REPORT_BEFORE_ACTION_COVERAGE_ZH.md",old)
diff="".join(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),fromfile="report-before-action-coverage",tofile="report-with-action-coverage")).encode()
put(C/"ACTION_COVERAGE_REPORT_ADDITION.diff",diff)
tmp=p.with_suffix(".md.new")
put(tmp,new);os.replace(tmp,p)
theory=Path("/home/agent/wsp601614_latest_wsp_v69/Dual_Obstruction_Guided_Weight_Space_Repair_ZH.md").read_bytes()
assert len(theory)==6896 and hashlib.sha256(theory).hexdigest()=="052391f01f8e4c634fd3402e4f95d1b7d2d0c134c89334d794e02970c6dc2cca"
put(C/"reviewed_theory"/"Dual_Obstruction_Guided_Weight_Space_Repair_ZH.md",theory)
for item in [p,C/"DUAL_WEIGHT_REPAIR_THEOREM_STATIC_REVIEW_ZH.md",C/"ACTION_COVERAGE_REPORT_ADDITION.diff"]:
 b=item.read_bytes(); print(str(item),len(b),hashlib.sha256(b).hexdigest())

