# 有限计数耦合控制：v3 修复、原始执行与再现

本轮 v3 在明确标识的本地 CPU 上一次完成 **3216/3216 项检查、12 个案例和 27 个预定拒绝**。它修复历史计数费用中先做 binary64 乘法导致的确定性相消；原 11 案、独立参考源码及既有误差门保持，另加一个冻结反例。v2 的 **3002/3002、11 案**原始结果和旧源码另行完整保留，没有用新源码改写旧运行。

本目录交付有限联合计数表的耦合控制、精确费用准备、相关证明和原始证据。受控转移核部分仍是独立静态数学审阅。tree 候选和节点参数编辑证明未纳入本次发布。

## 1. 活动源码及精确依赖

活动文件均位于上一级 R19 目录：`count_potential.py`、`coupled_entropy_control.py`、`qualify_coupled_control.py`。它们复用既有 `entropy_control.py` 与 `transient_reference.py`，没有新增第二套活动核心。历史归档中的冻结副本用于原运行再现。

| 角色 | SHA256 |
| --- | --- |
| 精确费用准备 | `57887b5d5ddcb8d1883021ad6c45e7f41c926f52314c6f4b2156a6acd7bb9e66` |
| 耦合候选 v3 | `a3bf6590288fe73051e5eb2ea03a4d4818feaa77cb31f9540b3bbaad84973578` |
| 资格驱动 v3 | `27587fc3615971cb907f914d7789b5018aea72befedc95ce37f81c046d164a7a` |
| 独立参考，v2/v3 原字节相同 | `016a392d882af4852db723a5f8d1a903ddf84dc2c702ee26f4aede646eedca32` |
| 复用 entropy 控制核 | `a3d967fb331c975a9a8f38d8eec6db12da9c5839d4410bcdcd2f88484c8e3594` |
| 复用 R19 核 | `06c42cb344ffdb3e682c413ce5abf0943c6682006170e14b42abdbe3fe4a3363` |

v3 原始输入 manifest 为 `937e4caacbdf34c189242b8a976ad7753a2cadd5c9ed6bc67f92df6076e905d9`，原资格协议为 `ccf0ce905ee319fb8fd3322de3c1cb83ca40c52a155ec1088c01f95b11b46a62`。公开归档保留 11 个输入的全部原字节，共 101,030 字节；本包没有制作替代原协议身份的脱敏再现版本。

## 2. 修复的问题与新增证据

取 `J=9007199254740991`、已有计数 `(0,63)`、`κ0=-567453553048682432`。这些输入可精确表示，但真实 `63J=567453553048682433`，因此有效费用 `κ0+63J=1`。旧实现先将乘积舍入，随后相加会得到 0；对完整未来计数界 `(1,0)`，它会把真实费用 `[0,1]` 变成 `[0,0]`。`history/static_counterexample/` 保留原静态输入、说明和来源回执；该静态发现没有执行模型。

新 `CountPotential` 先将接口接受的 binary64 参数转换为精确有理数，计算历史移动费用、完整增量、温度比与范围；在浮点内核边界才舍入。baseline/objective 也使用一致的精确增量准备，避免最后把大历史项分别乘均值再相消。非零精确量转成 0 或无穷时拒绝。概率、物理导数、指数及最终反馈仍是浮点近似，这个修复没有将整个模型变成精确实数算法。

第 12 案使用相同的精确费用反例和另行冻结的非退化物理参数，不能称为原 `STATIC_CASE.json` 的逐字重跑。实际结果保留费用 `[0,1]`、已有计数 `[0,63]`，并得到 `Ψ=0.5363509776163313`、`V=0.7479665232195035`、主动反馈 `1.3050099002926112`；年龄细胞当前 `u=Z=0`。资格同时检查独立闭式 `Ψ=1-p+p/e`、baseline、均值、历史费用梯度，以及 `J` 梯度为 `κ0` 梯度的 63 倍。

## 3. 原始执行与误差范围

请求 `hcsn-f7fe-coupled-control-local-v3-exact-cost` 的 provider 为 `local_workspace_cpu`。科学墙钟 `7.465970172001107` 秒、CPU `8.993190473` 秒，外部进程墙钟 `7.773096939999959` 秒；退出码 0、未超时、进程已回收，全部冻结输入未变。540 秒为执行上限。环境、启动与回收原件见 `local_validation_v3/`。

调用日志有 51 次 entered：12 次独立参考、12 次候选、27 次预定拒绝；24 次正常返回、27 次预定异常，无意外失败。成功候选内部控制入口共 86 次，包含拒绝入口的总实测为 99 次。底层 CDF、存活、密度和导数入口总计为 101、101、62、66 次；这些计数不是完整进程成本或有理数位运算成本。

普通字段最大 scaled error 为 `8.996999188648308e-14`，来自稀有存活案例的 `V_xx`，通过原固定 `2e-10` 门。线性 PDE/HJB 残差按各自完整方程项尺度单独检查。指定稀有非零字段还使用 `1e-8` relative 加 `1e-110` 门；稀有价值/熵字段保留固定绝对门，全部原检查在 RESULT 和 CHECKS 中可审计。

稀有联合表原始 `Q00=1.000000000000006` 和对应总质量误差 `5.995204332975845e-15` 原样保留，未裁剪或重新归一化。该量说明浮点结果的实际误差；通过固定面板不能解释为概率在全部输入上精确归一化。

实现准入上限为 4 个细胞、单细胞完整事件界 8、完整联合格 4096 行；这次成功案例实际最多 **3 个细胞、事件界 3、12 行完整联合表**。源码拒绝规则和这次有限面板不构成对所有上限组合或全部可表示输入的统一误差保证。精确费用辅助层按已验证候选入口的有界输入使用，没有给任意外部 Fraction 调用增加无条件资源合同。

## 4. 完整原件归档与再现

`local_validation_v3/science_bundle.tar.gz` 含 **69 个成员**：11 个原冻结输入、54 个原科学文件、4 个原运行记录。SHA256 为 `4a582d02ec53a9b5f868bd905635a7c0a34aa43adf981cd33e783b091d5c4563`。`history/local_validation_v2/science_bundle.tar.gz` 含原 v2 的 10 个输入、50 个科学文件和 4 个记录，共 64 个成员，SHA256 为 `fbfe4f99163c45d4d95d026581d6351d3822509b734239da74923b79a190c329`。两个归档各自的 manifest 逐成员记录大小与 SHA256。

完整 506 行 `CASES.json` 在 v3 原运行归档及独立准备历史中保持原字节。为逐批审阅，公开另外列出原字节的 469 行 `case_review/BASE_CASES_11.json` 与原科学记录的 37 行 `HISTORY_CANCELLATION_CASE.json`；两者合起来对应原 12 案的 JSON 值。没有压缩、改写或替换原运行的 CASES 文件。其他展开文件是原科学输出的逐字副本；全量 CHECKS、全部案例和失败前缀记录仍在归档中。

以下命令从仓库根目录提取原 v3 输入并生成一份新的运行记录；本次发布整理没有执行这些命令。需要 Python、NumPy、SciPy、mpmath，原版本以 `ENVIRONMENT.json` 为准。

```sh
set -eu
task_archive=tools/hcsn/stateful_linear_operator_20261231_r19/coupled_control_20270101/local_validation_v3/science_bundle.tar.gz
printf '%s  %s\n' 4a582d02ec53a9b5f868bd905635a7c0a34aa43adf981cd33e783b091d5c4563 "$task_archive" | sha256sum -c -
task_replay_dir=$(mktemp -d -t hcsn-coupled-v3-replay-XXXXXXXX)
tar -xzf "$task_archive" -C "$task_replay_dir"
cd "$task_replay_dir/original_frozen_input"
timeout 540s python3 -B qualify_coupled_control.py --manifest INPUT_MANIFEST.json --output-dir replay_scientific_result
```

输出目录必须不存在。失败保留原始前缀与异常，没有自动科学重试或事后放宽门限。重放结果属于新运行，不替代本次原始 RESULT：`ca24bc08d9d69d99034685edcb51328a80116d23d0313fee037803d95a82b108`。

## 5. 数学、历史与尚缺的能力证据

`COUPLED_CELL_COUNT_CONTROL_ZH.md` 构造已知独立被动物理、正不应期、有限计数势、共同温度与匹配活动漂移控制下的耦合 FBSDE 子族。反馈依赖完整联合状态与已有计数；年龄细胞自身的 Brownian 控制为零，并不使其他活动细胞的控制同时为零。直接完整联合求和仍随耦合规模增长。

`CONTROLLED_TRANSITION_KERNEL_ZH.md` 及其独立审阅证明固定绝对终点下的解析倾斜核、混合测度原子、质量与组合恒等式。它们没有完成受控连续转移的数值积分、Chapman–Kolmogorov 数值资格或抽样器实现；当前联合计数表通过不能替代这些证据。每次顺延终点、清零历史计数或把当前反馈固定成常漂移都会改变问题。

`history/review_history_and_cloud_v1.tar.gz` 的 57 个成员保留原 11 案、扩展 12 案、冻结审阅、理论快照、静态反例和从未派发的云端 v1 输入。两个 tree 源快照因本次范围限制没有收入公开包，确切排除项列在 `history/SCOPE.json`；原数学及审阅中保留的 tree 讨论不构成本包的 tree 实现或执行声明。新节点编辑证明也未纳入。

原 entropy 云端预检恢复仍未确认可运行状态，coupled 云端 plan、execute、science 均为 0，原请求没有自动恢复。本地 v2/v3 的实际科学结果分别保留，不把它们标记为云端执行。这里没有 owner 接纳、原生 HIA 后端、真实任务成功、未知模型辨识或 HCSN 全方位能力提升的实验结论。
