# grid64 固定整数参考：合同与唯一执行计划

状态：源码未 AST／import／执行；只供 ROOT 全文审阅及后续独立 peer，无实际通过结果。
源：330 行 compute_rate_grid64.py，Git 8e77dc638c587c9398879c599ec8af1e4d21a80b，16,989 B。
SHA256 c16254910ceb0a7d1ed7ae9de7cdca8016343165fe2ea709e5e576e6fbc40256。
依据已审 d9519c3b023d27402ee43ae5afffc7a4d69fae99 和 5ff221a768710921c199c06446161aedf0b2e054，不改变两份冻结正文。

## 数值域与独立性

固定 m=4/R=1/N=64/p24；h/d 只接受长度 4 的原生 list、非 bool 的 int，h∈[-1024,1024]、d∈[0,1024]，无夹断或转换。
候选根不用 math.isqrt：lo=0/hi=2^28、最多28轮，逐次 mid²<2^56，最终 l²≤k·2^48<(l+1)²；非完全平方才 ceil+1。
65 个候选根记录 n_decimal、端点、轮数和最大试乘。64步记录四前沿 L/U、最小index并列选择、完整前后counts、gap和累计gap。
sum counts=64、gap≤2^20、值区间宽≤2^15以及指定int64范围都须通过；S=2^30。
word的低28bit为四个7bit counts，高21bit为gap；允许gap=2^20，故是49bit。每case核解包，另核上边界。
本契约不规定HIA输入h/d的压包或非法sentinel；原h/d、scale、word_decimal及trace全部保留。
独立 reference_roots 才用 math.isqrt(k<<192)；其p96端点先独立核全部65候选根，不用候选二分作oracle。
候选先完整返回并写case JSONL，随后oracle按原F直接穷举所有47,905分配；参考最优值不供选择。

oracle保留全grid最大L/U及首个argmax、selected区间、实际枚举数和有序流SHA；每项是counts4byte＋lower/upper各signed big-endian16byte。
不保存全部47,905行正文；摘要不等于完整网格原文，可按固定源码/输入重算但本轮禁止重跑。
严格核 maxU−selectedL≤candidate_gap·2^72+16Σd（共同Sref=2^102），并核reference输出区间被candidate区间包含。
p96根、radicand、分子/分母及候选k<<48均以十进制字符串写JSON，避免浮点转码。
固定八例的原数组逐项在source；前四期望依次(64,0,0,0)/(0,64,0,0)/(64,0,0,0)/(16,16,16,16)。
另固定seeds61001..61008，各四次randrange(-8,9)给h、四次randrange(0,9)给d；64是API调用数，不声称底层MT次数或自然IID。
总16例，预定766,480个oracle分配；12拒绝覆盖None/长度/bool/非整数/上下界并精确核DomainError原因，均尚未执行。
负d两通道反例不送合法solver，只用p96独立界核6−4√2>0，保留域外说明。

## 资源、原件与执行边界

ROOT拟唯一normal desktop请求：/usr/bin/python3.12 -I -S -B -u 固定flat源路径 精确SHA；cwd=/home/qian-qi/HeptaRuntimeTasks。
源flat为父目录/ndu-compute-rate-grid64-20261218-v1.py；业务目录为父目录/ndu-compute-rate-grid64-20261218-v1，os.mkdir create-only。
CREATE只四字段host/path/data_base64/expected_version="absent"；不存在本轮调用或覆盖。源码以O_NOFOLLOW只读SHA和descriptor前后version校验，不是长期RO lease。
H外层60秒/256MiB/CPUQuota100%/nice5；内部Linux Python3.12、AS256MiB、每文件FSIZE2MiB、CORE0、单允许CPU affinity、nice至少5。
45秒为协作检查：每case/候选步/每256次oracle及计算完成前；阻塞IO仍由H60秒监督，不保证静态工作量已经可在45秒完成。

无新RLIMIT_CPU秒数、网络、模型、第三方包、子进程或后台循环；CPUQuota不是实际CPU成本。
业务输出最多32文件/合计2MiB，常规数据预留128KiB给失败/末报告。预期21文件：roots/cases/rejections、16case、manifest、report。
case JSONL对本次已知inode/长度追加。manifest全盘核已知业务原字与version，明确排除自身/report；stdout另报最终文件数/字节。
H日志与管理回执、flat源码不在业务manifest或21件内，不冒称它们受这个业务文件总数统计覆盖。
普通异常保traceback、已返回candidate/oracle及完成前缀；出版异常另保original_error/publication_error；不删除已写原件。
OS强杀/IO故障可能只有前缀、无report，不填0成本或自动重训。每次未知/失败均需ROOT据原状态处理，不隐式新attempt。
报告CPU user/sys/total、Linux RSS峰值、worker时钟wall、实际枚举数/版本/资源，测量到最终报告之前；最终写出和H管理全程另由ROOT真实回执补足。
完整验收须同时核H exit0、source身份、完整manifest/业务原件、report.passed及固定工作量；单个字段或stdout不足。
实际source staging、父资源/授权、peer及ROOT最终审阅尚未闭合；PROCESS完整参数是候选，不是已启动或已准入声明。
