# 聚合成对性能协议的独立静态审阅

## 1. 身份与结论

已只读核对 paired_performance.py、协议、冻结清单、ready 清单及两份资格摘要。没有导入运行计时入口，没有调用科学函数或执行计时。机器记录见 [PAIRED_PERFORMANCE_STATIC_REVIEW.json](PAIRED_PERFORMANCE_STATIC_REVIEW.json)。

| 对象 | SHA-256 |
|---|---|
| runner | ec7bbbbfed898475c7f03ea18bfae21bacd87d40460dc7f32c6b98a2cd344b2e |
| protocol | f228392550a8b67bcf7b0ec01cd5d4665847041301755100de5772bafd0bec17 |
| frozen manifest | ce38fb4083382fa09c99431ee9350af3f9ed6c73f87d0c2f435abb428725d92f |
| ready | ccfbf0d84557c005fee98fe9b2995b14f0769381ad02ba25f851a54fbd70b2d8 |

8 个声明的冻结源均与当前字节一致；ready 的 5 个 payload 加 ready 本身为 6 个文件，大小及散列均匹配。标准库 AST 散列与 scoped 格式化收据一致。协议记录的发布提交为 a1c4b81b5cfc064c5185731616c721f693aacffe；root 后续报告完整 runner/manifest 和准备资料已发布。

在下述范围内，没有发现阻塞正式成对计时的实质公平性或控制流问题。这是静态审阅通过，不代表实测性能结论。入口验证提交 SHA 语法和文件字节；实际已发布提交仍由 root 的执行收据绑定。

## 2. 共同目标和质量门

两臂使用同一条宏观边界、N=8/32/128、M=256、物理参数、各自原有 64 MiB 预算及原有数值门。完整 J、实际时间梯形 count、混合目标和全部输入梯度必须满足冻结容差。

tau 根据实际 canonical times 的相邻差分构造；u 和 v=u+0.37tau 在计时外一次生成。旧 tape.vjp(v) 与新 vjp(tape,v,count_upstream=0.0) 接收同一个向量，snapshot count 也使用同一实际时间梯形公式。这个固定上游合并适用于本次未修正 count，不能直接用于带 beta 参数依赖的 cusp count。

两份先决资格摘要的 SHA、source_commit、passed、source_unchanged 均与协议一致。正式进程再次检查，并在结束时核对摘要未变。新 N/M 组合仍必须通过自己的 preflight；既有小面板不能代替这一步。失败点保留，不放宽容差、预算或数值门。

## 3. 工作量和生命周期

主指标 forward_plus_vjp 每臂重新前向构造 tape，再完成手工 VJP，返回 tape 与实化梯度。新 density history 的生成成本在该次前向中，旧 cohort replay/save 的成本在该次反向中。没有把旧端点重放与新端点预建历史误当作同一阶段的工作量。

forward 是当前完整前向 API 的次指标；manual_vjp 使用预建 tape，旧 replay 仍计时、新历史已在前向支付。后者不能单独代表完整训练成本。冷共同网格、profile 构造、预建 tape 和 preflight backward 分别记录，不纳入主指标。

每 pair 前执行 GC；调用后输出核对、内存整理及结果释放在计时区间之外。第一臂结果保留到第二臂结束；冻结顺序均衡，并分别报告先后分层。两 API 的辅助诊断、数值门和 tape 生命周期不同，结果只能解释为共同输出/梯度质量下的现有 API 成本，不能归因于完全相同辅助工作中的单一内核变化。

## 4. 顺序、软预算和失败保存

已用标准库核对完整 3 个 N×3 个指标交叉表：9 块各 8 对，总计 72 对；每块恰有 4 对 old-first、4 对 new-first。另有每块 old/new/new/old 的 4 次单臂预热，共 36 次，保留耗时但排除统计。正式顺序来自冻结 JSON，没有根据观测结果再排序。

300 秒是软的启动预算：代码在块开始及下一完整 pair 开始前检查。preflight、已开始的预热序列及已开始的双臂 pair 不会被硬中断，因此进程总时长可以超过 300 秒。到限后不启动下一 pair；未完成块没有速度比统计。不能把这一规则描述为进程硬超时。

某臂抛出普通异常时仍完成另一臂，保留耗时和错误。每个成功返回结果都与 preflight 比较；双臂均返回时还直接比较二者。失败点失去后续计时资格，没有自动重试或慢样本剔除。

新输出目录由 mkdir(exist_ok=False) 预约，独立记录用 x 模式写入，部分摘要原子替换。clean 显式转换非有限浮点以保留失败记录。收尾源码、manifest 或资格摘要读取错误进入失败 summary，令 performance_claim_valid=false；该控制流仅经静态审阅，没有执行故障注入。

## 5. 统计、线程与可报告范围

报告两臂各自中位数和逐 pair 的 old/new 比值中位数；后者不是两个中位数的比值。比值范围、线性插值四分位数/IQR、old-first/new-first 分层均按冻结完整块计算，不跨 N 或指标汇总，也不产生置信区间。

线程环境在 NumPy 导入前设置，运行时又由 threadpoolctl 限制并实际读取池配置。开始及块前后未能验证单线程会使相应检查失败。记录 load average 和 affinity 不等于独占宿主机保证；团队科学作业排期仍由 root 协调。

命名数组、去重后的前向保留数组、旧反向 replay 的 masses、新前向 history 和预算估计分别报告，peak_rss 明确为空。它们具有不同生命周期，不能相除后称为实际 RSS 节省。冷启动及 profile 构造也不在主指标内。

协议能够支持一次共享主机、固定 CPU FP64 配置、共同质量门下的描述性 API 成本比较。没有 cusp、全网训练、GPU、流式状态、BP 替代、神经形态能耗或总体速度保证。本审阅批准的是该限定设计的静态一致性，尚无性能结果。
