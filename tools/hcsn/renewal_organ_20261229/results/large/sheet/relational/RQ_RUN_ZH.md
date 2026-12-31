# WikiSQL 子体复算

在本目录的副本中操作。保存生成权重和脚本的原字节。CPU、单线程，关闭 GPU。需要 Python 3.14、NumPy 2.3.5、带 deserialize 的 sqlite3、Babel、上游 Hepta 的 HIA 编译依赖和 x86_64 Linux。这里用 [Hepta 固定提交](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8)。旧解释器所需的 32 个 Python 文件与 ../compiler.json 指向的旧提交逐个相同。少量检出时依 [ABI 说明](../../../clock/direct24/NATIVE_ZH.md) 补齐文档数据。

需要本研究分支已发布的上级 sheet 目录、results/clock 下的 clock_draw.py 与 clock_fast.py、results/clock/direct24 下的源码和 terminal24.hepta。按 [原 24 维复现说明](../../../clock/direct24/DIRECT24_PLAN_ZH.md) 先将 r2_model.py 和 r2_tasks.py 放到 direct24 副本中。另取 [固定上游](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/hcsn) 的 tools 作 HCSN 模块检出根，包括 evidence_fast.npz 和 evidence_slow.npz。依赖具体 SHA256 见 [rq_lock.json](rq_lock.json)。当前目录下的 rq_child.json、rq_terminal.hepta、rq_lock.json 均已提供。欲重新生成，另用只含源码的空白副本运行 rq_main.py init，三个文件按独占创建，比较摘要。

准备独立私有数据目录 DATA，放置 [WikiSQL 原始归档](https://github.com/salesforce/WikiSQL/blob/cffb423077756d04c1bac5bcd45167c86903fbcb/data.tar.bz2)。由 rq_overlap.py 获取 WTQ CSV 生成私有内容索引。设置变量 TOOLS 与 HEPTA 分别指上游 tools 与 Hepta 根目录，OUT 为私有实验根目录，DIRECT 为准备好的 direct24 副本。以下为 Bash 命令。

~~~bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
PYTHONPATH=.. python3 -B rq_overlap.py "$DATA"
common=(--sheet .. --clock ../../../clock --tools "$TOOLS" --direct "$DIRECT" --deps "$HEPTA" --data "$DATA")
python3 -I -B rq_main.py probe "${common[@]}" --out "$OUT/probe"
python3 -I -B rq_main.py predict "${common[@]}" --split dev --out "$OUT/dev"
~~~

预测和探针均创建新目录。预测锁定后先对 rq_seal.json 的文件 SHA256 与相应封存记录核对。开发参考锁为 e48ed8f043d2e827334407529121dcfc8a5715b601756275b19932cfeb43ee5d。不同机器的 HIA 构建摘要有变化时，先逐项检查输入、代码、权重、执行轨迹和预测摘要。用实际核验后的预测封存摘要作为 PIN。

~~~bash
python3 -I -B rq_main.py judge "${common[@]}" --split dev --out "$OUT/dev" --pin "$PIN"
python3 -I -B rq_main.py alt "${common[@]}" --split dev --out "$OUT/dev" --pin "$PIN"
~~~

正式复测将 dev 分区与对应输出目录改成 test，仍分开运行预测、校验封存和核分。两份核分结果 rq_result.json 和 rq_secondary.json 按分区、臂和副核文件中 fields 顺序逐格比较。每次执行使用新目录。不得把 private_predictions.json、私有内容索引或原始数据推送。发布版将输出目录中的汇总文件分别加 dev 或 test 前缀区分。

## 开发记录

[已有工作簿诊断](rq_office_audit.json) 只在原 302 个开发文件读取 XML、缓存静态值和公式族。203 个可读单元格题中 196 个目标全为公式。88 个表格题中，63 个需要重写值，19 个可表示成保持原顺序的整行子序列，其余有缺失值或布局问题。这是更换到可编译语义检验的动因。脚本 [rq_office_audit.py](rq_office_audit.py) 中的公式只按字符串分类。没有运行工作簿公式。

WikiSQL 开发时先用全 dev 检查类型、表头与值出现比例、作者数据库模式和标签结构。开发标签可见，后续对照不算外测。此前试验含单 V9 矩阵、不同复位或静音、值短语长度、词法列表、各聚合和条件命中、表值匹配、只看执行得到的误判。发现在实数列也有文本，最终通过原始 SQLite 查询核验。一次直接读出赋权调试发现数值掩码忽略正负零的字节差，改以 F32 的 32 位存储比较，随后重开与撤回复核均通过。初版权重包与主机临时路径均不影响最终锁。

严格 dev 有 6,882 题，2,043 个内容组。1,539 题因与旧表近似而排除。主臂 5,133 题符合查询与执行双重条件，另有 448 题返回值相同但查询结构不同。有限反事实中 351 题得到了明确冲突，97 题仍未判定。时钟相对 erase 修复 850、损失 117，相对完整状态机修复 6、损失 0。EWMA 和仅保留最后脉冲的 expiry 在全部 8,421 题与主臂输出完全相同。合成多脉冲上的差异不足以证明自然任务中的独有优势。strict 门在严格 dev 接受 1,336 题，1,319 题联合正确，仍有 17 次错误。本预案的门及阈值均在这些结果可见后选择。

[rq_probe.json](rq_probe.json) 有 1,024 种地址及使能组合、非法查询和字面量绑定、四道自造题、原始 ObservationBank 与原生 HIA 对照、脉冲控制。完整 dev 输入与预测摘要见 [rq_dev_seal.json](rq_dev_seal.json)，主核 [rq_dev_result.json](rq_dev_result.json) 与 [副核](rq_dev_secondary.json) 两分母、13 臂、7 项合计 182 格一致。主程序预测含输入检查和编译用 CPU 约 8.11 秒。前缀缓存影响执行量。未据此比较其他 CPU、模型或编译器的速度。