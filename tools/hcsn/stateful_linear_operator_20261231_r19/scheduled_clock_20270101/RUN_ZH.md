# 预定分段时钟：发布布局与固定资格复现

本目录对应请求 `hcsn-f7fe-scheduled-clock-colab-v2` 的一次真实 Colab CPU 资格。原始结果为 3300 / 3300 检查通过、25 / 25 案例完成，科学 wall time 13.996783704999984 秒；原请求已 `COLLECTED`，同一自有 runtime 与 kernel 已释放。当前事实以 `STATUS.json`、`colab_validation/RECEIPT.json` 和原始 `scientific_result/RESULT.json` 为准。

## 目录与唯一活动核心

上级的 `scheduled_clock.py` 与 `qualify_scheduled_clock.py` 保持实际运行的原字节。候选复用同目录已发布的 `transient_reference.py`，其 SHA-256 必须为 `06c42cb344ffdb3e682c413ce5abf0943c6682006170e14b42abdbe3fe4a3363`。没有新增另一份活动 R19 核心。

`reference/` 保存独立参考源码和原始合同；`contract_v2/` 保存冻结输入清单、25 案输入与资格协议。冻结清单中的路径相对原始 `frozen_input/` 执行目录，不能直接把重新组织的仓库路径当成原清单根目录。资格驱动通过清单装载源，给同一 R19 原件分别绑定候选与常数参考模块名称；不需要另复制活动核心来提供参考别名。

`colab_validation/science_bundle.tar.gz` 是收回的完整原件，包含 8 份冻结输入与 114 份科学文件，共 122 个成员。仓库另外展开 RESULT、环境、调用流水及若干机制/误差锚点，便于审查；未展开的逐案输出与 CHECKS 流水仍完整保存在原 archive 中。`execution_manifest.json` 给出每个成员的字节数与 SHA-256，`TRANSFER_VERIFICATION.json` 记录传输核验。

## 从原始 archive 复现

下列命令供独立复现使用；发布和整理过程没有再次执行科学面板。需要 Python、NumPy、SciPy。实际验收环境为 CPython 3.13.18、NumPy 2.4.6、SciPy 1.16.3，复现时应另记录实际环境。请在仓库根目录执行，输出目录必须全新。

```bash
set -eu
task_archive=tools/hcsn/stateful_linear_operator_20261231_r19/scheduled_clock_20270101/colab_validation/science_bundle.tar.gz
printf '%s  %s\n' 31e6a080098f4e14dd611e3568f511ae8a34f6d348bc978488d81955bc2968a3 "$task_archive" | sha256sum -c -
task_replay_dir=$(mktemp -d -t hcsn-scheduled-clock-v2-XXXXXXXX)
tar -xzf "$task_archive" -C "$task_replay_dir"
cd "$task_replay_dir/frozen_input"
timeout 540s python3 -B qualify_scheduled_clock.py --manifest INPUT_MANIFEST.json --output-dir replay_scientific_result
```

`RESULT.json` 通过才表示原冻结有限面板通过；失败应保留完整目录与异常，不得删除失败前缀、放宽误差门或自动数值重试。引用 archive 提供的冻结源与输入，避免将后来活动源码的结果冒认为这次运行。

## 范围与误差

本实现覆盖预先给定的分段时钟、确定物理 refractory 延迟、固定重置/漂移/扩散及点初态。原面板实际最大完整事件界为 3；实现允许上限 8 不代表已对 8 层作数值资格。

17 案常数时钟参考共享冻结 R19 底层算术，1 案为精确原子；7 案使用独立分段时钟参考，其中只有 3 案消耗正数量求积节点，其余 4 案退化为解析首达函数。32 次参考调用、25 次候选与 21 次预期拒绝均有逐调用记录。

原冻结比较门为 `abs(actual-reference)/(1+abs(reference)) <= 2e-8`。候选/参考最大 scaled 差异为 `3.841405531656452e-12`；48/96 阶参考差异最大为 `1.880051139530214e-8`，已占门槛约 94%，发生于 `three_event_piecewise` 的二阶矩。它是有限面板证据，不是严格向外误差界、全域相对精度保证、反馈控制资格或整体 HCSN 效果提升证明。

## 冻结历史、旧缺陷与时间字段

`preexecution_review/` 保留绝对起点 `2**53`、时长 3 在旧代码中舍入为 4 的静态反例与旧源 archive；相关修正在首次科学执行前完成。`independent_review_sources.tar.gz` 保存独立审阅见过的 14 份源/合同快照，成员身份由 `INDEPENDENT_REVIEW_SOURCE_MANIFEST.json` 逐一绑定。文件名 `saved_copy` 是此 archive 的成员路径。历史审阅文档的“零执行”描述指其审阅时点。

`history/frozen_run_v1.tar.gz` 完整保存 v1 的 8 文件冻结原件；v1 因 science 600/provider 660 超出适用公共档限制，保持零 plan、零 execute、零科学执行。`PREFLIGHT_RUNTIME_CAP_V1.json` 说明此阶段。v2 只调整时间/资源元数据，数学源码、案例、误差门和单 law 预算保持原字节。

v2 原 `INPUT_MANIFEST.json` 同时保留 `scientific_wall_limit_seconds=600` 与 `science_wall_limit_seconds=540`。该字段冲突未被改写；实际协议与 capsule 主进程等待都是 540 秒，provider timeout 是 600 秒。见 `colab_validation/RUNTIME_LIMIT_METADATA_NOTE.json`。不能宣称所有时间字段一致，也没有为此重复计算。

HeptaRuntime 负责调度、回收和释放；科学进程实际运行在 Colab CPU。公开回执省略账号、运行端点与私有主机路径。本任务的成功不改变此前 arbitrary-prior v3 请求的未知执行/释放状态。
