# 四端传输、撤回和泄露检查

[研究结论](MASSIVE_CIRCUIT.md) · [传输计划](MASSIVE_EXCHANGE_PLAN.md) · [独立分配检验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/577143872778f0109182c0876a4880e5065cbb74/qualification/cell-routing-20261226/COALITION.md)

## 实际交换

四台不同设备在同一操作者控制下分别获得英语、德语、西班牙语和法语训练分片中的 **37、25、25、27 个已验收动作**。公开语料的三源选择、共同基底与投影先由同一程序产生。每个端自己从所收训练行建立统计并输出带范围、分片和端点编号的包。控制程序对四份真实回包和独立生成的预期字节逐一比较，一致后才向各端转送。每端随后用本端包和其余三份实际包重建包含本端的八种组合。没有从一台机器代算其他机器的结果。路由成绩在宿主复算，设备上的这一轮检验只覆盖原生统计、撤回和恢复。

输入为带偏置 31 的 64 列整数 Z 和 60 类独热 Y。每端发送 ZᵀZ 的下三角和 ZᵀY 的完整列。两种表示都用[同一个原生 HIA 程序](collect_sum.hepta)，把 5,920 个有符号项分成十个块，末块用零填充。合并本端与任意其他端时，单项绝对值不超过 712×124²=10,947,712，低于核的 2²⁶ 范围。核验有无越界、写入位置、分块填充及完整逐项和。四台设备每端每种表示发生 12 次合并，另有 8 种来源子集各一次删除和一次恢复。每次调用十块，总计 2,240 次分块更新，不含控制调用。相同示范在最后一个支持者退出时才删除。删除作用于读出，不能证明特征基底、原模型或远端副本也已删除。

| 全部 12 个有向交付 | M 字节 | E5 字节 |
|---|---:|---:|
| 32 位充分统计，含每帧 72 字节头尾 | 285,024 | 285,024 |
| 每帧 zlib 压缩 | 81,747 | 83,457 |
| 只传 63 个坐标和 1 个意图 | 21,888 | 21,888 |
| 再含序号与来源位 | 22,914 | 22,914 |
| 含序号与来源的行按端压缩 | 17,586 | 17,529 |

上表按应用层逻辑边计算。实测转送使用中继和文本包装，未测网卡总字节，表中不含本机回环、模型下发、共享特征、开发评估、连接发现、Base64 或控制请求。后 3 行为对同一端输入做的编码对照，未执行第二遍真实传输。[M 流量](massive_m_traffic.json)和[E5 流量](massive_e_traffic.json)给出各端大小。每人只订阅一次的四边图将未压缩统计帧降为 95,008 字节，压缩后分别为 27,249、27,819 字节。该轮选图本身要看所有候选，第一次探测已交付 12 条边。已有缓存且无更新时无须再传，不能把四条边当作已支付的总成本。

充分统计并未节省字节。仅 32 位有效载荷就相当于 370 条 64 字节记录，每端最多只有 178 个原始请求。这里按记录传输需要额外的隐私授权，不能仅因字节少便自动启用。

## 能从统计里还原什么

当第 j 类只有一条被接受的示范时，ZᵀY 的第 j 列就是那条完整特征。偏置行除以 31 直接给出类别计数。四端恰有 16、14、13、15 个这类单例，两套表示均直接对原始整数做了相等检查。若能看到每一步的更新前后快照，即使同类已出现多次，新增列的差也暴露该步的坐标与类别。按序重算可还原全部 114 条。该检查还原的是特征与意图，不主张可恢复全部自然语言原文。帧的摘要仅用于核对传输，不是独立身份或原始授权的证明。

真实场景应在进入共享路径前区分推理许可、训练许可、跨端传输许可和保留期限，单独评估安全汇总、最小发布组、差分隐私及撤回的相互影响。在本测量中没有为真实用户提供此类保护。小批量逐项公布统计不应上线。

## 本地复算与原生重放

见[公开语料与使用条件](MASSIVE_DATA.md)。数据选择、派生训练与结果沿用 Amazon.com, Inc. 或其关联公司的 MASSIVE 1.0，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用，不含原始请求文本。Python 3.12、NumPy 2.3.5、单线程，COLLECT_LIB 为按[已有构建方法](COLLECTIVE.md)得到的固定库所在目录。未设置时会跳过原生调用测试。正式记录中的测试包含原生重放。

~~~sh
set -eu
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export COLLECT_LIB
python3 -B massive_graph.py "$work/graphs"
for key in m e effect
do
  name="circuit_${key}.json"
  cmp "$work/graphs/$name" "$name"
done
python3 -B -m unittest test_massive test_massive_graph test_massive_exchange
for key in m e
do
  python3 -B massive_exchange.py generate "$key" "$work/parts_$key"
done
~~~

[单端程序](massive_peer.py)另可在四台同构指令集设备上运行。每端建立独立临时目录，把对应 p0 至 p3 文件之一复制为 local.json，运行下面第一条命令。将四个 offer.json 中同一模型的 packet 字符串按端号顺序收集为 JSON 数组，以模型字母作唯一键保存为 deliver.json，送回各端，再运行第二条。重放时钟不同，比较统计、来源和 HIA 调用，不能强制计时字节相同。研究时单端有一份自身回包，单端验证会重算自身输入。重复提交冲突内容会报错。

~~~sh
python3 -B massive_peer.py "$station" offer "$COLLECT_LIB"
python3 -B massive_peer.py "$station" check "$COLLECT_LIB"
~~~

生成器只处理公开派生样本。将各端 check.json 原样取回为相应目录的 check0.json 到 check3.json，先核对实际 offer 与预期 offer，再运行 massive_exchange.py check，依次传入模型字母和分片目录即可重算报告。[M 端点记录](massive_m_stations.json)和[E5 端点记录](massive_e_stations.json)是四端实际结果，按端号排序。[测试](test_massive_exchange.py)还将原始计时之外的内容同一次本地完整重放逐项核对。

## 重取 E5 表示

固定 [E5 模型](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3)使用 MIT 许可。只使用 [massive_encoder.py](massive_encoder.py) 中带 SHA-256 的五份数据文件。使用 Transformers 4.57.3、PyTorch 2.7.1 CPU、tokenizers 0.22.2 与 safetensors 0.6.2。按[官方约定](https://huggingface.co/intfloat/multilingual-e5-small)给每个请求加 query 前缀，末层非填充位置均值，单位化。采用与 M 相同的求中心和 63 维投影程序，两个模型各自计算自己的中心与基底。CPU 单线程此次 47,386 词元、批量推理环节 87.51 秒。14 条分开重跑的最大向量分量差小于 7.46×10⁻⁸。这里没有测得 GPU 相对 CPU 的速度比。

~~~sh
python3 -B massive_encoder.py "$model_dir" "$work"
~~~

重跑时 work 须已有[原始面板和私有文本副本](MASSIVE_DATA.md)，不能有同名输出。比较 features、streams 的解压摘要和 profile 中的词元摘要。计时不同会改变元数据摘要。下游程序固定原记录，替换版本应保留差异。
