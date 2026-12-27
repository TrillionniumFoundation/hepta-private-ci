# 原硬目标下界的一次双臂 development 训练

本包是新执行协议 `ndu.mm4.hard-lower.paired-once.v2` 的 **source-only** 交付。它接入已冻结且已完成一次固定纯 8 组资格的 lower terminal，不修改该终端、旧 MM4 算子、原收费或任何 N7 候选。作者只做源码、静态 AST/compile 和原字身份检查；没有导入或运行候选。

入口为 `source/run_pair.py`。根另行发布、源审并填写实际 `ROOT_RUN_BINDING.json` 后，才可在原 ROG Python/NumPy/native 环境唯一启动。模板中的空身份不是授权。`executor/prepare_install.py` 只负责 create-only 物化、完整回读和 AST/compile，不能启动科学。

## V2 最小修订

V1 MF `04e7f1cc3803d50583601f54fde976e9fa86ec6239989805c928ad658f13ed1b` 原件保留为 HOLD。V2 只修新目录与文件的同步/ACK链、固定历史 normal 的显式表示解析，并使用新的 profile/ROG root/key。全部旧 base/lower/目标/检查点原件不变。详见 `REVISION_V2_ZH.md` 与精确 `V1_TO_V2.patch`。

## 固定比较

两臂都重新读取同一原 58 数组检查点，选择 B2 shared **BEFORE**，并验证完整 11 块原词、旧 23 块及 kernel。原两行是 ordinal2/3、P18_08/P31_06，属于反复使用且已曝光的 development；不称 holdout，不读取七视频目标。

* Joint：原完整递归 C0 → action CE → context CE 目标，原 full reverse 同时保留 value 和 policy 路径；只更新新 11 块。
* Direct：独立恢复 BEFORE，固定 mask15；从自己的 forward 求自己的梯度，逐行先减各自 `static_total[15]` 再做 context CE。只更新真正消费的 8 个 generator 块，drive/critic 三块保持原词。不能导入 Joint 的 AFTER 参数或梯度。

两臂各自固定一次 `g/max(abs(g))`（零块取零）的原 block normalization，原 `step=1/16`，原 proposal 投影和 owner 构造。没有线搜索、额外 FD、第二候选、根据 AFTER 选择训练 mask 或改变价格。相同上限不是相同实际算力；完整离线工作量分别记录。

两臂分别执行真实 BEFORE/AFTER 硬生成、原 codec 序列化和原硬评分。Joint 共 384 个 payload，Direct 共 256 个，总计 640。负硬收益是有效结果；执行成功不代表下界升高、硬目标升高或采用新权重。

## 目标与证据顺序

每个新端点先保全其全部实际 192 或 128 个 payload，并由 typed 图与原字独立读回生成 ACK，才消费固定的历史 development target export。这里没有新的原 private descriptor/payload 读取，但每臂会真实完整读 3 个既有 target/terminal/reader 导出；这仍是有成本、已曝光的监督访问。不能把本轮输出说成未看目标的评估。

Joint 首次生成后构造新的 hard-lower 定义，在更新前保存完整导出。Joint 全部返回和归档通过单独 reader 后，Direct 才允许读取该定义；Direct 必须验证同目标、同源、同 BEFORE 输出与全部标签。定义导出不是 Joint AFTER 权重。

`HARD_BEFORE.json`、`HARD_AFTER.json`、`LOWER_BEFORE.json`、`LOWER_AFTER.json` 并列。AFTER 硬结果先保存，再做 AFTER lower 的 ordinary-branch/公共盒门，因此后续拒绝不能抹去已完成的硬输出观察。

## 已有实际与尚未完成

下界纯资格原 normal `1a2b9b2e7aa-49c7-1876`：33 请求、25 返回、8 预期拒绝；完整 103 成员归档 SHA256 `1f2d476947d86976cfc0362079a2914df60519b3029d1ae853d473a7e40b9d1c`。本包只逐字准入这份实际，不再运行纯资格。

这不补造本新 live outer 的实际：新资源完成、ordinary 分支、全图尺寸、固定偏好实际词一致、硬指标和负结果，均待根的唯一真实运行。原偏好头权重冻结不单独证明偏好固定；新 wrapper 比较 BEFORE/AFTER 实际 rho/kappa/A、条件权重、increments、current fee 词，不通过则拒绝固定效用比较。

完整边界见 `PROTOCOL_ZH.md`、`RETENTION_AND_FAILURES_ZH.md`、`RESOURCE_BOUNDS_ZH.md`。来源和未来实参在 `metadata/`、`provenance/`、`templates/`。原 source 和 prior actual 不覆盖。
