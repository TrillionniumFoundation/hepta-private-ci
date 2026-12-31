# Bias3 guarded patch 独立只读静审

结论：本次读到的算术包装、正常拒绝保护、三组固定逆向数据以及三个入口差分未发现阻断。没有导入任何被审模块，没有构造 packet、调用参考、编译、Core/native 或真实模型。不能把本审当作实际资格或调用授权。

## 已检查的来源

完整阅读 BUILD_PATCH3.py、追加的 apply_bias3_with_exact_radius HIA、PROOF_AND_SCOPE、REFERENCE、CASES、STATIC_BOUND 的增量与保存预算、PREPARE_PROTOCOLS。三个执行驱动以原已资格 Bias3 distance 入口为基准，完整阅读其保存差分，并查资格驱动的 oracle/逆向配对段；此范围不冒称重新独立审遍原 runtime 全部实现。

完整 source pin 与原字前后核验在 REVIEW_RECEIPT.json。关键 HIA 为 26150B / 19f731cde74951f46e5f7548fd375edd21da77b2246ff6d69df34cb2718b5256；append emitter 为 5233B / b70cadcb9d5b795932574f81ecee7e07726bea23b8ddd41292a955f758f4a112。

## 包装与边界

五个 buffer 的 extent 在读入字前全部检查。完整四字 current 与 expected 按索引逐字比较，每个已匹配字马上检查有限性，再进入下一字；因此先前索引 stale 可以优先于后续 NaN。此顺序与参考/菜单/驱动契约一致，不应总结为“任意非有限总是最高优先”。

三组 packet old 字随后与 expected 前三字逐字绑定。只要这两个阶段任一失败，连 distance workspace 都还没有写。被绑定原父字包括 belief，因此不能用“只改前三字”跳过第四字的版本身份。

原 exact-distance helper 正常 status0 后才读取 within。只有 within=1 才进入 current 写入；outside 返回6，current32B保持，但 workspace/within 已有有效结果。原 helper 的非有限/半径拒绝返回1/4；内部2也在模型写入之前返回。因此不能声称全部五个 buffer 在任何拒绝下都原样，也不能把 status0 的原 distance 语义直接套在新 wrapper 上。

写入索引 i∈{0,1,2}。packet 读字2i+1，最大字5、最大 byte47；current 写字i，最大 byte23。无写入 belief byte24..31 的指令。循环结束、有限已证数据及 checked 索引均不再引入数据相关拒绝点。此证明以五个真实分离的 borrowed buffer 为前提；字内容相同不代表存储可别名。

没有发现可绕过半径门或父字门的 source 分支。R=+0 允许 signed-zero 数值相同但字不同的替换；R=-0/负有限拒绝4，继承原 exact-distance 合同。计算 old/new 的实际差不经 F64 相减，因此最大有限字相反时也不会把溢出的差错误放行。

## 逆向与固定菜单

正常成功后交换每对 old/new、使用完整新32B作为 expected，精确实数距离不变。前三字复制回 old，belief 从未改变；在无外部更改且独立 buffer 的条件下可恢复原32B，包括 signed zero。如果 current 不是被冻结的新字，完整父门拒绝5。

这里的30例为独立 packet：11成功、4非有限、6extent、2半径域、4stale、3超半径。18例进入嵌套 distance oracle；其余12例在前门返回。三组 forward/inverse 是预注册的独立输入，不是实际中断后的恢复、同一租约连续事务或自动 rollback 资格。

资格驱动先对 oracle 逐例保存全部 model/work/output，再要求 hand model 字节相同；inverse input 必须等于对应 forward output，inverse output 必须等于原 forward input。之后每个实际观测的所有五个 buffer SHA/status 与 oracle 相同，才能继承这项逐字恢复关系。不能只看两个 status0 就宣布恢复。

菜单已覆盖三个主要正常拒绝阶段、最大值/次正规、非零父字、零预算 signed-zero、受保护 belief、packet old 绑错及低索引 stale 优先。本固定小组件无需为论文性能额外扫样本。

## 静态预算与驱动差分

新 wrapper 的匹配循环头≤5、匹配体/有限门≤4、old-pair 头≤4/体≤3，distance≤1，write 头≤4/体≤3。加原距离核完整保守上界，保存总数270234 ticks、最大深度4，低于每例10M；不把此项当作墙钟保证。

COMPILE 差分只增加五-buffer typed context、改入口/源/工件名与完整 numeric contract。没有把这个 context 执行为探针。QUALIFY 在任何 oracle 前绑定独立实际 compile、ELF/Core 和闭目录结果；不能借用原 distance kernel 的 hash。case轴改为30，计数60Core+60native，状态0/1/3/4/5/6正确，STATE 记录30顶层/18嵌套 oracle；状态2不会被低两位掩码成成功。

FINAL_ARTIFACT_GATE 的差分为对应 schema/key/manifest/result 名，保持同一完整目录两次稳定快照及包含 RESULT 的32MiB门。原 child60 与父hard65资源兼容合同不变；未来实际 source stage、可信终态和独立审批仍必要。没有新预算增长或失败重试权。

## 唯一文字澄清

当前 PROOF_AND_SCOPE 最后一节仍写“尚未运行生成器”，而 PREPARATION_RECEIPT 明确 source-only emission1、static counter1。代码无须改变；后续摘要应以真实准备回执为准，说明该句是生成前的历史文案。参考/编译/Core/native/model仍为0，不能把源码生成混成科学执行，也不宜继续把 emission 写成0。

本审保留所有 root 原文件，另写审核原件；未修改 proof、driver、菜单或冻结计划。
