# HCSN 离线演示

只需 Python 与 NumPy，已在 Python 3.12 和 NumPy 2.3.5 上核验。全程 CPU。无需下载仓库、安装 Torch 或联网。程序输出研究建议，不调用工具、不修改模型文件，不具备生产发布资格。

## 启动

把 HCSN_Renewal_Weights_20261228.zip 解到当前目录下的 bundle，把 HCSN_Internal_Edits_20261228.zip 解到 supplement。检查 bundle/restore_weights.py 和 supplement/drive 是否存在。若已还原模型，跳过还原步骤。下面的命令从 hcsn.py 所在目录执行。

~~~bash
export OPENBLAS_NUM_THREADS=1
python -B bundle/restore_weights.py 0.1B --output models
python -B hcsn.py models supplement 0.1B
python -B hcsn.py models supplement 0.1B --text "bank account frozen" --text "lunch" --text "tire pressure" --text "flight status" --text "give a name"
~~~

其余两档可用同样命令。还原同名目录时程序会拒绝覆盖。三档完整还原请预留约 7 GB。改权按需在内存中展开，逐个张量读取，不必另存 1.60 GB 驱动矩阵。

~~~bash
python -B bundle/restore_weights.py 0.5B 1B --output models
python -B hcsn.py models supplement 0.5B
python -B hcsn.py models supplement 1B
~~~

| 规格 | F32 参数 | 层数与宽度 | 首层改权数 | 全层改权数 |
|---|---:|---|---:|---:|
| 0.1B | 100,824,092 | 24 × 1,024 | 1,048,576 | 25,165,824 |
| 0.5B | 503,687,196 | 30 × 2,048 | 4,194,304 | 125,829,120 |
| 1B | 996,692,508 | 38 × 2,560 | 6,553,600 | 249,036,800 |

默认 --mode first 仅改写第一层输入驱动。--mode all 改写每层驱动。--mode base 只读原始权重，支持事件，禁用词组查询。三者都执行全部层。每个模型分块和张量、改权前后的驱动以及四行改权因子逐一检查摘要。改权时按通道编号选择四行之一与正负号，然后加到原始 F32 权重。首层版本与全层版本均采用一次性改权因子，不回放增量日志。

## 事件与跨进程状态

默认四个示例的 proposal 为 [1, 3, 4, 0]。signals 给出 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 每步各四个值。其中 PRED 是预测，ACT 是候选分数。只考虑 legal 为 1 且 VERIFY 大于零的通道。最高有效分数大于零时返回通道 1 至 4，平分取最小编号，否则返回 0 弃权。上下文只来自显式输入和状态。

~~~bash
python -B hcsn.py models supplement 0.1B --events start.json --stream demo --save state1.npz
python -B hcsn.py models supplement 0.1B --events resume.json --stream demo --resume state1.npz --save state2.npz
~~~

第一条命令返回 [1, 3]。退出并以第二条命令重启，接着返回 [4, 0]。保存状态包括每层两种状态、处理位置、流名称、模型与改权版本。新文件不能覆盖旧文件。摘要用于检测意外损坏，不能替代外部权限、并发写入仲裁或防止旧快照再次被使用。

自定义输入用 JSON 数组，例子见 [start.json](start.json)。每个事件包含四路 outcome、fee、legal。outcome 取 1、−1 或 0，分别表示成功、失败、未观测。fee 为闭区间 [0,1] 的成本，legal 为 1 或 0。各路观测位由 outcome 的绝对值生成。长流建议按几十步分批恢复。每次进程重启都重新校验和读取全部参数。

## 词组与英文分流

上面五句示例依次输出 [1, 2, 3, 4, 0]，对应银行、餐饮、车辆及通勤、旅行、弃权。这一编号与四路事件的候选编号相互独立。terms 记录在词组索引中命中的名称、位置、实际物理响应与译码后的四个系数。按连续的英文字母或数字分词，仅使用精确匹配。索引只给位置。四路值由正交地址注入后的改权驱动读出。匹配结果分时间段编码，再执行四步全尺寸主体和独立的域读出。没有命中、最高分低于 0.143 或与次高分差不足 0.032 时弃权。此功能限于 733 个已写词组的四域路由，不生成开放式语言。

## 核对

~~~bash
python -B -m unittest test_hcsn
python -B hcsn.py models supplement 0.1B --check bundle
python -B verify_batch.py models supplement bundle 0.1B 0.5B 1B
~~~

第二条执行一条 128 步流及 733 个词组和 32 个预留地址。第三条按原批次形状检查每档三种模式共 16,128 个位置的七头与提案，也可只传一个规模。完整批次比短流占用更多内存。两种核对都要求提案无变化，七头的最大绝对误差低于 0.00002。词组核对另要求所有地址译码正确。不同 CPU 数值库或分批形状可能引入末位差异。[本次记录](verification.json)保留实际误差与两次启动的状态对照。
