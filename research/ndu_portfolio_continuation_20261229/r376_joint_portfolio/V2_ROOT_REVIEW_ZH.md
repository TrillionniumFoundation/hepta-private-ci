# V2 最小修订：合法未决轨迹与完整文件预算

本次固定源包九件，62549 bytes /39743971d2360dd14c57a2b741f597b1f34eb05b13df485272e2eece0d5114c7。科学优化器、六例菜单、内层风险实现及其检查器四件逐字不变。只修订外层检查器、输出保留实现、入口失败收尾、说明和freeze。

## 已修复的两个确定缺口

V1检查器对合法GRID_STALL访问to_evaluation=None，且拒绝候选后错误推进current。V2把“已实际评价数量”“已接受点”“接受步数”分开：GRID_STALL不消耗新risk，拒绝候选消耗评价但不推进接受点；只有严格改进接受步推进current。所有评价均须计入，最终点必须等于真正接受点。合法未决可得到mathematical_record_consistent=true，但global_gap_reached与整体passed仍为false。

V1入口以成功文件总量计预算，无法覆盖部分写入的残留。V2在创建前预留完整计划字节，失败后不退还；每件4MiB、普通数据总预留16MiB、RESULT和FINAL各保留4MiB，合计24MiB。实际os.write返回、fstat观测、读回、close和错误分别记录。只在全部确认成功后产生成功pin。

RESULT写入失败仍独立尝试FINAL；每份文件说明其实际时点，最终stdout记录FINAL之后的真实观测。最终科学通过仍须外层真实rc0、两路EOF以及全部身份/谓词接合。硬中断、stdout不可写、序列化超帽均保留失败，不能把无法保留的内存对象写成成功证据。

## 复核

独立审查全文读V2 checker142行、retention115行、entry169行、METHOD和freeze，并将四件不变核心与已读原件完整字符串比较；未见新的阻断式问题。原V1独审和V2独审分别保留，源码接受不能当成实际算例通过。

Root通过授权ROG的纯stdlib AST工作1a2cb5521bb-13a23-2ce9，核对九件完整字节并解析六件Python文件。实际H0、stdout1554 bytes、stderr0，两路EOF、完整持久。候选导入、候选函数、风险求解及模型调用全部0。

## 下一实际义务

原六例、最多128次更新、112位风险包络、40位网格、最多774次风险调用和645次整数平方根保持不变。V2专属正常owner须覆盖24MiB科学文件，不能套用旧内层12MiB总文件门；分片归档与正常provider收取还需独立计入运输副本。

每个成功保留snapshot中的expected bytes/hash、write-return累计、fstat大小、readback、close、错误表以及三个阶段的名称集合，都须与实际文件相接。对任意损坏JSON的解析器总正确性不在当前固定合法轨迹修复内，解析异常仍是失败。

本次仍是SOURCE_ONLY：没有运行六例，没有确认全局gap达到阈值，也没有产生新模型、训练或HIA执行。
