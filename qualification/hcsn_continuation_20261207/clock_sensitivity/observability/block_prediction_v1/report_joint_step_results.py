"""Render the complete scalar collection; no numerical model or array work."""
import hashlib
import json
import pathlib
import time

ROOT = pathlib.Path(__file__).resolve().parent
started, cpu = time.monotonic(), time.process_time()
raw = (ROOT / "JOINT_STEP_COLLECTION.json").read_bytes()
c = json.loads(raw)
out = []


def text(value):
    out.append(value.strip() + "\n")


def table(headers, rows):
    out.append("| " + " | ".join(headers) + " |")
    out.append("| " + " | ".join(["---"] * len(headers)) + " |")
    for row in rows:
        out.append("| " + " | ".join(str(v) for v in row) + " |")
    out.append("")


def f(value):
    return f"{value:.12g}"


def point(name):
    seed, model, backend = name.split("__", 2)
    return f"{seed}/{model}/{'H' if backend == 'hcsn' else 'O'}"


text("""
# 原 GN 方向固定有限步联合门：完整结果

本轮在原八个 K20 终点上完成 **40 次真实新 A-block 拟合**，全部原总目标/Armijo 门通过，
但只有 15 个 trial 同时满足四项 view×family TRAIN 风险和 weighted mesh 的非增条件。
固定规则在三个 HCSN 点各选择 α=0.5；另一个 HCSN 点和全部四个 ordinary 点保持原状态。
这只是同一批 TRAIN 上的有限步可行性结果：**UNANCHORED / NO ADOPTION / retention NOT_ASSESSED**。
既有 future 失败、原 UNKNOWN 执行及成本、K3 缺失细分计时均保留。

“H 有 3/4 候选、ordinary 为 0/4”不能替代绝对能力或系统净收益比较。
930823/860201 的 ordinary 原 L-family 风险仍优于选中 H 的风险，详见第 4 节。
本轮没有新方向、新梯度/曲率、新结构、新 teacher/future/encoder/kernel 或独立科学样本。

## 1. 固定合同与唯一实际执行

原 source commit `a447d16a797664da7d44794ac6a33d90b0a4e3a0`、source packet v2
354,417 B，SHA256 `141e2850ac506b25cff6f6e7677714b12dd5046cd8ddeeabb3a53e20c5c9cde7`。
source manifest SHA256 `edd666e8035660c388ab9a29a1aafb12869ad4a6db934aaa3236a072da720528`。
输入 manifest SHA256 `e47076116b667ca85c5d675cf7324ebd7ce2d9d8a41b8553fccba53bc2d032c5`。
完整机器核验链保留于原件索引。

唯一数值 job `1a256768ad8-e37d-1d136`，stable key
`ca1a-k20-original-gn-joint-finite-steps-v1-20261208`，reused=false，succeeded 0，durable/complete。
ROG Python 3.14.4 / NumPy 2.3.5，单 BLAS，2 CPU / 2 GiB。此前 Colab 原请求仍 allocation_unknown，
Kaggle 原请求仍 kernels.get 403，未创建/重发任何云任务。ROG 是本轮显式 CPU 回退。

八点和原方向完整保留；每点从同一原 B/A/C 起点独立尝试
α={0.5,0.25,0.125,0.0625,0.03125} 全五格，之后选择最大合格 α。
原 α=1 仅为已揭晓的历史结果，不重拟、不计为本轮新候选或盲比较。
QR 同时运输 heads，slow 不变，再按同一 λ/mesh/单位求 A；未更换目标。
门要求 J 严格低于原与重建 baseline，并满足保守 Armijo；五项保护量逐项不超过两 baseline 的 min，正容差为零。
原与重建的全部同点 identity 检查均为 0，故本轮两 baseline 完全相同。
所有 40 格均实际完成，0 数值停机；不会用 raw slope 代替实际 finite gate。

## 2. 八点的原 baseline 与最终保留状态

H=HCSN，O=ordinary_linear；L/N 为原协议两族，0/1 为两 dt 视图。
下面数据保持原单位。J 包含 data、mesh 与 ridge，不能当作单族风险。
表格显示 12 位有效数字；完整 FP64 JSON 数值保留于 `JOINT_STEP_COLLECTION.json` 和原 `RESULTS.json`。
HOLD 行的最终状态就是原状态，拒绝的 trial 仍在第 5、6 节及完整原件中。
""")
input_digest = hashlib.sha256((ROOT / "JOINT_STEP_INPUTS.json").read_bytes()).hexdigest()
assert input_digest == "e47076116b667ca85c5d675cf7324ebd7ce2d9d8a41b8553fccba53bc2d032c5"
metrics = ["J", "view0_L", "view0_N", "view1_L", "view1_N", "weighted_mesh"]
rows = []
for r in c["all_eight_points"]:
    for label, obj in [("原 baseline", r["baseline"]),
                       (f"选中 α={r['selected_alpha']}" if r["selected_alpha"] else "HOLD 原状态", r["selected_or_held"])]:
        rows.append([point(r["point"]), label] + [f(obj[k]) for k in metrics])
table(["点", "状态", "J", "L0", "N0", "L1", "N1", "mesh"], rows)
text("### 相对原 baseline 的最终变化（%）")
table(["点", "J", "data", "ridge", "L0", "N0", "L1", "N1", "mesh"],
      [[point(r["point"])] + [f(r["relative_percent"][k]) for k in
        ["J", "data", "ridge", "view0_L", "view0_N", "view1_L", "view1_N", "weighted_mesh"]]
       for r in c["all_eight_points"]])
text("""
## 3. 被证据区分的两个机制问题

**930823/860203/H：所尝试五格都只被 mesh 拒绝。** 四项 TRAIN 风险和 J 均改善，
但 mesh 从原 1.5141563133376058e−6 分别增加 1.3055010986296165e−7、
4.9262310845625993e−8、1.7539364549059997e−8、6.433805450423081e−9、
2.548730535394417e−9。原方向的 raw mesh slope 为正，与这五格的观察一致；
它仍不是精确方向证书，也不证明所有更小 α 或所有其他方向必定不可行。
本轮没有继续减小 αmin，也没有因只失败一个约束而放宽 mesh 门。

**930827/860203/H：原 α=1 的有限步 mesh 反转可以由预定较小步避免。**
旧 α=1 的 mesh 增加约 112.717%；本轮 α=0.5 的 mesh 下降约 9.390%，四风险和 J 同时下降。
保护曲线不是单调的：α=0.25 的 mesh 降幅大于 α=0.5，但冻结选择规则仍选择最大合格 α=0.5，
未按事后 mesh 最优改选。这说明原 raw 全负斜率不保证任意有限步保护，实际门不可省略。

ordinary 的拒绝也不隐藏：930823/860201 五项全升；930823/860203 的 L0/L1/N1 上升；
930827 两个 ordinary 点的 L0/L1/mesh 上升。所有这些 trial 的总 J 都下降，
因此总目标下降、各族保护、梯度范数下降和未来保持是不同命题。
930823/860203/O 在 α=1/32 的 N1 增量只有 9.03227145854224e−15；它按冻结零容差门拒绝，
不能被解释为已证明有统计意义的损害。没有区间误差证书，tiny FP sign 仍只是原始数值诊断。

## 4. ordinary 的绝对质量与实际成本

下面的族风险是两个原 dt 视图的均值，不代表独立样本。H/O 比值小于 1 只表示该 TRAIN 指标较低。
H 在 930823/860201 的 L 均值仍是 ordinary 的约 1.88146 倍；不能用候选通过率隐去这一劣势。
两个目标 seed、四成员、同一时间轨迹和两 dt 视图不能当作大 N 的独立验证样本。
""")
table(["seed/model", "H 最终 L", "O 原 L", "H/O L", "H 最终 N", "O 原 N", "H/O N"],
      [[f"{h['seed']}/{h['model'].split('__')[0]}", f(h["selected_risk_per_family"][0]),
        f(o["baseline_risk_per_family"][0]), f(p["H_over_ordinary_by_family"][0]),
        f(h["selected_risk_per_family"][1]), f(o["baseline_risk_per_family"][1]),
        f(p["H_over_ordinary_by_family"][1])]
       for h, o, p in zip(c["all_eight_points"][::2], c["all_eight_points"][1::2], c["paired_absolute_quality"])])
text("### 原目标三项分解：baseline → 最终保留")
table(["点", "data 原", "data 最终", "mesh 原", "mesh 最终", "ridge 原", "ridge 最终"],
      [[point(r["point"])] + [f(obj[k]) for k in ["data", "weighted_mesh", "ridge"]
       for obj in [r["baseline"], r["selected_or_held"]]] for r in c["all_eight_points"]])
text("""
## 5. 完整 40 格：实际总目标及三项

下面全部是已执行的实际 trial，不只列被选中的三格；PASS=通过本轮联合 TRAIN 门，REJECT=保护门拒绝。
""")
table(["点", "α", "联合门", "J", "data", "mesh", "ridge"],
      [[point(t["point"]), f(t["alpha"]), "PASS" if t["joint_accepted"] else "REJECT"] +
       [f(t["candidate"][k]) for k in ["J", "data", "weighted_mesh", "ridge"]] for t in c["all_forty_trials"]])
text("### 完整 40 格：四项原单位 TRAIN 风险")
table(["点", "α", "L0", "N0", "L1", "N1"],
      [[point(t["point"]), f(t["alpha"])] + [f(t["candidate"][k]) for k in
       ["view0_L", "view0_N", "view1_L", "view1_N"]] for t in c["all_forty_trials"]])
text("""
## 6. 全部 25 次拒绝的实际 margin

margin=候选值−保护上界；正值拒绝。全五项都列出，负值表示该项未阻断。
40 格 J 与保守 Armijo margin 均通过；完整 margin 和原 solver rank/spectrum/rcond/残差保留于 JSON。
""")
table(["点", "α", "ΔL0", "ΔN0", "ΔL1", "ΔN1", "Δmesh"],
      [[point(t["point"]), f(t["alpha"])] + [f(t["margins_candidate_minus_upper"][k]) for k in
       ["view0_L", "view0_N", "view1_L", "view1_N", "weighted_mesh"]]
       for t in c["all_forty_trials"] if not t["joint_accepted"]])
text("""
## 7. 完整可观察工作账与累计限制

本轮 40 A fits、40 显式独立 rank-SVD、40 QR、88 完整 evaluate、168 BA products 全计费；
25 拒绝 fit 不删除。40 SVD 是显式独立 rank 检查调用，不是底层全部矩阵分解次数；
40 次 `lstsq` 内部 LAPACK 求解/分解及返回谱成本包含拟合实测 wall/CPU。
预测核心乘法 61,095,936、BA 乘法 451,584 是指定类别计数，不是总硬件 FLOPs。
RHS 标签项 81,920，旧/新 augmented 残差标签项各 81,920，evaluate 标签残差项 180,224。
两个原目标共 2,048 scalar 坐标，标签被多次读取，不新增独立 N，也不是零监督计算。

原已命名 predictive fits 792 → **832**；原 block fits 384 → **424**。
包括原 K3 56、K20 新增 272、GN/BCD 新增 56 和本轮 40；其余上游基底/读出搜索仍在完整旧账中。
不是只给最后三个选中 head 计费。B84+A96+C8 共 188 存储系数，GL(3) 重参数化使它不等于严格有效自由度。
旧 full 904 和固定 basis 104 仅是存储参数参照，不在本轮重拟。
""")
timings = [("唯一 wrapper wall", c["execution"]["wrapper_seconds_before_receipt"]),
           ("child user CPU", c["execution"]["child_user_seconds"]),
           ("child system CPU", c["execution"]["child_system_seconds"]),
           ("driver wall，含summary", c["driver_wall_seconds"]), ("driver CPU，含summary", c["driver_CPU_seconds"]),
           ("全部 trial wall，未含checkpoint", c["raw_cost"]["joint_trial_wall_seconds"]),
           ("全部 trial CPU，未含checkpoint", c["raw_cost"]["joint_trial_CPU_seconds"]),
           ("lstsq 子计时 wall", c["raw_cost"]["lstsq_seconds"]),
           ("完整归档 wall", c["archive"]["wall_seconds_including_metadata_and_fsync"]),
           ("完整归档 CPU", c["archive"]["CPU_seconds_including_metadata_and_fsync"]),
           ("明确列举的本地 sidecar wall", c["listed_sidecar_wall_seconds"]),
           ("本次 JSON collection wall（另列）", c["collection_wall_seconds_before_encoding"]),
           ("本次 JSON collection CPU（另列）", c["collection_CPU_seconds_before_encoding"])]
table(["实际量", "秒"], [[name, f(v)] for name, v in timings])
text("上述子计时互相嵌套，不能相加冒充总耗时。旧数学核的失败细分计时有边界，原总 wall/CPU 捕获保留；本轮没有数值失败。")
table(["backend", "fits", "点内 wall", "点内 CPU", "含共享 wrapper wall 分摊", "driver CPU 分摊", "此前条件全列 wall", "含本轮及列举sidecar wall"],
      [[name, b["A_fits"]] + [f(b[k]) for k in ["branch_wall_seconds", "branch_CPU_seconds",
       "allocated_wrapper_wall_seconds", "allocated_driver_CPU_seconds", "prior_conditional_all_listed_wall_seconds",
       "conditional_inclusive_all_listed_wall_seconds"]] for name, b in c["backend_cost"].items()])
text("""
共享 wrapper 剩余、完整 archive 和列举 sidecars 按八点等份记账；这只是明确的分摊约定，
不表示各点被独立重跑或获得相同实际 compute。单看新增 wrapper，ordinary 更低耗时；
合并被列举的旧 GN/曲率/QR/方向诊断成本后条件累计接近，不能因此宣称同预算支配。
旧 GN 包含专属曲率缓存后的成本反转保留，原 BCD 八终点未被本轮替代或删除。
本轮 collection/rendering 和网络运输观察另列，未偷偷藏入模型拟合时间。

这些只是可观察、明确列举的分支账，**不是整个项目全成本**。未知旧 TRAIN job 的执行/业务效果/成本仍 UNKNOWN；
K3 未落盘 timings 仍 MISSING；原 clock 5 个已观察 + 1 UNKNOWN 不改。旧 future 揭晓不被本轮 TRAIN 结果覆写。

## 8. 完整原件与回读边界

完整 remote archive：
`/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/functional_K20_GN_joint_finite_steps_complete_v1/FULL_ARTIFACT.tar.gz`

28,725,123 B / 270 成员，SHA256
`f3869432f9e5f2cecc3e16e207aeb9cd271d728b7b692cb2daf538f6e9b219a1`。
INDEX SHA256 `4a0ceb93eb583c2a1c1fe79ad55ec80b35e6735b6bc4a9dc725d381c8e9e1c2e`。
56 checkpoints / 3,568 完整原数组 / 29,425,504 raw bytes，全部 NPZ member bytes/header/dtype/shape/hash 已由只读归档核验。
40 个实际 trial 和原17完整输入NPZ身份/130选中数组完整清单都保留。没有再做任何拟合来补原件。

metadata 包 804,233 B / 215 成员，SHA256
`544119179b4c1157e61512d6fa5953c885a6150baaec4300d0ec984f00765bcb`。
本地逐成员回收 5,268,509 B 的 metadata，215 成员逐 SHA 核对；56 NPZ 仅保留远端完整引用，
不声称已全量下载原数组。本地 `joint_step_evidence_v1/LOCAL_RECOVERY.json` 给每个原件和 NPZ 引用。

数值 stdout 36,011 B，SHA256 `3bc9721a19d7a0d241123ef4bc59ccafcb11ac4f73e77157eaa21c4a3da2c686`；
stderr 为 1 字节换行。中途一页读取出现 SSH 255，已保存原失败响应，再以同 job/offset 只读回收；
没有换身份执行数值。归档 job `1a25679f902-e37d-1d174` succeeded 0 / durable complete，
只做字节/hash/header工作，0 数值步骤。

完整标量机器稿 `JOINT_STEP_COLLECTION.json`，原件 `joint_step_evidence_v1/functional_K20_GN_joint_finite_steps_v1/results/RESULTS.json`。
collection 只用原 JSON 算术复核全部 40 门、选取规则、同点 identity 和累计计数；0 NPZ / 0 fit / 0 新目标求值。

## 9. 下一步范围

先推导 active constraints 和共同可行方向条件，特别是 H930823/860203 的 mesh 阻塞及 ordinary 的族风险冲突。
现有方向的标量斜率不足以判定所有方向可行性；零一阶斜率也不能保证回溯后非增。
若下一阶段需要完整约束梯度或新方向，应先冻结全八点的共同算法、实际矩阵/标签访问/求解预算及实际联合门，
再审源码，不能因为本轮 HOLD 自动追加更小 α、新 fits、未来或结构。
无可证实可行候选时明确 abstain；当前三个研究候选也不获得 native CURRENT、采用或 RSI 资格。
""")
payload = ("\n".join(out).rstrip() + "\n").encode()
with (ROOT / "JOINT_STEP_RESULTS.zh-CN.md").open("xb") as handle:
    handle.write(payload)
receipt = {"schema": "hepta.joint-step-metadata-report.v1", "input_bytes": len(raw),
           "input_sha256": hashlib.sha256(raw).hexdigest(), "output_bytes": len(payload),
           "output_sha256": hashlib.sha256(payload).hexdigest(), "NPZ_opened": 0, "new_fits": 0,
           "wall_seconds_before_receipt": time.monotonic() - started,
           "CPU_seconds_before_receipt": time.process_time() - cpu}
with (ROOT / "JOINT_STEP_REPORT_RECEIPT.json").open("x") as handle:
    json.dump(receipt, handle, indent=2, ensure_ascii=False)
    handle.write("\n")
print(json.dumps(receipt))
