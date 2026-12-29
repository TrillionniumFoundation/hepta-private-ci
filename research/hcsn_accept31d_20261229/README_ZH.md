# U31D 三档语音原型表的受控提案、局部性与撤销

**450 项 Rust 测试通过，原 447 项全部保留。** 每档通过同一个带角色封印的入口，独立改写一行真实语音读出参数，并用真实 Perception Cell 文件 owner 回放原表、隔离候选和撤销后三个状态。三档各有 1,440 个目标距离改变，受保护的 56,160 个非目标距离逐项相等。撤销后参数字节、全部距离、驱动、Q30 状态和决策都与原表一致。三档最终决策均未改变。

| 模型 | 目标行改变的 i64 数 | 改变的最近原型 | 改变的最近类别 | 改变的驱动量 | 改变的 Q30 状态字 | 改变的 Cell 决策 | 末步决策改变 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.1B | 256 | 1 | 0 | 212 | 2,832 | 1 | 0 |
| 0.5B | 256 | 1 | 0 | 212 | 2,840 | 1 | 0 |
| 1B | 256 | 1 | 0 | 211 | 2,832 | 0 | 0 |

原型表的局部改动会改变其他类的相对边际，因为各类都要和对手最小距离比较。距离局部性不能保证所有中间决策不变。没有读取测试标签、评价准确率或采纳候选。三档共享一组无标签查询，不能视为三份独立任务。结果验证编辑和物理读出接口，无法证明全模型训练、跨任务增益或持续自我改进。

## 来源与编辑

1. 复用 [00b461e6 的物理语音读出](../hcsn_typed_perception_20261229/README_ZH.md) 及既有三档隐藏张量。核对每份完整隐藏张量、原型表、模型流标识和无标签投影的 SHA-256。沿用 [front.py](../../tools/hcsn/spoken_digits_20261229/front.py) 的投影和 [native.py](../../tools/hcsn/spoken_digits_20261229/native.py) 的支持槽顺序。按固定结构仅提取 240 条支持记录，重复支持记录填足既有投影器要求的批大小。没有打开带标签的索引、音频、预测文件或逐项评分结果。
2. 由 240 份支持投影重新求和，逐位复原 40 行父表。每行有 256 个小端 i64，代表 6 份平移 Q20 特征的和。完整表为 81,920 字节。固定选择第 0 行，移除该行第 1 个支持槽，保留 5 份。Python 计算 `((sum − x) × 6 + 2) // 5`。Rust 独立按商和余数计算最近整数，余数大于等于 3 时向上取整。分母为 5，没有平局。先固定改动再载入无标签查询。
3. 父表、候选、恢复表都用 HIA 原生距离例程重算，再与 NumPy 独立比较。每档 360 条查询各四个前缀，合计 518,400 次 HIA 距离调用。父表末步的全部距离摘要还须符合先前的独立封存值。受限的原生程序与执行信息见 [PREPARE.json](PREPARE.json)。
4. Rust 复用前序语音实验的整数距离、11 路边际和真实 NeuronInferenceControlPort。三个状态各自走 prepare、infer、decide、commit。每条查询第 2、4 步后关闭并重开文件，核对快照、日志和见证。每档原表的 1,440 个决策摘要与前序发布值相同。三档三个状态的主对照共 12,960 个事件、6,480 次重开。逐状态完整距离摘要与独立 HIA 对照一致。另有提案准备步骤，未计入主对照事件数。
5. 在隔离文件仅覆盖第 0 行 2,048 字节后回读。撤销采用保存的原行精确覆盖，不能从舍入后的候选单独推出原值。全程未写入原始父表。候选影子评估保留相同的测试代次与校准参数，用新表重算配置身份，在独立的 InferenceOnly 日志上运行。它没有把新代次注册到线上 owner。

## 准入与调用证据

在 [U31C](../hcsn_accept31c_20261229/README_ZH.md) 的 Ticket::bind、propose_bound 和私有工作端口中增加一个固定语音操作。原来的一字 Q30 编辑和旧通用入口测试继续执行。原语音宿主的 InferenceOnly 模式保持拒绝。正例另建 Perception/Representation、BatchCandidate、DENY_ALL 的离线角色。所有者在提案前用另一行支持原型均值提交预备步骤，与待删除的支持向量分离。

语音操作只允许已锁定的模型流和原型表组合、批提案模式、指定角色、特征格式、校准包长度和单行掩码。读入后再校验六份支持之和等于父表原行、包摘要和取值域。工作进程只接收二进制，回包携带请求摘要、候选摘要及子进程资源计数。Rust 逐字节比较完整独立候选表。库返回独立制品，不持有安装权限。

| 新增语音调用 | 次数 | 编辑端加载父表与支持包 | 外部编辑进程 | 返回候选 |
| --- | ---: | ---: | ---: | ---: |
| 仅推理、模式不符、所有者错配、掩码错误、请求错传、过期 | 18 | 0 | 0 | 0 |
| 外部父表或支持内容错误 | 6 | 6 | 0 | 0 |
| 实际费用超过预算 | 3 | 3 | 3 | 0 |
| 合规正例 | 3 | 3 | 3 | 3 |

读取计数针对编辑入口的成对加载。原始文件的独立完整性核对和预备推理已先读取原表。费用超限在返回后拒绝，不能强制中止超时进程。授权主体取自测试夹具。旧通用 API 的未绑定路径和库外直接调用仍不受本入口约束。

[CALLS.csv](CALLS.csv) 包含原 U31C 的 103 行、新增 30 行 SPKCALL 和 3 行 SPKROW 汇总。SPKCALL 各数值列依次为学习器、夹具成对读取、端口加载、外部进程和独立候选。SPKROW 字段定义见 [verify.py](../../tools/hcsn/accept31d_20261229/verify.py) 的 COLUMNS。核验器比较完整测试名、原有调用轨迹和 HIA 对照，并拒绝 12 种损坏记录。输出只含整体摘要、标量计数和程序，不含音频、原型、支持样本特征、逐项预测或宿主目录。

## 离线复现

需要前序的 U31C 三包工作区、三档私有隐藏张量和投影文件、历史 HIA 工具链、NumPy 2.3.5、Linux 系统 Python 3、Rust 1.96.0 与已缓存的离线依赖。从仓库根执行，使用绝对路径，私有输出目录和构建目录必须分开且预先不存在。私有输出不可上传。仅重核已发布数字可运行前两条核验命令。

```sh
set -eu
T="$PWD/tools/hcsn/accept31d_20261229"
D="$PWD/research/hcsn_accept31d_20261229"
B="$PWD/research/hcsn_accept31c_20261229/TEST.log"
sha256sum -c "$D/SHA256SUMS"
python3 -IBS "$T/verify.py" "$B" "$D/TEST.log" "$D/CALLS.csv" "$D/PREPARE.json" | cmp - "$D/CHECK.json"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
export PYTHONNOUSERSITE=1
PYTHONPATH="$PWD:$HIA" python3 -B -m tools.hcsn.accept31d_20261229.prepare "$DIGITS" "$PERCEPTION" "$PRIVATE" | cmp - "$D/PREPARE.json"
python3 -IBS "$T/stage_speech.py" "$U31C" "$U31D" "$D/SOURCE.json"
export HCSN_PRIVATE_SPOKEN="$PRIVATE" RUSTUP_TOOLCHAIN=1.96.0 CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_NET_OFFLINE=true
export CARGO_TARGET_DIR="$U31D/target"
(
  cd "$U31D"
  cargo test --locked --offline -p codex-hepta-neuron -- --test-threads=1 >TEST.log 2>BUILD.raw
  grep -E '^(HCSN31C|SPKCALL|SPKROW),' BUILD.raw >CALLS.csv
)
python3 -IBS "$T/verify.py" "$B" "$U31D/TEST.log" "$U31D/CALLS.csv" "$D/PREPARE.json"
```

[运行收据](RUN.json) 记录单线程编译和测试共 92.249 秒，临时目标目录 131,103,671 字节，整个构建和测试子进程中的最高 RSS 为 631,516 KiB。前后分别核对 U31C 的 247 件和 U31D 的 250 件输入。时间与内存不能当作在线推理性能。
