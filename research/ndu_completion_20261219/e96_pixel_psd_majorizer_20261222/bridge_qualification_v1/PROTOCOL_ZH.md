# 理想误差桥：首个有限资格入口 v1

## 本次工作

本包只运行事先固定的 32 个合成案例：20 个正常返回、12 个指定拒绝。它是原 13 件 SOURCE ONLY 数学包的有限调用闭包。原四数学模块、interval_math、saved_error_budget、Book、Runtime、元数据工具和 158 文件 profile 均按原字节复制；旧包、T/ray、旧科学数据和历史门不改。

它不读 checkpoint、保存数组、原端点或外部输入，不生成新方向，不运行模型、AD、LP、宿主 exp/log、CE 或 H 子任务。为理想 sigmoid/tanh 调用的认证整数 exp 是**本次新增工作**，全部计费；不得标成零新 exp。成功仍只表明这 32 个有限例符合预声明，不是一般算术定理、真实来源准入或机器误差界。

## 独立预期

FINITE_PLAN.json 在执行前固定。A01–09 覆盖零、正负尾部、跨尾区间及非零激活。由
`3/2 < exp(1/2) < 2` 得 `3/5 < sigmoid(1/2) < 2/3`；
由正项级数、导数界及 `0<x=1/16` 得 `1/32 < tanh(x) < 1/16`。
资格只用这些有理不等式作 oracle，不运行另一套宿主 transcendental。

A10/11 的两层权重、bias、skip 都为零；总图像质量为一，64 个 target 为零。因此 value=1/4，64 个输出 bias 梯度各为 1/256，32 个 hidden bias 梯度为零。A12 真正调用原 baseline 状态核再调用配对核；A13 单独检验宽 baseline 包围下零步仍严格返回零。它们不模拟真实图像身份。

A14 的输出 bias 步为 1/16、hidden 步为零。方向项为 1/64。由
`17/16 < exp(1/16) < 16/15` 得损失增量在 `(1/128,1/32)`；
sigmoid 的导数不超过 1/4 且非零段不恒等，故每个**输出值增量 Δy**严格小于 1/64 且大于零，不能将此读成每像素平方损失增量的上界。
A15 比较的两对损失差是 `9/64` 与 `9/256`，差为 `27/256`。A16 同时检验正负方向的带符号桥项；A17–19 分清点态 B、四项充分界与九门准入。

A20 真正接受 4096 位 sigmoid 与 4095 位 tanh 输入。R02/R03 分别拒绝多一位输入。R10 经原 Work.ratio、Work.mul 真实触发 16385 位**检查后拒绝**，不是返回了超帽 Fraction；attempted=2、returned=1。R11 使用同原 Work 的更小本例操作帽，预期第 2 次 Fraction 尝试被拒。R12 在完整非零 sigmoid 算完后以专用回调拒绝，仍保存 222 个 im ticks 和一次认证 exp。

R05/06/07/08 分别拒绝错误可见 one-hot、超质量、超原半径、正分母无法确定。R08 不允许把未决分母当零增量。R09 保留非 dyadic 输入拒绝。普通 need 的首错、Work 首错与外层 deadline 分开保存；只有指定的**精确异常类型和消息**可匹配负例。全局 timeout、计费错误、来源/关闭失败均不能作为指定拒绝吞掉。

## 全部新工作与有限边界

32 个块在运算前累计预约 2,351,733 个原 im COUNTS ticks，严格小于全局预约帽 4,000,000；每块退出，包括异常退出，都保存 before/after/delta。最终逐键核全部新增 counters 等于所有块之和。原加、减、缩放、比例构造、exp 内部项/平方计数原样消费，不重置 COUNTS、不 monkeypatch 原算法。本案例图预期 644 次认证 interval exp、0 log/CE；所有实际值以运行原件为准。

每例在调用前登记一个原 Work，共 32 个；原 16384 返回位帽不变。每个实例普通 caps 为 Fraction 2000、integer op 2000、显式 integer check 10000；R11 仅 Fraction cap=1。故全实例 returned 上界分别为 62001、64000、320000；计入每实例最多一次越帽尝试的保守 attempted 上界为 62033、64032、320032。R10 的 maximum_checked_fraction_bits=16385 只记录被拒中间检查。失败保存原 Work 完整 report，绝不只汇总成功实例。比较、fixture 常量、Python/GCD 内部整数、解析、编码和哈希属于实测进程成本，不冒充已注册 Fraction 数。

原输入 4096/4095 位与原理想激活内部 16384 位范围不增。精确 interval 算法本身的内部整数范围采用原数学包证明；此有限资格不据测试提升一般证明范围。

## 单进程与来源

固定解释器 /usr/bin/python3.14，原 7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。完整原 argv 保留 `-I -S -B -X pycache_prefix=<run>/pycache`；-B 不创建 pycache，但 Runtime 仍核精确前缀。原 158 个 runtime 文件两遍逐字 pin，实际加载的 stdlib 与 mmap 路径必须在同表中。完整数学模块只从本包已完整读回并认证的原始 bytes 初始化，sys.path 只含原两 stdlib 目录。

源、AUTH 和 runtime 都前后核同；全部业务源码按明确 manifest 消费，不读取 .hepta 控制载荷。此新根只由 Root 原样物化；当前 immutable blobs 不代表 ROG 已存在。原 13 文件的 Git 证据保留在 DEPENDENCIES 中；本次实际读取的是精确复制的运行依赖，不宣称本次重新读完原 13 件论文正文。

## I/O、时间与终态

H 请求 120 秒 / 256 MiB / CPU100；100 秒停止工作、110 秒最终截止，计时从入口开始，含所有读取与输出。原 Book 两遍源码/158 runtime/结果读取包络不变，运行库初始化后本包进一步收紧到 512 个 Book 读取事件及总显式读取 128 MiB，包含 bootstrap 和 /proc/self/maps。两遍 runtime 固定 60,791,656 B；按源每遍最多 2 MiB、额外五次小读取、两 maps、最终所有输出回读的保守和为 75,805,180 B <128 MiB。不是仅核计算部分的时间。

原 Metadata 8 MiB 全写预约帽；正常最终完整库存恰 8 件，包括 RESULT 和 MANIFEST，最后逐 SHA 比回先前写值。失败仍保存 ORACLES/已发生费用/首错与 cleanup（可写范围内），晚期失败另存 TERMINAL_ERROR，返回非零；绝不重新跑负例、忽略失败或覆盖旧文件。输出 JSON 默认有界，stdout 完整 flush 后再次核最终截止。Root 仍须独立读取真实 H 退出码、完整/持久终态和 stdout/stderr 双 EOF，不能用 RESULT 内成功布尔替代。

## 后继实际阶段

本请求没有实际数据模式。后继先固定一个小输入块，绑定原模型/96 字值/同 110 图像及 q+/target/ID/source/runtime/原 H，测量新增认证 exp 成本和区间宽度；再按独立固定合同覆盖全 512。每个保存点的 B 都只对该点成立，未来 B、整段机器误差和新九门结果仍为 null。不得拿分母未决或失败行删样本，也不得把旧外部 CE=null 改写成已计算。
