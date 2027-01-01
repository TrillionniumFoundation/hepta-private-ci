# Joint76：真实 Colab 原生验证结果

## 已完成的结果

固定的 3×128 输出头候选已在真实 Pythia-14m 模型上完成一次正常 HeptaRuntime Colab 验证。原科学源码、输入身份、margin≥1 和保护阈值 1/5000 均未改变；四项科学门全部通过。候选来自此前精确共同约束解及一次 F32 存储转换，本次没有重新求权重、梯度训练或挑选候选。

| 原科学门 | 实际结果 |
| --- | --- |
| 12 个 teacher 前缀 margin≥1 | 12/12；最小为 1048783/1048576 = 1.000197410583496 |
| 原 32 个保护输入 | 32/32；32/32 argmax 保持；最大分数变化 9/2097152 = 0.000004291534423828125 |
| 已曝光的另 32 个开发保护输入 | 32/32；32/32 argmax 保持；最大分数变化同为 9/2097152 |
| 四条递归自由生成，包括 EOS | 4/4；每条 3 次前向，生成的完整 token 序列与目标相同 |

四条序列分别是 [2502,4797,0]、[4797,2502,0]、[2502,2502,0]、[4797,4797,0]。它们是固定任务的 token 序列验收；本记录没有将其称为四项一般语言能力。

全部 88 次前向均 attempted、invoked、returned、schema validated；各口径均为 680 个提交输入位置。这是输入长度计数，不是硬件 FLOP。88 次 hidden 与冻结记录逐位一致；改变的参数条目只有 lm_head.weight，许可坐标为三行 0、2502、4797，共 384 个 F32 词。完整模型的 76 个参数条目在结束后恢复到父状态；输入与科学源码前后身份相同，cleanup_errors 为空。

## 原始证据

- [完整科学 JSON](archive/native/science/JOINT_NATIVE_RESULTS.json)：268425 B，SHA256 9668fdf1a07032ece2fe8d4d52d5f1cd00b34eee46ea93cd9a2a059a5a11a0f0。
- [逐次前向事件](archive/native/science/FORWARD_EVENTS.jsonl)：69780 B，保存完整事件原文。
- [外层完整进程回执](archive/native/OUTER_RECEIPT.json)：19023 B，绑定子进程终态、wait4、原件和清理。
- [原运输结果](OPERATOR_RESULT.json)：18607 B，SHA256 2d431e6563ab4bcf6c16b8c8993935719086a7742ead9c400e0b53f45732d210。
- [已记录指标的摘要](RECORDED_METRIC_SUMMARY_V1.json)：只选择原结果中的有理数极值和计数，没有重算 logits 或再次运行模型。
- [正常收取公开记录](NORMAL_COLLECTION_PUBLIC_V1.json)、[完整归档字节索引](ARCHIVE_BYTE_INDEX_V1.json)。

完整 RESULTS_ARCHIVE.zip 为 18361014 B，SHA256 28c006b7db0b86a5626ea650523d2166f28c7b92bbca66a203860e6669185a8a；已由正常 collector 收到 ROG，file_info 再次核对完整文件 SHA。归档有 15 个成员，其中四份完整 NPZ 合计 17754984 B。完整归档及两条云日志均保存在 collection 记录指定的正常作业目录。四份完整 NPZ 已按冻结字节范围取回，逐件核对完整 SHA256 并补入 Git；完整 JSON/事件/源码 ZIP 原件同时保留。此前“NPZ 正在搬运”的状态已被本次完整交付替代。Git 正文回读范围与原运输失败在 [原始数组交付](RAW_ARRAY_DELIVERY_V1_ZH.md) 中分开记录。原始科学计算已经完整保留在正常收取目录，没有为发布而重新解码 NPZ 或重新运行科学任务。

LOAD_SCHEMA.private.json 是原运行采用的文件名，其全文只含公共模型张量 shape/dtype/键映射与加载验证记录，按原字节保留。正常生命周期中账户、endpoint 和 session 信息没有写入公开投影；投影明示它不是原生命周期回执字节。

## 正常运行与费用

正常请求为 pft971240-joint76-native88-colab-v1，采用 public-ml-600s-work1g-art32m-v1；合同 SHA256 ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc。原 21 份科学源共 175203 B；运输 R2 入口共 248289 B，SHA256 297c50a9d08cc2c9dae98011f57b4605a5483f524f25be422f2cb88cdb5cd298。

首次 controller 调用因部署 parser 不接受 --json 而退出 2，未进入科学任务。去掉该参数后使用同一请求与同一源码正常执行；不是两次模型运行。之后 inspect、collect 均走正常入口，终态为 COLLECTED、compute_succeeded=true、cloud_execution_stopped=true、release phase=released 且 effect confirmed；无缺失预期产物。

| 费用范围 | 记录 |
| --- | --- |
| 完整被等待科学子进程 CPU | 19.244355000000002 秒，其中 user 17.912417、system 1.331938 |
| 完整子进程 wall，包括有界 finally 清理 | 25.18385625199994 秒 |
| wait4 子进程峰值 RSS | 593412 KiB |
| 外层 parent wall，到最终回执前 | 25.326309233000075 秒 |
| 同一运输进程到打包完成 wall | 28.60414025 秒 |
| 运输进程自身 user/system CPU | 1.212327 / 0.25024 秒 |
| 本次 checkpoint 实体下载 | 28143920 B；wall 1.020257344 秒，CPU 0.433196247 秒 |
| 九个固定输入的总 HTTP body | 35276036 B |

准备、parent 和运输自身 CPU 存在包含关系，不能相加。内部科学 cutoff 未覆盖最终 JSON/退出，完整子进程费用应采用 wait4。provider 调度、网络协议开销和货币成本没有测量；不宣称完整端到端加速比。

模型/config/safetensors/strict load 均一次，candidate install 一次，父基线 NPZ 一次打开/解码、三个数组返回。optimizer/backprop、solver、新候选构造、新舍入和旧父模型前向重放次数均为 0。完整父基线 PARENT_NEW32.npz 的公共 HTTP 输入在本次重新核验 6456106 B/SHA1d771654b9207b8e17618354ee55a37243167324dc8c0dd7f64f20110da6e112，闭合此前仅 Git 字节恢复之后的 HTTP 输入核验。

## 对既有理论和原目标的影响

此前 h≤128 保守保护充分界为 0/192，teacher 的单位 margin 充分门为 0/12，这些结果保留。充分界未能证明通过，与固定实际算术下真实结果通过可以同时成立。h=8 条件证明的 192/192 与共同 hmax=48 也保持其原算术合同；本次 Torch 运行不自动构成任意 HIA FP32 图的全域数值证明。

本次关闭的是固定 joint76 候选的真实原生目标、保护、递归 EOS、完整父恢复及正常收取。两个保护集均已用于此前构造/开发，其中新增的 32 点已曝光；它们不再是独立留出。后续必须固定新的未用于设计输入，再做父/候选配对，保留失败、全词表原件与原阈值。

当前候选已经满足原 margin≥1，故没有为了填满实验而继续运行可选 rho=1/512 reserve 候选。已发表 reserve 符号构造仍有理论用途，其未执行源码保持未执行身份。

这一实验建立了一个明确正面实例：已知父模型、冻结 body、真实 hidden、编辑坐标以及目标/保护条件时，可用共同线性边界构造权重而无需反向传播迭代。单独给 token input/output 仍不足以识别整个历史权重场；FBSDE 正向适定性也不补上缺失的系数观测。

[持续编辑容量及增量 Cell 条件](../continual_capacity_rank76_v1/CONTINUAL_CAPACITY_AND_INCREMENTAL_CELL_CONDITIONS_V1_ZH.md)进一步给出新任务的 range 条件、最小能量和冲突见证。对当前固定 128 维头，在全部 76 列精确保持这一较强合同下有 52 个特征方向、156 个实参数自由度；它不是 52 个任务或实际容差可行域的终身容量。

[六仓当前增量审阅](../current_repo_increment_review_v1/READONLY_INCREMENT_REVIEW_V1_ZH.md)保留了 HCSN 消费接口、多通道 Bellman 接受、HIA current-source readmission、HeptaTorch 超 CPU 预算及 Chain 读取/版本接口的各自进展与边界。真实多运营商数值合并、活跃 owner 采用、HIA 完整数值后端和跨任务质量仍需各自的实际证据。

## 结果图

![Native88 固定候选结果](figures/Native88_Recorded_Results_V1.png)

图中点值直接来自保存的有理数指标；虚线为原 margin 和保护阈值。两组 32 点均为开发/已曝光保护集。图的 [原始指标](figures/RECORDED_PLOT_DATA_V1.json)、[绘制源码](figures/make_recorded_plot_v1.py) 与 SVG 一并保留；绘图没有重新运行模型或解码 NPZ。
