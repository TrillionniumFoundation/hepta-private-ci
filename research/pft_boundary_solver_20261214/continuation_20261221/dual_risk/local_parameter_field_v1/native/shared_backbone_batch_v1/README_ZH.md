# 固定已曝光前缀的共享 backbone 批处理实验

## 预定问题

只比较同一固定 Pythia-14m parent 在既有 CPU、F32、eager、2 个 Torch/BLAS 线程和 1 个 inter-op 线程下处理64个128-token前缀的吞吐。输入为已经曝光的第二64行 `direct_nll_actual_v1/actual_v1/NEXT64_INPUTS.npz`，SHA `29497774028ab7e7ec2d42878fd4c4af6c79037d31ef53dedfd38985a63f5309`；全部行保持原序，不重新抽样、tokenize或读取未来面板。

加载复用已冻结的 runtime.py/evidence.py 与完整模型六文件身份；参数、head、候选和旧科学源码不修改。本实验不安装 field，也不生成新候选。它研究固定 parent 的共享批处理，不是去中心化训练质量实验。

## 固定顺序、调用与预算

一次模型加载。暖启动严格按 B=1、8、32 各一次，只取前B行，总共3次模型调用、41个前缀，最多10秒；不重复到“收敛”。正式顺序为：

| 轮次 | 固定顺序 |
|---|---|
| 0 | 1、8、32 |
| 1 | 8、32、1 |
| 2 | 32、1、8 |

每组均完整处理原64行；每轮64+8+2=74次 backbone/head，三轮222次，加暖启动3次，总225次。正式576个前缀，加暖启动共617个、78,976输入tokens。首次正式 round0/B1 的输出直接作为唯一参考；没有未记账的额外64行B1运行。

H外层必须设置 `timeout_seconds=120, memory_max_bytes=1073741824, cpu_quota_percent=200, nice=15`。监督器在加载前读取本任务cgroup的memory.max和cpu.max并拒绝无界合同。子进程从监督器开始最多90秒，88秒软截止用于收尾；包含验证、加载、暖启动、正式测量、保存和校验。输出预算192MiB，执行前至少256MiB空余空间。原固定venv及模型均已存在，不安装或下载。

## 计时的含义

模型计时沿原 observation 的算子语义：backbone处理完整前缀及全一attention mask，`use_cache=False`；取最后一个token的hidden，再执行完整50304词表head。包括inference-mode及直接调用边界的少量计时/计数成本，不包含模型加载、输入tensor复制、NumPy输出复制、持久化或科学校验。没有sys.setprofile、Torch profiler或模型hook。

输入复制、完整hidden/logits复制到预分配F32数组、磁盘持久化与数值校验分别计时。每组in-memory loop包含输入准备、模型、输出复制和循环/截止检查，不含磁盘保存、logit科学校验或模型加载。所有batch边界的wall/process CPU以及全部三轮保留。CPU是进程CPU，包含工作线程，不能与wall混同。

按每B的全部三轮报告median/min/max及相对B1的固定64行吞吐比，不挑最优轮、不新增试验、不作统计显著性主张。没有控制其他任务、CPU频率或热状态，因此仅是本次固定配置的观察。

## 事先数值合同

正式每组保存完整64×50304 F32 logits和64×128 hidden。只有first measured B1成为参考，之后包括另两次B1在内的全部组都比较：

1. 全词表逐元素 `abs(new-ref) <= 2e-4 + 2e-5*abs(ref)`。
2. 逐行完整词表NLL绝对变化不超过2e-4。由保存真标签和稳定F64 logsumexp重算；不以top1类别替换真标签，也不只比较部分词表。
3. 全64行argmax严格相同；精确tie均选择最低token ID。预定义near-tie带为 `2*(atol+rtol*max_abs_reference_logit)`，只报告哪些变化接近舍入敏感边界，不豁免top1不一致。

容差是批GEMM功能等价的预先工程合同，不是浮点误差形式化证明，也不是原科学任务的质量门。不会要求不同batch形状的GEMM逐字一致，不会在看到结果后放宽门。若有限数值比较失败，仍执行剩余固定组并保留全部轮次；非有限输出、资源/时间失败则终止并记录已有完整或部分文件。

每组保存逐行ΔNLL、mean absolute/max absolute、参考/候选logZ、真标签logit、top1、margin/tie和最大逐元素误差，便于重算与辨别均值抵消。正式18个NPY约116.2MB，加JSON仍低于192MiB；只放ROG，不复制本地workspace。RAM只保留唯一参考与当前组，不积累九组完整矩阵。硬杀可能来不及写当前内存缓冲，已完成文件、.partial、进度与平台终态均保留，不声称缺失内容已保存。

## 接受与结论范围

completed只表示九组执行完；all_numerical_gates_passed及all_checks_passed分别记录数值与完整合同。还必须核对225次调用、617行、78,976tokens、父状态、source/input/model前后身份。原profile v1失败及v2结果不修改。新源码必须先审阅发布后才能执行唯一实际任务。

批处理可能提高本固定CPU语料的吞吐，但服务中的等待聚合延迟、跨主机传输、版本同步、共识及去中心化训练成本都未计入。不能将此实验直接解释为分散节点训练收益、全权重恢复或新未见能力改善。

准备检查只运行五项小NumPy/文件机制测试及只读cgroup合同检查，不导入Torch、不加载模型或处理实际语料。所有源码与协议由SOURCE_MANIFEST绑定，实际执行必须同时提供发布commit及该清单SHA。
