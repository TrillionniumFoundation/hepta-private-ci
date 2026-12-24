# 续研复核

[父代与改进器的交叉交换](DISCOVERY_ZH.md)固定 2,400 个终评输入。第三代改进器相对第一份程序 1 胜 5 平 2 负。即使回看终评后任选 128 种学习器的概率混合，也只有一份来源可以同时超过两种底座的强对照。

[学习阶段的中断恢复](ITERATION_ZH.md)在 13 个阶段逐一换进程。首代采用、次代保留，7,104 个下一任务输入与原执行一致。

[更新后的全树统计和四条分支进展](TIP_2045_ZH.md)复核 20 份上游结果，更新分组训练、标量成本、控制与验证的结论。

[对象与分批方式](OBJECT_ZH.md)核对 22 次固定提案，同条消息完整同序 18 次。跨消息另两次才查齐，另外两次共缺七个对象。

[第 43 个 HIA 核与历史列表的失效](HISTORY_ZH.md)把 10 次命中提高至 18 次，另有一次误报。在 2,530 次第三来源决策中误提三次。

[第 42 个 HIA 核与可见历史](REPEAT_ZH.md)在已固定的 10 次提议中，学习器命中 5 次，历史长度对照命中 10 次。其余 214 个真实多调用仍未覆盖。

[第 41 个 HIA 核和多任务校准](INTENT_ZH.md)的完整历史主方案未通过。最近请求对照提出 10 次，完整命中 4 次，另外 6 次数量不对。

[第 39 个核与余额保护](PREFIX_ZH.md)及[第 40 个核与多调用](MULTICALL_ZH.md)均提供独立重算命令。扩展复核还需 SciPy。

[第 38 个 HIA 核与跨站计数](COHORT_ZH.md)完成四个新目标的独立复算。相对本站外推合计少读 137 次，四个任务都没有通过迁移条件。

[第 37 个 HIA 核与实测检索](CROSSING_ZH.md)在 PM10 上使 12 站预测损失下降，4 站读取减少，合计少读 64 次，未过九站门槛。

[冻结动作的成本](ROUTE_ZH.md)实测跳过 119,150 次方向计算，动作相同。带实际读取时仍未通过比两条静态基线更快的条件。

[十二站时间迁移](DIRECTION_ZH.md)中，方向信息改善了十二站的概率预测。只有八站实际减少逻辑读取，低于九站门槛。即使事先知道答案，现有收缩公式逐叶独立调参仍最多通过八站。

[实际分区读取](LOOKUP_ZH.md)中，在线更新相对冻结基线节省 8 次读取，仍比只读最新记忆多 9 次。两次没有结果的查询保留未决。

[最新分支与七类进展](TIP_UPDATE_ZH.md) · [96 维控制的数值边界](E96_ZH.md) · [时间尺度与反馈延迟](SCALE_ZH.md)

**跨任务结果。** [两代迁移](TRANSFER112_ZH.md)完成 112 次选择，全部保持原参数。96 个实际产生的更新在后续 350 个窗口均比各自父版本差。[分化试验](NICHE_ZH.md)和[首尔迁移](SEOUL_ZH.md)显示，48 份计数不足以保留关键条件。把 96 份计数压到 384 字节后可以逐次精确复现完整分组。[复核方法](TRANSFER_REPRODUCE.md)单列。

**从选择到恢复。** [实际选择器](FORECAST_ZH.md)在同一读集上因原问题的反馈改变了下次准备的动作。[独立进程恢复](FORECAST_COLD_ZH.md)进一步核对了含待定问题的完整状态和五次持久确认。

[新地点预设比较](ENERGY_ZH.md)中，趋势回归从验证第一降至未来 0.20398，输给频率 0.18520。折扣权重为 0.17912。[四个新 HIA 核](DECAY_ZH.md)用 72 字节数值状态复现了 392 次决策。[原件与重建](ENERGY_REPRODUCE.md)单列。

[按分钟计费的观测与记忆](ROOM_ZH.md)在未来测试段暴露了支持不足。两步规则能利用记忆，但在主要价格下输给固定首步购买。

[跨进程 CJ04 结算与截断](PROCESS_ZH.md)使用 13 个独立进程验证两笔逆序结算和一次缺失返回。两笔更新停在候选状态。

以下均使用本目录中的源码。工具链、UCI 手写字和原 Rust 依赖见[第一份说明](REPRODUCE.md)。本轮标量原生库总数为 36，分别为原 12 个、逐次判定 2 个、付费规划 1 个、延迟混合 2 个、集合合并 1 个、条件预测 1 个、压缩计数 1 个、两步观测 2 个、精确折叠 2 个、线性读出 2 个、折扣加权 4 个、条件预测和分化 2 个、分配 1 个、压缩计数读写 1 个及变化方向和收缩 2 个。另有历史 ABI 端口和外部保留的缓冲区 ELF，不计入本次编译数。

## 不依赖外部语料的复核

在研究目录执行，`HEPTA` 指向已固定的独立编译器检出。`T` 为新临时目录。下列程序不会调度云作业或发出产品请求。

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
R=$PWD
T=$(mktemp -d)
python3 -B extended_check.py "$HEPTA"
```

[扩展复核](extended_check.py) 在全新目录中构建十五组动态库，逐项比较构建输出、HIA 整数计算、有限期决策、延迟混合、合并和随机重排的精确期望。另行用 NumPy 重新计算逐次判定，并与 CPU、T4 记录扣除设备、版本和用时后对比。对真实历史只核对已发布记录的数值和关系。没有在此步骤中重新执行 Rust 服务、设备程序或历史损失调用。

## 公开语料回放

1. `MNIST` 指向 [Keras 原始 mnist.npz](https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz)。
2. `FASHION` 是 [Fashion-MNIST](https://github.com/zalandoresearch/fashion-mnist/tree/master/data/fashion) 的四个 IDX 压缩包所在目录。
3. `KM` 是 [固定 CSV 转换](https://huggingface.co/datasets/vincent-espitalier/K-MNIST-CSV/tree/95b3281e674ab9aedd932eae0003155f3f4969fc) 的 `kmnist_train.csv` 和 `kmnist_test.csv` 所在目录。
4. `PEN` 是 [UCI 笔迹数据](https://archive.ics.uci.edu/ml/machine-learning-databases/pendigits/) 的 `pendigits.tra` 与 `pendigits.tes` 所在目录。
5. `HAR` 指向 [UCI HAR 原始内层 ZIP](https://archive.ics.uci.edu/ml/machine-learning-databases/00240/UCI%20HAR%20Dataset.zip)，60,999,314 字节，非重新封装的外层 ZIP。

```sh
python3 -B build_hia.py "$HEPTA" "$T/libs" > "$T/hia.json"
for group in evidence fund trace merge branch leaf
do
    python3 -B build_more.py "$group" "$HEPTA" "$T/$group" > "$T/$group.json"
    cp "$T/$group/"*.so "$T/libs/"
done
python3 -B corpus_check.py "$T/libs" "$MNIST" "$FASHION" "$KM" "$PEN" "$HAR"
```

[语料复核](corpus_check.py) 在新的临时目录内分别启动拟合、预测、重启、评分等进程。核验 13 份 JSON 和一个无损解压的统计数组。仅忽略开发时长 `timing_ns` 与分组试验时长 `observed_ns`。程序保留原选择文件的摘要用于终评输入，另行核对不含可变耗时的选择内容。重复运行不增加独立证据。仓库仅提供来源、程序、摘要和统计量，不复制公开数据集。

## 数值实验与设备记录

```sh
python3 -B native_evidence.py "$T/libs" > "$T/native_evidence.json"
python3 -B funding.py "$T/libs" "$T/fund_gpu.py" > "$T/funding.json"
python3 -B fund_check.py > "$T/fund_verification.json"
python3 -B cross_diagnostic.py pack "$T/cross_gpu.py" > "$T/reference.json"
python3 -B cross_diagnostic.py check cross_t4.json > "$T/cross_diagnostic.json"
python3 -B trace_native.py "$T/libs" > "$T/trace_checks.json"
python3 -B partition_native.py "$T/libs" > "$T/merge_checks.json"
(cd "$T" && python3 -B "$R/evidence.py" --numpy-reference)
```

前三个单独的 T4 入口为 [evidence.py](evidence.py)、打包生成的 `fund_gpu.py` 和 `cross_gpu.py`。每个入口在空目录写入自己的 `result.json`。远端已回收的产物分别为 [evidence_t4.json](evidence_t4.json)、[fund_t4.json](fund_t4.json) 和 [cross_t4.json](cross_t4.json)。当前提交包含模拟所需的生成代码与数值检查，不需要调度新的设备来核对现有报告。T4 抽样结果依赖随机数实现，其他设备或库版本不保证逐次相同。

## 模拟助手和稀疏条件树

[动作预测](ACTION_ZH.md)给出三个公开档案、投影实现与按任务更新的方法。[分支模型](BRANCH_ZH.md)给出第四个成功的 T4 入口、一次输入分支失败的说明、完整 CPU 复核与原数据回放。[压缩状态](LEAF_ZH.md)给出逐任务恢复和未来分化试验。上述三项的整数统计、两个新增 HIA 核、3,072 种任务到达顺序的重新学习及其 CPU/T4 对账已纳入 `extended_check.py`。原始轨迹预处理需另按动作预测说明执行。不要把同一份读过的公开档案重复计算为新的终评数据。

## 工程与清点

- [学习协调器](OBSERVED_ZH.md) 复核需要实际包、Cargo 缓存、训练集、内核库和新目录。
- [单次损失](QUARTER_ZH.md) 的原始保留材料不能由公开摘要还原。只复核既有结果，不重复原调用。另有[新版接口的只读复核](PREFIX_HISTORY_ZH.md)，固定在相应候选提交。
- [原成本前缀](v4/PREFIX_ZH.md)、[阶段复用](v4/PHASE_ZH.md) 和 [S1 V2 宿主接线](v4/WIRING_ZH.md) 分开执行，避免混用两套增量实现。
- [第二次清点](refresh_inventory.py) 从首份压缩清单及 [19 条增删记录](refs_delta.json) 还原 5,903 个分支的固定快照。在有全部相应 Git 对象的仓库中运行 `python3 -B "$R/refresh_inventory.py" --sources`。只验证树可省去 `--sources`。脚本禁止隐式抓取缺失对象。

## UCI 357 分步复核

`OCC` 指向 [UCI 原始压缩包](https://archive.ics.uci.edu/static/public/357/occupancy+detection.zip)，SHA-256 为 `4ae3f46aa98eedff564a9f6924d1635173e2fd2c816004342a9be93076d3a81a`。数据来源与设计见[两步观测](ROOM_ZH.md)。以下从干净的临时目录重建。CPU 检查只忽略重采样报告中的设备、库版本和计时。`room_check.py` 从公开训练块还原联合计数并重算原生模型，无须下载测试标签。

```sh
python3 -B build_more.py room "$HEPTA" "$T/room" > "$T/room.json"
python3 -B room_fit.py "$OCC" "$T/room" | cmp - room_policy.json
python3 -B room_pack.py "$OCC" | cmp - room_blocks.json
python3 -B room_pack.py room_gpu.py room_blocks.json > "$T/public-training.py"
sha256sum "$T/public-training.py"
python3 -B room_check.py "$T/room" all
python3 -B room_data.py "$OCC" "$T/features"
python3 -B room_forecast.py "$T/features" "$T/forecasts" | cmp - room_frozen.json
python3 -B room_vote.py "$T/features" "$T/votes" | cmp - room_vote_frozen.json
python3 -B room_vote_score.py "$OCC" "$T/forecasts" "$T/votes" | cmp - room_score.json
python3 -B room_diagnostic.py "$OCC" "$T/forecasts" | cmp - room_diagnostic.json
```

`public-training.py` 是 GPU 入口，包含公开训练块计数。这里仅重建脚本和比较已收回结果，不重新申请实例。原生库需要与已发布的工具链及二进制摘要匹配。

另一地点与两代真实 Reader 的独立重建见 [UCI 864 复现说明](SITE_REPRODUCE.md)。
