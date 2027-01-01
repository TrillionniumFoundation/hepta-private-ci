# 解析漂移熵控制：已执行范围与固定资格复现

本模块的正式结果来自 `hcsn-f7fe-entropy-control-local-v2`：本地工作区 CPU 上单次资格，34 / 34 案例和 3265 / 3265 检查通过，另含 24 个固定拒绝检查。提供者是 `local_workspace_cpu`；原 Colab v1 没有 plan、execute 或科学派发，仍明确暂停。实际状态以 `STATUS.json`、`local_validation/RECEIPT.json` 和原始 RESULT 为准。

## 模型及唯一活动源码

上级 `entropy_control.py` 提供 `evaluate_control(case, max_terms=64)`，上级 `qualify_entropy_control.py` 是本次原字节资格驱动；两者复用同目录已发布的 `transient_reference.py`，SHA-256 必须为 `06c42cb344ffdb3e682c413ce5abf0943c6682006170e14b42abdbe3fe4a3363`。没有新增第二份活动核心。独立 100 位参考保存在 `reference/independent_entropy_reference.py`。

当前控制子族固定正的扩散、reset、物理不应期与温度，允许活动漂移控制，费用为与扩散匹配的二次漂移能量，加上有符号逐事件费用与跨相位共同常数终值。完整状态保留活动位置或已有不应年龄。THEORY 给出有限计数和式、Gibbs 最优弱律、HJB 与所在路径律明确的耦合前后向方程；不应年龄阶段当前控制为零。

这是具有特定动作和费用匹配的解析子模型。任意费用、控制幅度限制、未知观测律、非一致相位终值、多 cell 交互、HIA 原生与外部实际应用没有自动继承此次资格。本次发布不包含另行准备、尚未测试的 coupled-cell 源码或合同。

## 完整原件及复现

`local_validation/science_bundle.tar.gz` 是单次执行后制作的字节保真归档，包含 9 份实际冻结输入、142 份全部科学输出和 4 份原始执行元数据/日志，共 155 个成员。它不是云提供者生成的 archive。`ARCHIVE_MANIFEST.json` 列出每个成员的字节数和 SHA-256；RESULT、环境、调用流水、输入身份及稀有尾/tiny 案的原件另行展开，其他逐案输出与 CHECKS 流水完整保存在 archive。

实际环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0。下列命令供独立复现，发布整理过程中没有调用模型。请从仓库根目录执行，输出目录必须全新。

```bash
set -eu
task_archive=tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control_20270101/local_validation/science_bundle.tar.gz
printf '%s  %s\n' 1384faa354948041c1dc462d4dbb81eb3896e3e0d380272521b332a8434e700d "$task_archive" | sha256sum -c -
task_replay_dir=$(mktemp -d -t hcsn-entropy-local-v2-XXXXXXXX)
tar -xzf "$task_archive" -C "$task_replay_dir"
cd "$task_replay_dir/frozen_input"
timeout 540s python3 -B qualify_entropy_control.py --manifest INPUT_MANIFEST.json --output-dir replay_scientific_result
```

冻结清单中的相对路径属于 archive 内的 `frozen_input/`；不能把整理后的仓库目录直接当成同一清单根目录。失败必须保留完整输出前缀和异常，不自动数值重试、不调整门限。协议中的冻结前零执行字段是当时状态，不能据此否认其后的正式 RESULT。

## 原门限及真实数值表现

原 32 案及其门限保留，另在首次科学执行前冻结两个稀有存活高费用案例。普通标量门为按指定尺度归一化的误差不超过 `2e-10`，PDE 残差使用方程各项绝对值和加一；tiny 熵/能量/差额另加 `1e-6` 相对误差与 `1e-30` floor。新增两案的正计数行、配分函数、活动导数和最优矩使用 `1e-8*abs(reference)+1e-110`，相关价值量另有绝对 `2e-10` 门及独立 Mills 界。实际最大完整事件界为 8；实现上限 64 不等于已资格 64 层。

RESULT 记录的最大普通 scaled 差异为 `1.1337464852955441e-13`，来自稀有尾中间计数案的 `V_xx`。稀有初始存活概率 `1.7781352944734e-42` 被保留；两案实际价值为 `96.1330086779236`。原始倾斜概率可出现 `1.0000000000000029` 这样的浮点质量残差，按既定门限检查并原样保存，没有截断或重新归一化。

tiny 正/负费用案的 baseline 与 value 在 binary64 下显示相同，但独立稳定散度仍保留约 `2.693e-21` 的正能量和差额；不以直接相减的零替换该原件。有限面板通过不等于特殊函数全参数误差界、全闭域经典光滑性或端到端 HCSN 能力提升证明。

## 审阅、旧缺陷和云阻断历史

主理论、独立数学审阅、静态源码审阅、survival 修复增量审阅及最终 34 案冻结审阅均保持原字节。`history/preexecution_and_cloud_v1_sources.tar.gz` 保存 54 份历史成员：原 32 案及合同、稀有尾增补、旧 CDF 相减缺陷源码、各次审阅源快照及未执行的 Colab v1 冻结输入。按 `history/ARCHIVE_MANIFEST.json` 的路径恢复即可核对历史 manifest；历史资料的零执行陈述对应其原始时点。

`reference/REFERENCE_MANIFEST.json` 来自原稀有尾增补目录，仍保留其原相对路径；完整原目录在历史 archive 中。当前实际冻结参考身份由 `contract_local_v2/INPUT_MANIFEST.json`、REFERENCE_PROTOCOL 与运行 INPUT_IDENTITIES 共同绑定，不能混用原 32 案和扩展 34 案同名文件。

云 v1 与本地 v2 只有 INPUT_MANIFEST 和 QUALIFICATION_PROTOCOL 的执行环境元数据不同；数学源、案例、独立参考、驱动和所有数值门限相同。本地实际科学耗时 `2.419993040000918` 秒，外层进程墙钟 `2.5867265920005593` 秒，进程已回收。

`cloud_v1_blocked/` 保留原请求/作业/封装源身份、三份通信错误回执和明确暂停状态，删除公开材料中的主机别名元数据。原远端预检的预定范围仅含上传、同请求 inspect 与只读容量 evaluate；目前只取得作业启动回执，上传及两项读取的结果仍未确认。没有提交云分配或科学派发。连接恢复后也不得自动启动旧云任务。此前 arbitrary-prior v3 的未知状态不因本地资格通过而改变。
