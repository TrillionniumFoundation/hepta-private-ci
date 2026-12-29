# HIA 外置稀疏权重闭包核：一次调用完成逻辑推断

本阶段没有改变第一阶段的23条逻辑规则、权重构造、44个未来输入或HCSN时间门。新增通用 HIA Core 将 CSR 稀疏仿射、Q24阈值、双层迭代、状态复制和稳定判断一起放进原生代码。每次逻辑推断只需一次 FFI，宿主不再执行阈值或闭包循环。

核心代码里没有 road、bridge、route、权限或任务答案；行指针、列索引、全部系数和bias由外部权重载荷提供。仅给网络换标签不会改变结果；真实置零桥规则的AND系数，则44/44例都恢复为缺规则父模型的完整闭包。

## 固定来源和工件

编译器为只读 Hepta@11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc，使用现有直接x86-64 emitter和GNU ld。没有LLVM/C/Rust代码生成或GPU训练。原有 HIA ELF 与第一阶段源码、规则、结果全部保留。

新Core摘要：f63f72b2195311a70f29d2bfd12d0ba63ccb6e87cbc8c908e99722213df31493。

新ELF摘要：0c0b1be64902486c586c63a8bc2b94fe39e025698d0539848f6cdd68ab19d0e0。

run_v1/native保存完整Core、Hepta汇编、ELF和构建记录；longest_case_csr_weights.npy保存外置真实CSR载荷。最长例和其他域大小都使用同一个ELF，没有对每例编译答案。

## 正确性条件与新增执行边界

第一阶段CORRECTNESS_ZH.md的半整数AND/OR构造和最小闭包归纳仍适用。新内核每轮先用外置AND权重写hidden区，再用外置OR权重写next区，最后才把next复制到旧状态区。三段互不重叠，后一个阶段不能提前破坏前一个阶段的输入。

CSR适配器验证：row_ptr单调且首尾正确，列索引落在声明输入宽度，AND输入为N、OR输入为N+M，两个层输出行数与N/M一致；每行用任意精度整数检查signed-i64累加充分界。原生层仍执行完整Q24除法后再严格>0，因而与原dense_readout→host threshold的舍入合同相同。

原生固定点循环返回实际轮数、每轮新增原子数与规则激活数；可选完整状态trace。最多N+1轮，调用方可给更小显式预算，未稳定返回专门错误，不输出伪完整答案。新核没有把图遍历或规则匹配藏在Python里。

这仍不是机器检查的后端精化证明。信任边界包含现有HIA verifier/emitter、native ABI、正确存活且不并发修改的指针/缓冲区和宿主验证。没有生产采用、设备效果或Agentd生命周期资格。

## 实际结果

| 检查 | 结果 |
|---|---:|
| 同44个未来配置，fused=dense=独立符号=保留结果 | 44/44完整闭包 |
| 逐轮新增与激活计数 | 395轮一致 |
| 最长例逐轮状态直接整数比较 | 16轮×872坐标=13952项，全部一致 |
| 外置桥规则系数置零 | 44/44精确恢复缺规则父闭包，均不同于完整模型 |
| 独立8规则语法程序的全部输入子集 | 1024/1024完整闭包 |
| 非法语法 | derived否定、未绑定变量、写input、域外常量、错误arity，5/5拒绝 |
| 原生闭包预算耗尽 | 明确返回失败，拒绝作为完整输出 |
| 真实fused调用总计 | 1120，含44正常、44置零、1024穷举、7计时及1预算失败 |
| 重新执行的原HCSN动态核 | renewal52次、lowpass624次；历史门与第一阶段相同 |
| 本轮完整资格时间 | 22.129秒 |
| 进程实测峰值 | 162410496字节，包含编译器、矩阵与保留审计日志 |

额外8规则程序覆盖重复前提、同原子正负矛盾、重复变量、常量、零元结论、否定input和正递归；2个实体、10个input原子产生全部2^10种事实组合。它是编译器有限语法资格，不是1024条新知识，也不是所有一阶逻辑的证明。该程序和参数也已保存。

## 配对成本结果

同一进程、相同44个输入和逻辑权重：

| 阶段 | 秒 |
|---|---:|
| 共同源程序编译 | 1.3704 |
| 旧dense打包准备 | 4.0597 |
| 新CSR打包准备 | 0.5554 |
| 旧dense推断 | 4.4578 |
| 新fused推断 | 0.1969 |
| 独立符号推断 | 0.1625 |
| HCSN历史计算与整数核验 | 0.2212 |
| 新内核一次构建 | 2.3136 |

配对推断约加速22.64倍，准备约快7.31倍。当前全体有限输入上符号仍约快1.21倍；不能称全面超过符号推理。也不能用第一阶段另一时段的9.134秒除本阶段0.1969秒来扩大加速比。

最长路径例交替顺序各7次，中位dense=0.70954秒，fused=0.03600秒，symbolic=0.05896秒。该代表例的fused比dense快19.71倍、比符号快1.64倍，但wall time有明显波动。所有原始计时保留在benchmark.json；没有统计显著性或跨机器普遍收益结论。读权重、编码、原生计算、trace和日志摘要均在各推断计时里。

## 保留失败与资源边界

首次开发构建请求16MiB借用buffer上限，被固定HIA ABI拒绝：E_HIA_BYTE_ABI。其输入源码与失败原因保存在build_attempt1。后续将本模块声明降到已有1MiB上限，未修改编译器或放宽能力边界；build_attempt2保存成功构建与smoke。正式run_v1第一次完整运行通过。

1MiB限制对weights/work/trace分别适用。完整trace会占更多空间；最长例显式使用128轮预算且实际16轮稳定。非完整trace可使用N+1预算。更大程序如果超出缓冲区域就拒绝，本阶段没有隐瞒分片或自动降级到Python推理。

## 复现与交付

从knowledge_compiler上一级运行：

    PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python -m knowledge_compiler.fused_v1.qualify \
      --repository /path/to/hepta-current \
      --native-baseline /path/to/qualification_v3/native \
      --compiler /path/to/Hepta-at-11ce24d \
      --baseline-results /path/to/knowledge_compiler/run_v1 \
      --output /new/fused-output

逐项状态复核入口为knowledge_compiler.fused_v1.verify_rounds，输入保留的第一阶段与fused结果目录。其round_state_review.json直接比较13952个返回整数，而非仅依赖摘要相等。

第二阶段PUBLIC_FILES.json列出全部公开文件及摘要；两份native调用日志按gzip压缩，原文解压摘要也保留。第一阶段allowlist不改写。新增内核为纯数值候选，不获得发布、采用或动作权限。0 optimizer/backward保持，但上游有限editor用过开发错误答案的来源仍保持，不重新称为无数据学习。
