# V3 最小继任、冻结范围与未执行入口

父包为 V2 `5df859a414d26237b876a693a788edd635c489b2`，450829 B / SHA256 `0aae05d3d4f4a3b9492af3403805c1ca9b7cc6318b86d56e2e38eae4c5389736`。父包、其 IO 修复、全部历史证据保持不动。

## 准确增量

只修改 `source/paired_bounds.py::propagate` 一个函数。`source/saved_inputs.py`、`source/reanalyze.py` 为 V2 原字；它们的首错/成员流关闭/归档后核/短写/最终化处理不重写。

旧 weighted、extreme、交集及原 logical checkpoint 仍按原顺序计算。其后新增归一化投影、signed inverse、六项逐端点支配比较；只有全部成立才返回新界。`strictly_narrower=false` 是合法结果，不因此拒绝或调方法。新的代数域/支配失败是显式 ValueError，不用宽界掩盖，不重试。

所有成功 propagate 记录同时保存旧两界、旧交集、新 w 投影、风险差、新逆斜率界、支配及严格标志。所谓 old 字段是同一次输入上的旧公式；不是声称已读取或复核未来 V2 实际结果。当前两层 DAG 的下层 terminal/STOP 不调用 propagate；其源及输入均未改。

CONFIG 仅更换数学源 pin 与全新输出目录。LOCAL_INVOCATION 仅更换 V3 的 source/config/output 路径和 CONFIG pin。六件父 inputs、完整500件原归档清单、whole pin、固定 profile、原 δ=1/32、所有政策/样本/critic/支持、旧 C9/C10 exact joins 均保持原值。没有引入 V2 的新数值输出作为推论输入。

## 数学与菜单

完整独立证明见 NORMALIZED_PROJECTION_ZH.md，同行纸面短证明见 peer/NORMALIZED_WEIGHT_LEMMA_ZH.md。精确投影针对归一化权重松弛多面体；不能称真实 NDU 可达权重完全识别。

固定菜单仍为两个 seed × 两个 n 的四批，全部六状态/三个动作/两个原 critic，以及每批两个 root。程序不重新选择 policy、拟合 critic、抽样、调用真 backup 或 inverse。真值保存审核仍只在四个新 BOUND 和 ALL_NEW_BOUNDS_FROZEN 完整保存后进行，历史已观察范围如实保留。所有负数、不确定性及 BoundInconsistency 原样保留。

归一化松弛在同一 E₀ 内逐点成立，不增加浓度事件或更改 δ。它保证在相同参数输入下不宽于旧传播，不保证实际八根都变正或每根都严格改善。adopt=false；实际采用成本仍未映射到本次效用目标。

## 工作和输出边界

原 Meter 保留 2,000,000 个 logical checkpoints/原索引及4096 retained-bit 硬帽；原45秒逻辑时限、55秒信号、60秒外层/CPU、512MiB、单文件4MiB及总输出16MiB均不变。每次完整计算新增一项 normalized_weight_projection，仍从同一 Meter 计量。若在这个 checkpoint 前出错，保留原 Meter 已记录的前缀，不声称覆盖失败前每个临时有理运算。

静态调用上界：每批两个 root 的值计算最多 `2 roots × 2 policies × 2 anchors = 8` 次 propagate；paired 两 root 每个至多 `2 anchors × 2 action corrections = 4` 次，共最多8次。四批最多64个新增 logical checkpoints。STOP/同动作/提前错误只会减少次数。该计量不是每个 Fraction/GCD 临时操作或 Python 指令，原范围不扩大。

每次新增八个 Fraction 值的记录（旧交集、w、风险差、归一化差各两个）及固定布尔/文本字段。已通过4096 retained-bit 门时，一个有理数字段的两十进制整数及固定JSON结构小于2560B；每次新增审计记录保守小于24KiB，完整四批至多增加1.5MiB。这里没有据此承诺旧输出加新记录一定不触原单件/总帽：实际超限仍失败并保已有前缀，不提高预算、不拆分绕限。

## 失败与资格

V2 原独立后核和首因保留机制逐字继承。BoundInconsistency 可使 workflow complete=true 但 bound_rows_complete=false 或根数量不足；必须继续分别报告。新的代数 ValueError、资源或 IO 错误停后继；严重 FS/内存失败与进程截断不保证最后 RESULT 必能保存。

本包仅做字节/JSON/AST和补丁静态核验；没有候选 import、mock、propagate 调用、数值再分析、模型、H或普通 ref。Root 完成 V2 后再审本包并决定新入口；作者不派发。
