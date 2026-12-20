# 原32案例 host IV → HIA：实际迁移的独立离线复核

**PASS_OFFLINE_ACTUAL_MIGRATION_REVIEW。** 唯一实际迁移中的32次原生返回，完整240字节全部与原封存host统计和独立物理单位Fraction重算一致。每个case对应原128行H/Z/T/U，新增独立W字段严格取原U；没有改原观察或重新生成训练/评价数据。

本检查器三源在实际转录读取前封存。它不导入迁移producer或旧研究模块、不加载动态库、不调用旧拟合器、teacher或fixture工厂。此次只读审核实际一次通过，没有checker失败后修补或重跑。

## 逐项核验

- 完整8个原fit RUN、32个case索引、每case八份文件，与原FIT_SEAL和ARTIFACT_MANIFEST交叉对应；无subset、替换case或新增seed。
- 逐行比较原OBSERVATIONS与真实26-byte输入：H/Z/T/U保持不变、W=U、行序0..127、prior=(64,0)、workspace版本1、初始输出240字节0xa5。
- 从真实输入独立构造物理IV方程，以Fraction求A/B/C/E/Q/D/两分子与Q8投影；同时核旧MODELS.json及4字节参数文件。全部8统计量及全部候选完全一致。
- 64条before/after事件按case/call绑定；六段原始canary全部逐字节不变，source和workspace全部不变，actual output与机械旧输出和独立计算三方一致。
- 每次原生累计attempted/returned/ABI validated/行数/间隔均从转录独立汇总；case intent、result、ALL_CASES_RESTORED和总结果相互核对。
- 全部341份消费输入及保存快照重新核对；独立Reader共691个不同文件审前审后不变。外层另核完整350结果工件及root外部pins，checker三源也未改。

## 实际数量与成本

|项目|结果|
|---|---:|
|尝试／返回／ABI通过|32／32／32|
|candidate／HOLD／reject|32／0／0|
|原输入／实际fold行|4,096／4,096|
|逐字节输出比较|7,680 bytes|
|原生调用间隔合计|35,199,673 ns|
|原迁移body CPU／wall|0.604374690／2.262395536 s|
|原迁移outer wall／child CPU|2.520633329／0.783644 s|
|CapturedInputs读取／hash字节／postcheck文件|1,023／8,137,842／341|
|独立审核追加Fraction行|4,096|
|独立审核CPU／wall|1.311905043／1.409606498 s|
|独立审核outer wall|1.704673486 s|
|独立审核新增native／标签／研究样本|0／0／0|

原生时间包含ctypes及紧邻返回记账，不含所有IO、快照、原数据恢复和外层启动。CapturedInputs的I/O计数不是整个进程所有操作系统读取；其他工作包含在CPU/wall内。外层与内层时间是包含关系，不应相加当作真实elapsed。

## 完整身份

|对象|SHA256|
|---|---|
|迁移source manifest|`bcefc7c5e930048adc5ee5d43f4127a94c6c57e818cafc510270232825fe3113`|
|原迁移RESULT|`90b305e6655aee1ddfcf969ab901291018d812a17be0738a807ec6244c9e6dba`|
|原NATIVE_TRACE|`a3514d5bf2c2622dbaaeafd187b559c9569398e9d994bab5d460665977fe72f6`|
|原INPUT_MANIFEST|`cbff280bbdd930b3c79ad4f13ad7954b3e71fcd296bd46cee313de50aea8d117`|
|原350工件索引|`fee3e3c1db2035ac319ee9153fa481b2801b3e13a1e0056185982b25ab307ba5`|
|独立三源manifest|`45a8ecf0aeed50e0872b8b5434a1a93700726bf61b7e83df0f7179e8f7c46f29`|
|独立REVIEW|`5c0cdc3afac7e3b9562f32d71c9fa68dd54b82597d41a39a093e3090f00fe146`|

迁移源发布为`513ce215196b315395ee8587d86e29de88e8083c`。调用的是此前58固定帧已资格的同一IV-W库，SHA`39ef2699d0be455e915990f2dbe2d55601f2ae2153890a6455311cb1fca8dfb9`；本轮没有新构建或替换库。

## 关闭的缺口与仍开放的主张

本结果关闭“原32案例IV参数当时仅在host求出，是否能由已资格HIA内核产生完全相同统计和参数”的实现一致性缺口。追加32次原生迁移成本明确计入；不能追溯改写原研究在当时的host成本，也没有获得新的原生前向评分。

统计单位仍是原8个seed。旧噪声幅度的有利和不利结果、宏观MEM/GRU强基线差距均保持原结论；本回放不形成新质量样本，不证明在线工具外生性、弱工具可靠性、owner采纳、七职责协同或RSI。完整旧结果继续按原pin保留。
