# ACT2 B-only 原生缓存切片：证明、验收与边界

状态：源码准备；尚未运行模型捕获、Fraction 案例、HIA checker、Core 或 native 资格。前序 RN q2 的 481 案例、前序语义拒绝与回滚保留各自身份，不在本切片重跑。

## 1. 唯一问题和冻结对象

原 eager forward 保持原类 AST：base(x) + F.linear(F.linear(x.index_select(-1, col_index), A), B)。

固定 72 行旧缓存输入，base 为有偏置的 256→2 F32 Linear，A 为 1×64，B 为 2×1；列索引 0…63、输出行 0/1。本轮不评价全 encoder，不更新原 checkpoint，不扩张旧 0.5% 编辑预算，也不搜索 B。三个预定 profile 为原始实际 B、前序实际 stage 的 B=(+0,+0)、前序 inverse 的实际 B。后两者来自已封存的实际 native payload 与完整 9,988 字节 adapter；原始与 inverse 是两个来源身份，不是两个不同算法。

## 2. 捕获实际计算边界

CAPTURE.py 只从固定原模型源码提取 MaskedActionLinear。原 F.linear 引用保留在局部闭包；仅该提取类的全局 F 绑定到委托对象，委托逐次调用同一个原 torch.nn.functional.linear，返回原 tensor。torch.nn.functional.linear 全局对象保持不变；base nn.Linear 使用其原模块，不经过委托。

base hook 记录真实 base 返回；委托按权重对象身份分别记录实际 A 和 B 返回，必须满足每行 base→A→B→head 顺序。A 的实际输入字节必须是该行前 64 维，B 的实际输入字节必须等于刚捕获的 A 输出。观察发生在 materialized tensor 返回后，没有新增 F.linear 或 head 前向。最终 logits 必须逐字等于旧 NOOP 和旧 actual inverse，base 必须逐字等于旧 base。

完整通过时新增 head72、base hook72、A linear72、B linear72，即含 base 共216个 Linear 返回。构造初始化、copy、isfinite、索引、序列化也是实际 tensor 操作，包含在计时中；不声称“0 tensor operations”。frombuffer 与序列化另记实际计数。新 v2/full encoder/BP/native/Core 均为0。

输出 BASE576B、T288B、B_PRODUCT576B、LOGITS576B 及72行调用 trace。参数字和索引在前后检查；hook 在 finally 移除，局部 F 还原，并确认全局 linear 身份未改。

## 3. HIA wrapper 的有限状态证明

B2_PROGRAM.hia 的前16,542字节与已通过 RN q2 的 PRIMITIVES.hia 完全相同。仅追加 act2_b2_rne(readbuf,mutbuf)→u32，不添加浮点 opcode，不改语言 ABI。

输入严格为20B，依次为 base0/base1/t/B0/B1 的 little-endian F32 原字；输出严格8B。先检查两 buffer 长度；不符返回3，不读取 payload，不写输出。load_word32 对偏移0/4/8/12/16各读取四个字节，最大索引19。索引与移位均为固定常数并在类型范围内。

顺序为 p0=RN-F32(B0×t)，z0=RN-F32(base0+p0)，p1=RN-F32(B1×t)，z1=RN-F32(base1+p1)。每次沿用原 RN 的 packed u64：高32位为状态，低32位为 F32 原字。只有状态0才沿成功控制流继续。状态1为所执行操作遇到非有限输入，状态2为舍入到无穷的溢出；以顺序中首先失败的操作为准，不另规定整行非有限优先级。

所有 buffer.store 仅在第四步成功后的 done block。任何先前失败沿 error block 返回，原输出字节保持不变。done 把两个 u32 分解为8个 u8；右移距离0/8/16/24，显式 wrap 只取最低字节，写入位置0…7，已由长度门覆盖。这是正常借用 buffer 契约下的错误原子性，不声称8个 byte store 是并发可见的一次 CPU 原子写。

RN 本身的 ties-to-even、signed zero、渐进 subnormal、溢出拒绝及位宽/jam 证明继承固定原源码与证明范围。本轮不调用旧481例。机器码后端与 GNU ld 仍属受信实现；有限观测不是全后端形式化 refinement 证明。

## 4. 独立参考与严格机器语义门

REFERENCE_B2.py 只组合旧独立 Fraction 参考的 mul_words/add_words。旧参考通过精确有理数与有限 F32 格点取最近偶数，与 HIA shift/jam 实现不同。每次顶层/标量调用分别记录 intent 与 return；失败不得由墙钟推断计数。

固定216个真实行案例为3×72。另6个 wrapper 契约案例：输入19/21B；输出7/9B；第一通道已成功后第二通道 NaN；第一通道已成功后第二通道加法溢出。初始输出为 a5 sentinel。后两例分别调用3/4次 RN，四个长度拒绝调用0次。

完整参考成本为顶层222次、RN标量871次，其中 mul436、add435。参考完成后先存原始 ORACLE，随后检查真实216行输出严格等于对应旧实际 Torch logits。原始 B 的72行乘积还必须等于新捕获的实际 B_PRODUCT；复用同一参考 trace，不另算144次乘积参考。

此乘积门覆盖 K=1 BLAS 的初始化、signed-zero 与物化风险。不能假设 K=1 BLAS 等于 scalar multiply；任何实际不等使资格失败，不接受容差、不改预期、不切换归约顺序。

官方 HIA workload 固定222例、warmup=0、repetitions=1；baseline/candidate 使用同一个新 native artifact。完整观测为各222个 baseline_vm、candidate_vm、baseline_native、candidate_native，即 Core444/native444。两个名称不代表独立后端，也不是训练质量比较。每个实际观察都校完整输入、返回状态、readbuf/mutbuf长度与SHA256，并与独立参考及固定 Torch 原字对应。完整输出身份使用现有官方 observation digest 契约；不声称另调用 native buffer-read API。

import/admission/emit/encoding各一次；额外零负载执行和数值探针均0。若 evaluate 已发而返回不完整，调用数保持 unknown/null，保留原 journal、服务 DB 与 durable job；不得用预计数或 elapsed time 填补。

## 5. 数值等价与质量分别验收

只有四组实际观测全部通过后，才按同一原字计算原先质量门：PRICE32 的 ACT2 logits 逐字保持；ACT40 raw正确数至少20；既定 recommendation 诊断平均成本至多1/2；v2 非None覆盖至少40。PRICE32 指输入角色上的 ACT2 两个输出，不是 PRICE forecast 输出。

raw argmax 从同一F32原字精确嵌入Python F64后比较，平分取行0，与旧实际argmax绑定。旧v2记录只在全部logits原字、固定源/标签/profile/温度一致时复用，并核每行raw action、概率返回形状与recommendation。没有新F64 softmax或温度计算，不声称native v2已实现。质量门根据这些实际绑定数据重新计算，不直接信任旧report的passed。

预期原始/inverse为ACCEPT，stage因PRICE字节门而REJECT。这是既定失败控制及恢复身份，不能报告为模型质量提升。72行都已暴露，无新holdout，无泛化或收益结论。本次不重新执行patch/inverse，使用前序已真实产生的payload。

## 6. 缓存身份与失效

函数缓存key绑定72行特征及顺序、base weight/bias、A、索引、原class source、捕获源码、实际numeric profile/libm、实际BASE/T输出。B不列为该函数key的数学依赖，但原B与原始乘积/完整logits保留为来源。

候选门另绑定完整adapter/payload及只允许B两字改变的支持域。决策证据key另绑定标签、候选训练profile、numeric profile、v2原源码、温度和原semantic protocol。源/数据/缓存不匹配均拒绝；未来若改A/base/features或执行环境，需要新捕获协议。未来B不属于这三份固定来源时，不能自动继承本轮v2或实际字节等价证据。

## 7. 两个独立 durable 进程

捕获使用实际MemoryMax4GiB、CPUQuota200%、nice19、外层180s；内部CPU90/91s、AS4GiB、FSIZE1MiB、body alarm120s、两个CPU affinity。native使用实际MemoryMax2GiB、CPUQuota200%、nice19、外层420s、body alarm300s。官方HIA context总预算180s、native30s、child memory预算1GiB。两个作业顺序执行，不能将同一个4GiB cgroup称为2GiB。

执行器读/proc/self/cgroup和实际job unit的memory.max/cpu.max，保存所有祖先限制并验证自身PID membership。祖先可能更严格，不能按配置声明获得更多资源。前检MemAvailable≥6GiB、任务文件系统free≥1GiB；临时文件均在本任务home。

BIND_CAPTURE.py只在捕获可信exit0、原nonce、exit.witness.json的原exit SHA、完整stdout/stderr、实际命令/配额、72行计数与全部前后pins成立时，create-only写CAPTURE_BINDING.json。native在任何参考/服务调用前再次核原终态与所有缓存文件，其cgroup必须不同。缺失/未知终态拒绝，绝不重发未知任务。

180+420s是两个实际科学进程的外层上限之和，不包括源码准备、只读binder或证据封存。native的finally取消内部alarm后cleanup，cleanup单列且仍受外层420s约束。前结果wall、coordinator CPU、官方子进程计时、最终journal/cost与编译成本分别记录；不能省略冷启动、编译、多次观测后宣称训练加速。

## 8. 验收和后续接口

通过需要：真实捕获完整；终态依赖可信；参考与实际Torch乘积/logits严格相等；222例四组实际观察全部相等；按绑定数据得到预定质量判定；源/输入/缓存前后不变；service/journal cleanup成功；外层可信succeeded0。失败保留所有原件，不换key自动重试。

本轮仅官方HIA Session下的B-only evaluator切片，owned lease调用0。没有接入Runtime quality role、运行完整native encoder或替换旧softmax，也不把既有native patch+Torch evaluator重标为全原生闭环。正式路由集成应另立源码/协议与必要资格。
