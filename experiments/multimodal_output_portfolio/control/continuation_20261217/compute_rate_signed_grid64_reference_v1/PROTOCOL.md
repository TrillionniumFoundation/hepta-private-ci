# Signed-d grid64：执行合同与验收范围

## 固定源码和算法

候选 e2b7b1c22c6a9ff9680b70d408345c8eb3779d2f 为20235B ASCII，SHA256 a24a7df3ec39f3a4c3d303e83e31d90a5236a20cf9cd2fd691207f9d9b94519d。
基于已实际运行的8e77dc638c587c9398879c599ec8af1e4d21a80b，十处精确替换在dedc114c2e36dd6ad97ffa4fa6d91b453f631928；正反向逐字相等。
源码389个换行，split保留最后空项时390行；此处按完整原字身份绑定。
数学草稿15808e85bd49be6bac5f90e0ebf5ce4385185de7给支持压缩、正集合前缀和区间上界，独立数学审阅另行保存。

固定m=4、R=1、N=64、h_i,d_i为[-1024,1024]整数；bool、float、字符串、错shape均拒绝。
P={d>0}时先保存65个正集合前缀，再枚举每个非正j和k=0..64；候选最多196个。
P空时只比较4顶点。实际选择最大可行值下界，整体上界包含全部前缀Gamma，不把负系数错误交给原全通道greedy。
负系数乘根区间时交换端点；新global_grid_upper/gap语义与旧packed_word分开，源码不产生旧packed值。

## 冻结工作量和独立比较

16组由8固定边界/反例与8固定PRNG seed62001..62008组成；仅64次公开randrange调用，不声称IID。
每组候选先写入并fsync，再由独立math.isqrt的p96根区间穷举完整47,905个格点，共766,480点。
逐点有序SHA编码为4个count字节+signed big-endian16B下界+16B上界。原点表不全量落盘，完整顺序承诺和两个极值witness保留。
p24候选根继续采用28轮有界二分；p96参考不调用该二分，负系数参考上下端点独立选择。
比较允许且明确记录16Σ|d|的p96端点宽度余量；不把近似最大值当精确代数数比较。
12个指定非法输入检查保持具体错误类型；d_low改为-1025，合法负值进入求解。
反例h=(0,-2,-1024,-1024)、d=(-1,0,0,0)另实际运行64步错误direct-greedy并保存trace；
预期其值-2，而新解的顶点值-1。该字段在真实运行前保持未取得，不预填成功结果。

## 正常desktop后备请求

CREATE a89465691b73f51526d0dfa26a7e24f9f3265fb4仅创建原不存在的平面脚本。
PROCESS 7f613dfda240403d7eaa38b6c78867ca5218bfb9固定/usr/bin/python3.12 -I -S -B -u、完整source SHA和唯一key。
host desktop、H外层60秒、MemoryMax268435456B、CPUQuota100%、nice5；内部45秒合作截止，单个实际允许CPU的affinity。
内部RLIMIT_AS256MiB、FSIZE2MiB、CORE0；不改已有环境、权限、原任务/旧结果或系统策略。
无网络、subprocess、第三方依赖、模型导入、HIA执行或权重加载。无固定sleep、无延长计算时长任务。
正常云资源可用性与当前desktop连接由ROOT另行确认；本请求在源码/peer/资源齐全后才准入，不自动派发。

## 输出和完整保留

固定输出最多32个文件、合计2MiB，普通写入保留128KiB用于终态/manifest。
完整正常结果仍为16个case JSONL、cases、rejections、roots、manifest、report，共21文件。
每份候选正文先检查≤60KiB；每组p96 oracle与验证字段在固定数值位宽下合计≤5KiB，唯一反例trace另留16KiB。
因此16组主体保守预算16×65KiB+16KiB=1,081,344B；roots/cases/rejections/manifest/report另留81,920B，
总保守出版预算1,163,264B，小于2MiB。这为固定字段形状上界，实际文件计数/字节须由运行后原manifest核对。
大整数参考量以十进制字符串保留；H版本与纳秒身份原文不得经JS Number重写。
任何失败保留原异常、已写前缀及运行身份；同key观察，未知状态不重启新身份。
源、原START/status/read、21原文件、manifest和独立检查分别存档；尚未执行不生成passed=true验收报告。

## 结果能够说明什么

若实际通过，将闭合固定 signed-d 整数域的可行分配、支持压缩候选覆盖与保守全局格点损失界的有限核对。
连续候选方程的有向根求解、任意一般g、真实系数辨识、自然模型训练/HIA native以及全局神经参数最优仍使用各自验收。
