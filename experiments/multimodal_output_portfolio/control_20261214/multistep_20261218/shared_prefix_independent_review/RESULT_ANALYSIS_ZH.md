# 共享prefix原始结果的独立核对：实际通过

冻结读者 commit 268a92e5c813ddc6373c7cbcd5ebf8653a5e124e，运行请求在 b8b25f5f26a46103ee64c91798e39c64047982de 固定。desktop job 1a2888c9771-774e-4e02 已取得权威 succeeded / exit 0、完整持久化日志和原始结果文件。只执行一次读者；源码、门槛未根据结果调整。没有重新运行模型、producer、Torch、训练或科学噪声。

## 已实际核对

| 项目 | 结果 |
| --- | --- |
| 外层ZIP | 1,243,496 B；49成员完整集合、每项size/SHA256及CRC全部一致 |
| 原始输入 | 冻结11文件逐SHA验证，读完后再次核对不变 |
| NPZ | 完整materialize新38份、旧4份；无pickle/object数组 |
| checkpoint | 36份实际float32状态、元数据、时钟、全部runtime binding及剩余预算一致 |
| checkpoint接续 | 24非终点分别绑定下一conditional/unconditional输入，共48条哈希连接 |
| 最终输出 | 12组ENDPOINTS、checkpoint25、历史连续25步数组三向逐字节相同 |
| 调用trace | 600事件的六字段共3600次精确比较，另核call顺序、batch、时钟和CFG输入 |
| 实际调用成本 | 600 batch NFE / 4800 sample NFE；37层Linear维度独立重算329,357,721,600 MAC，case/context/global总账一致 |
| 模型身份记录 | 75个保存的before/after/历史tensor-hash记录一致，aggregate/AST绑定一致 |
| 保存的负例 | 确有一个checkpoint状态元素变化而元数据哈希未变；18条拒绝receipts内部一致 |

results_v1/RESULT.json 为24,579 B，SHA256 4128bdf3b55ab4e21cb1f3775ed6297a698d6702caa54852eef16bf86e4df5ac，complete=true、failures=[]。5份结果/执行文件来自正常typed-file全文件读取，size/SHA和version保留在 execution_v1/TRANSFER_OBSERVATION.json；空stderr保持0字节。

## 为什么trace时钟可用于此次核对

已读取冻结upstream的 FlowSampler._predict_velocity、JiTFlowScheduler.denoising_state、make_sequence_grid_pos。实际关系是

\[
\tau(u)=\frac{u}{u+(1-u)s},\qquad z_{\rm model}=z[u+(1-u)s].
\]

本协议固定 \(s=1\)，所以 \(\tau=u\)，model raw输入就是prefix状态。float32且 \(0\leq u\leq1\) 时，按该表达式计算的 \(u+\operatorname{fl}(1-u)\) 舍入回1；当前checkpoint状态因此可直接接到下一trace raw哈希。这一简化不适用于其他noise_scale。一个token的grid位置是float32形状(1,2)的全零；null label由原embedding表[2,768]得到1，而该context-CFG的实际两分支class label均为0。

## 成本和结论范围

读者body实测wall 0.789809247 s、CPU 0.612866556 s；wrapper计时2.805800744 s，child CPU 0.948343 s，峰值RSS57,868,288 B。body不含import；wrapper时钟从其标准库import之后开始，包含source核验、写入及子进程启动/运行，不含H传输排队或解释器启动，不能用来声称服务延迟或加速比。60 s wall、1 GiB、CPUQuota100%是所提交的运行限制，此处不另声称独立读取cgroup验证了配置。

这里实际闭合的是保存的共享路径、恢复点、终点、trace和成本能否由独立程序相互核对。权重payload没有纳入ZIP，所以75项是记录一致，不能称为再次读取真实模型buffer。18项拒绝行为没有再次执行；本审只核记录和保存的实际篡改样本。同进程新cursor恢复也不等于进程崩溃恢复。

中间prefix尚非注册终点输出，本审不评估其终端质量、动态STOP最优控制或全模态泛化。显式FINISH宏需要独立计算真实新增调用并评估最终输出。
