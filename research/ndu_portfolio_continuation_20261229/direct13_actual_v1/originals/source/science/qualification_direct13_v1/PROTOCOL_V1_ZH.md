# direct13：直接 NDU 浮点训练核的有限实际资格协议

状态：SOURCE_ONLY_PENDING_ROOT_REVIEW_AND_RUNTIME_BINDING。作者 /root/restart_ledger；ROOT 独立审资格源；Runtime 是唯一实际执行者。本文与六件资格 Python 源只准备一次具体、可审的资格，不表示已执行或通过。

## 1. 唯一源码与目标

被测六原件为 ROOT source6 V3 packet e7594e513e6ade9f493066d0d25462172e705a5e；objective c9d28276b0b1dbfb9b42857cea6a9e68496c9993、optimizer e1b4d3658c4197a16d33061e624387ec90d86ac1、独立参考 bd9ab82a170085b172ac5111ed9d2f4ef7520ae1。contract/init 与此前独审原件不变。对应独立数值源审 acc3d4efb17422fa0ec494cfcebed933974884f2 以及 V3 补充 17702c89e2f32b3607710865800b1feaedc1e739 均只为源码通过。

本资格验证固定特征上的直接 NDU 真目标、单头更新、联合/固定混合头的相切代理、共享 DAG 反向累加、根编辑费和联合情景相关风险；还检验真实域拒绝、预算门与留存错误不得被数值恢复分支吞掉。所有输入为冻结小合成规格，不读自然媒体、旧训练池、私有模型或未来标签，不导入神经网络模型。模型生产、encoder 校准、自然律身份与外部费用均不因本资格成立。

唯一入口 qualification_direct13_v1/qualify_direct13.py 接受 Runtime 绑定的绝对 fresh --out 和准确 --expected-source-generation。目录的父目录由 Runtime 预先批准；入口只创建这一新结果目录，不重用历史输出。generation 的 canonical 对象为 {schema:hepta.direct-ndu-direct13-source.v1,files:[{path,bytes,sha256}]}，UTF-8、sort_keys、无空格 JSON，固定 SOURCE_FILES 的 13 条顺序；包括六个父原件、六个资格 Python 和本协议。源身份核对不证明数学或数据真实性。

Runtime 应从已封包的确切原件物化隔离根，将源码身份、解释器/NumPy 身份、允许的输出路径及有限资源写入具体 RUN。环境只需 Python 标准库与 NumPy，不需要 Torch、GPU、外部 native 求解器、SSH 或网络。解释器和 NumPy 版本以实际已绑定环境为准，不猜不存在的绝对路径。

## 2. 固定 13 组、14 次公共调用

所有 optimize 为 steps=1；step_size 默认 0.25，C07/C11 固定 4.0。无随机数、自动加种子、数据驱动改规格或重试。fixtures.specifications 的精确完整原文是最终输入定义，入口先保存其实际构造结果，之后才 import 被测包。

| 案例 | 输入与检查目标 | 公共调用 | cap | 通过时 entered/completed |
| --- | --- | --- | ---: | ---: |
| C01 | K1、均匀二标签、零头、根编辑率 1/2；真单头强凹实例，trial 0 更新一次 | optimize single_head | 13 | 2/2 |
| C02 | eta=0、头 ±1/8；只检验根编辑费用及梯度，权重导数为零 | evaluate | 1 | 1/1 |
| C03 | K2、相反 (3/4,1/4) mass、w=(1/2,1/2)；联合头与权重 MM 同点贴合、下界及真目标读回 | optimize joint_minorizer | 26 | 4/4 |
| C04 | 同 C03，w=(3/4,1/4)；更新头，权重字节逐字不变 | optimize fixed_mixture_minorizer | 26 | 4/4 |
| C05 | 两个叶被两内部节点共同引用，再汇入根；非零头、(3,4)/(-4,3) 原特征、根费用 1/128、编辑率 1/4 | evaluate | 1 | 1/1 |
| C06A/B | 双模态、K2 相反 baseline、w=(3/4,1/4)；相同边缘，正配对与反配对联合律 | evaluate 两次 | 2 | 2/2 |
| C07 | 极端混合代理真实越过 [-9,0]，随后耗尽；返回原真目标点，不采用失败部分结果 | optimize joint_minorizer | 3 | 3/2 |
| C08 | 初始评价之前 cap=0，原 BudgetStop 退出 | optimize single_head | 0 | 0/0 |
| C09 | candidate 返回原件持久化后，回调抛原 DomainViolation；必须作为留存失败传播 | optimize single_head | 2 | 2/2 |
| C10 | initial 完成后 iteration 留存回调抛原 BudgetStop；不得转为正常 EVALUATION_LIMIT | optimize single_head | 1 | 1/1 |
| C11 | 同 C07 的真实 DomainViolation；已保存 failure 事件后回调抛 BudgetStop，保持 primary 与 secondary 的原对象 | optimize joint_minorizer | 3 | 3/2 |
| C12 | K2 请求 single_head，真实模式拒绝发生在评价前 | optimize single_head | 0 | 0/0 |
| C13 | 头 ±1/4 的 norm²=1/8，超过 1/16；入口尝试收费后 state 拒绝 | evaluate | 1 | 1/0 |

cap 总和 79，成功预期 entered=24、completed=21。每个 Work 的 limit 与同一 deadline 显式绑定；全局 ledger 在每个实际调用 finally 中累计 attempts/completed/inverse_steps/logit_macs，前置再次核 79。绝不能把共用 deadline 或共用类当作自动累计全局费用。实际任一总数或固定 trial-0 采用条件不符，保留实际值并判失败，不改规格或门迎合结果。

C07/C11 的原始 mass 为 (1,0)/(0,1)，基准平滑后 q=(31/32,1/32) 互换。初始 w=(1/2,1/2)，叶 0/1 联合律为 (1/100,99/100)，epsilon=2^-24。初始两叶相等，权重梯度差为 (147/80)/h'；固定步 4 把稀有头权重投到 epsilon。首叶锚 r=(31/32,1/32)，任何当前 q<=1 给代理叶上界 (31/32)log epsilon+log 2=-(89/4)log 2<-9。因此检查真实 DomainViolation，无猴子补丁。参考 Q12 只检查该同一已保存 proposal 的数学真目标仍合法，不额外调用被测 TRUE evaluate。

C06 要求实际反配对值减正配对值 >1e-4；固定 w 不为 1/2，避免所有 mixture 恰为 1/2 使风险问题退化。该比较只为冻结联合模型内部的数值性质。

## 3. 独立参考只在候选原件封存后进入

候选阶段完整记录所有输入、Prepared、参数、概率、梯度、评价、失败、proposal 和回调事件，封存 CANDIDATE_ORIGINALS_SEAL 并逐件 bytes/SHA 读回后，才 import 独立 Decimal 参考。若候选检查失败，保留整个候选阶段并退出，不通过额外参考计算掩盖缺失原件。

参考从已保存的原始 features/mass 的 float.hex、Fraction law/fees、proposal Theta/w 重建数学问题；不用 candidate 的归一特征、q、反向导数或已保存 posterior。SURROGATE 锚从原 initial Theta/w 独立重建。参考为 100 位 Decimal forward-mode Dual、pairwise variance 与每根 280 次二分；候选是 NumPy binary64 reverse，构成算法不同的诊断，不是 outward 证明。

| 参考 | 绑定已保存原件 |
| --- | --- |
| Q01/Q02 | C01 initial TRUE / trial 0 TRUE |
| Q03 | C02 pure-fee TRUE |
| Q04 | C03 同点 SURROGATE；同一参考值/梯度还比较 initial TRUE |
| Q05/Q06 | C03 trial 0 SURROGATE / TRUE |
| Q07/Q08 | C04 trial 0 SURROGATE / TRUE |
| Q09 | C05 共享 DAG TRUE |
| Q10/Q11 | C06A/B TRUE |
| Q12 | C07 已保存 index 2 proposal 的 TRUE；candidate_true_executed=false |
| Q13 | C01 initial 输入，第 17 次逆根迭代完成后在原 checkpoint 抛出预声明 RefCheckpointStop |

正常固定 13 次参考调用：12 个正常返回，1 个预期停止。Q13 要求同一异常与同一 caller-owned partial_work；attempt=1、return=0、inverse_attempt=1、inverse_call=0、completed_iterations=17、h_evaluations=18、node_attempt=2、node_return=1、current_node=1，完整叶前缀一个。真实全局 deadline 优先于此注入；截止后立即停止所有科学工作。失败调用计数不退还。

每个比较保留全部坐标和差值。value/每个 node value 阈值 2e-12；每个 ambient gradient 阈值 5e-11*(1+abs(reference))。同点贴合和真假代理同时比较。该阈值只为预先固定的数值交叉检查，严格 gap、单调性实数证明及自然律校准仍为 null/false。

## 4. 原件、partial 与首错

F64 标量同时保存 big-endian 8 字节词和 float.hex；每个 ndarray 保存 dtype.str、完整 shape、C-order 原 bytes 的十六进制、长度与 SHA256。Theta、w、q、全部 ambient gradient、Prepared 和返回值均保留完整原文，摘要不能替代数组。reference 的每个 Decimal 值和导数保存完整字符串。所有 proposal 的 evaluation_intent 先于真正 evaluate 保存。

V3 exception.ndu_partial 原样编码，正常 DomainViolation 还从 evaluation_failure.evaluation_partial 保存；不为补齐失败概率重新 evaluate。概率列表只含完整模态，node_values 只含完整连续前缀；null 梯度保持 null。C07/C11 检查 first-leaf 失败的 q=(2,1,2) 原数组，梯度尚未开始，C11 检查 primary 与失败事件 partial 的对象一致。C13 检查 state 门拒绝，没有伪造概率或节点。

在这些固定小输入中，任意已挂载 partial 的原始数值最大负载为 168 B：双模态 q 64 B、Theta 梯度 64 B、w 梯度 16 B、三节点值 24 B。C05 的五节点情形总 112 B。两种真实域失败只需 q 的 32 B；重复记录属于明确保留，不从预算中退回。这些数值不包括数组元数据、JSON、traceback 或完整 Prepared；不外推到生产最大维度。总保存限额没有因为 V3 增补提高。

Writer 使用唯一新文件名和 xb，不覆盖、重试曾尝试路径或删除失败前缀。write 必须返回完整长度，随后 flush、fsync、close；任何首错保留，close 的后续错误另列。整个预定字节量和文件槽在打开前保留；短写也不退还。prefix_bytes 只是观察，不等于完整最终文件。callback 错误在原件已经保存后注入一次，并保留故障意图；这不是模拟磁盘损坏。

正常域错误的原 traceback 不丢失；留存失败不得被 Domain/Budget 恢复分支变为正常返回。C11 同时保存真实 domain primary、原 secondary BudgetStop、两个 traceback、retention_failure、实际 partial 和 work。错误状态报告保留 caller-visible active_case、active_reference、原始 pending value、全部已存路径及写入阶段。不能把未返回或未写完的数据当作成功。

## 5. 实际预算与容量

科学 wall deadline 从进程首条计时开始固定 90 秒，含 import、source 读写、候选、参考和正常保存。候选 Work 与参考 checkpoint 同用这一 deadline；它一旦触发保持过期，不更新起点。Runtime 外层 wall deadline 固定 120 秒；最后 30 秒只允许有限终结/保存，不启动新的科学调用。入口限制 RLIMIT_CPU<=120 秒、RLIMIT_AS<=1 GiB；既有更紧限额不放宽，真实限额写入 ENVIRONMENT。六个常见 CPU 数值线程环境在 NumPy import 前固定为 1。Runtime 绑定一个 CPU 路由，记录实际机制；无 GPU/外部进程/native solver。RLIMIT_AS 不是 RSS，平台单位的 ru_maxrss 另报，不能互相冒充。

结果目录总限额 16 MiB、512 件；单个正常文件 <=512 KiB，FAILED <=1 MiB。正常写入只能使用 15 MiB/511 槽；1 MiB/1 槽为失败保留，并计入总额。任何超限即失败，不调高 cap。标准输出/错误由 Runtime 外层各限定并完整保留到原总运输包；建议各 2 MiB 的具体 RUN 上限，不包含在结果目录 16 MiB 内。若环境无法按这份固定闭包运行，先据实绑定/报告限制，不能自动换候选、重复 cohort 或降低保留要求。

文件数量的源码保守上限：14 组 input/prepared/call-intent/outcome 共 56；优化事件至多 253，加五次 direct_return 上限得 258；故障意图 3；候选 seal 1；参考 intent/outcome 26；入口其余 source-before/environment/specifications/reference-summary/source-after/qualification/index/complete 共 8。因此正常至多 352 件，有限失败最多追加 1 件，仍小于 512。该上界按当前固定源及原 cap 推出，不执行 fixtures 计算。总字节容量由 Writer 实际编码和 reserve 门逐次核；不把 168 B 的 partial 数值负载当成全部记录容量。

每份源 <=65536 B，13 份合计 <=1 MiB。SOURCE_BEFORE/SOURCE_AFTER 保存完整正文与 bytes/SHA；读取前、打开后、读后、路径读回的文件身份和长度比较，拒绝 symlink 和已观测变化。这可以发现若干并发变化；不是针对恶意同 UID 写者的原子快照保证。运行时外部监督仍须从固定 source carrier 物化、禁止并发写、保留真实源前后和实际进程退出。

时间、CPU、work 的实际值从计数器/系统读取后保存，不以预算 literal 代替实测。reported logit_macs 只覆盖核心声明的成功 einsum 工作，不代表全部 host 算术或失败部分 CPU。基准/拒绝/参考计算有真实成本；本资格不估算自然模型净效用。

## 6. 终态与 Runtime 接纳

通过必须同时满足：固定候选检查全部通过，24 entered/21 completed，13 参考调用/12 正常返回/1 原 checkpoint 停止，所有比较门通过；source generation 前后一致；全部原件身份完整；实际进程 exit=0；COMPLETE 和它引用的 QUALIFICATION/ORIGINALS 完整且没有 FAILED。COMPLETE 单独存在或标准输出某行 PASS 都不是最终通过。

如果正常保存之后的最后 checkpoint、stdout flush 或任一步失败，保存 FAILED，实际 exit 非零；原件前缀继续保留。真实 deadline 立即停止科学；最多做一次未尝试过的 source-after-failure 观察和一次 FAILED 保存，沿既定 reserve。IO 失败仍保持原 first_error，并记录后续终结错误；无法落盘时 stderr 原文与真实退出交由 Runtime 保存。不能保证任意 OS 崩溃、磁盘完全不可写或外层硬 kill 下凭空产生完整文件。

Runtime 必须在同一次实际调用中收取全部输出、stdout/stderr、真实 PID/退出、解释器/NumPy/资源机制和 source 原文；向受支持的保留存储转存并完整回读后才释放临时目录。每一次实际科学启动都独立计入历史；不把原件遗失后重跑说成第一次，也不把 UNKNOWN 当作无副作用。当前源码包没有发起 provider、创建实际 job 或改变 Git refs。

本资格的通过结果只允许表述为：冻结小合成场景的 BINARY64_DIAGNOSTIC 数值/错误传播/原件交付已实际通过。严格全局 gap、真实自然数据 NDU 收益、全模态自然校准、冻结头到 M9 量化桥、端到端 producer/decode、外部成本和 deployment 权限仍分别待证；执行权限保持 DENY_ALL。
