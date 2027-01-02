# 原379宽位整数源码独立审查

## 结论和身份

**源码审查通过；仅一次代码生成的控制源码可进入 Root 的独立实际准入。** 本审查没有授权或执行代码生成，也没有导入参考、解码私有输入、构造病例、编译 Core、运行 VM/native 或修改 Git ref。

被审树：`e6725d427d435f5ee91964e8372a912ed9015052`。31 件共 492540 字节均从不可变 Git 对象读取并核尺寸、SHA256 与 Git 叶身份；29 个 freeze 输入共 476591 字节全部一致。SOURCE_FREEZE 为 8717 字节，SHA256 `909754884d25d0484c2da5cabe689bd8a900a401b35e6ac1c7f5a75614c0fff3`，blob `5ac0cfb59de4abf81cb46948b33bc28e489288f7`。30 个 manifest 成员含 freeze，共 485308 字节；manifest 自身不自指。

本次完整静读作者、生成器、独立参考、379 绑定器、提取器、两个原适配模块、证明、ABI、固定病例/阶段合同，以及原 Core 前九个 helper 的完整指令对象。原 NDU 第十个业务函数未被复用；附带 finite_repair 文本是来源材料，其搜索执行不在本审查的准入范围。作者已有的 Python AST/Node syntax 元数据原件被保存，但没有冒称本审查重新执行过这些检查。

## 1. 原字解码和保护公式

F32 有限词为 `(-1)^s n·2^(q-149)`，其中 n 小于 2^24，q 在 0 到 253。F64 有限词同理为 `(-1)^s m·2^(r-1074)`，m 小于 2^53，r 在 0 到 2045。因此共同格 2^-1223 覆盖全部乘积和 F64 margin。normal/subnormal、正负零均无需浮点运算；仅内部零的符号规范化，原输入字节不变。

对于原行，P−Q 等于 2^1223·sI，P+Q 等于 2^1223·V。作者比较

`D·P >= D·(Q+M) + 99·(P+Q) + 196·D·2^149`，

其中 D=2^53−99，M=2^1223·mu。这与原 gamma99 和完整 TINY 的有理不等式严格等价。没有删除 TINY、把它改成 1，或用净和的界代替绝对累加器界。原特征界的 IEEE 词集合确为 exponent 小于 1023，或 exponent=1023 且 fraction 不超过 9007；9007 是 2^53/10^12 的向下整数界。

后 24 个 q 数值非负，允许负零；margin 同样允许零的任一符号。RMS 严格为正，两个零符号都拒绝。所有 NaN/Inf 拒绝。没有额外假定 q 的总和为 1。

## 2. 宽度、进位和移位

保护比较右侧及各非负中间和小于 2^2302。以原 parent 为中心的完整成本缩放后小于 2^2383。38 个 u64 limb 的 2432 位幅值范围严格覆盖这两个界。这是固定 IEEE 类型域的解析结论，未读取实际数组估计最大位宽。

完整静读的九个原 helper 中，zero_words/get32/put32 不变；set/copy/add/sub/cmp 的唯一循环常量由 8 变 38，mul 的 base-2^32 digit 数由 16 变 76，另有名称和内部 call 名称替换。加减的两次 wrap 检测保留进位/借位；乘法以低/高 32 位分解更新 carry，末尾 carry 非零返回 3，不消费低位截断值。六个指定旧常量位置均在固定原 Core 中实际找到并核对。

shl2432 的有效位移拆成 whole 与 bits。低位实际左移在 0..31，高位右移在 1..32；不同源 digit 向同一个目的 digit 的贡献占不相交位，所以按位 OR 正确。任何非零高位落到 index 76 及以外时先拒绝，再发生该处写入；完整扫描后才 copy-back。固定内部源寄存器 3..7 与 scratch register10 不重叠。其 base!=scratch 的局部检查不能泛化为任意外部地址 API；固定资格溢出例使用已审 base1344。

## 3. 原父锚和379映射

candidate 的旧 24 列两行共 48 个词逐 bit 等于 current，包括负零。**parent 的旧块允许不同**，后验块为数值零。三字段两行数值居中，candidate/current 后验四词模式为 [-x,+x;+x,-x]，x>=0。由此 a=2x 的 12 个非负约束和 12 个有限上界成立。

原父预算是 `2·sum R_j·abs(candidate_row1_j-parent_row1_j)`。它保留原 old_cost；不会以 current 重设预算原点。固定正例的 current/candidate old0 为 [-1,+1]、原 parent 为零，成本确为 2 而不是 0。

宿主绑定器逐项重建原379行的名称、origin、常数、12 个系数，以及 a0、cost、Hessian、old_cost 和旧48词。logical 顺序为 12 非负、预算、354 保护、12 有限；原生记录则为 354 保护后接预算，ABI 映射明确两者区别。来源认证仍依赖 Root 冻结的真实 raw SHA，不能由数值相等或 caller 布尔替代。origin 元数据相等检查也不构成原档案字节来源认证。

原提取器沿固定30成员 Stage A ZIP 和九项数据身份读取：stored q 复制原 NPY payload；old features/RMS/margin 经过原 JSON 到 binary64 的既定路径，再与保存有理字段精确相等。它解析完整384行混合 TRAIN carrier，包含字面标签和 latent 字段，但不调用 score/filter/fit。未来这一提取仍是须计费的真实解码工作。

## 4. ABI、写集和收尾

输入 148864 字节，输出 231296 字节，均小于固定官方 borrowed-byte 上限 1MiB。官方329f ABI 支持 borrowed buffers 加 scalar 参数和 u32 返回；包含 mutable range 的实地址必须互不重叠。Core 无 nominal exports；未来资格的四个 foreign_buffer_exports 与只含 field 入口的业务工作负载分开。

shape/header 错误发生在任何输出写入前。初始化清零输出 28912 个 u64；支持域内即使数学拒绝也完成全部354行。355个记录各保存左右304字节宽整数。成功路径最后从128起清零496个 u64，完整覆盖至4095的 scratch；header scratch-pass104也归零，112/120保持初始零。completed 仅在完成该收尾后写入。

返回0表示完整计算，math_pass仍可能为0。status2/3、trap、ABI状态非零或外部 UNKNOWN 必须整块 discard；不能把已完成行作为部分379接受。参考的 expected bytes 与标准 Session 的 buffer hash/观测及实际读回的 native 原字是三种不同证据，不能互称。

## 5. 固定21例和后续计算量

手写计划包括18整字段：10完整返回（3全过、7数学拒绝），6 unsupported discard，2格式拒绝且输出保持 sentinel；另3 helper 溢出例覆盖乘、加、移位 terminal overflow。含最小 F32/F64 subnormal、深格 TINY、负号、signed-zero、最大有限 margin/RMS/weight、原父旧块不同和预算相等/一 ULP 超界。本审查只人工核公式与返回方向，没有物化或计算病例。

三个 helper 预期均正确：最大2432位数乘2的低位为 2^2432−2；最大数加1使目的归零而 source1不变；2^2431 左移1在最后 digit 的非零高位越界处拒绝，固定初始全零 scratch 和 source 原字不变。三个返回3的数值都不能被当成有效结果消费。

源级 10970457 是列明循环体数量的保守上界，未计所有 straight-line 指令，也不是 measured wall/CPU。未来21例同artifact两角色的2compile/42VM/42native和实际两字段的2compile/4VM/4native是分开的未执行计划。必须先检查真实 Core/fuel/普通 profile/artifact/time；本审查不承诺它们能落入现有时间限额。

## 6. 仅生成阶段的单独结论

生成器源码可进入 Root 实际准入。它固定新 root，核 Node realpath/版本/完整字节前后 SHA、无 NODE_OPTIONS/NODE_PATH、实际 cgroup 至多1CPU/256MiB、nice至少15，以及完整 source freeze/review/Root admission。生成目录 create-only；一个固定作者 attempt，无重试。作者在不提供 filesystem 的 V8 context 中运行，触发上限最多8秒；它是 JavaScript 作者求值，不是 HIA VM 调用。

10秒 due() 是工作检查点，不能冒充异步硬终止；Root 尚需真实绑定20秒外部墙钟和15/16 CPU。输出每件至多1MiB、固定最多四件，原 Core 输出先 fsync/目录 fsync，再原字读回；冻结源与 Node 前后再次核 SHA。预期是 **20函数=9旧helper+11新函数**，并非旧 Guard48 的19函数。三旧 helper 对象须完全相等，六宽化对象须等于机械派生，Core不能带exports。

现有 template 仍不具备实际 Node/进程/cgroup/许可身份。应先实际 staging/metadata，再由 Root 一次生成并保全 intent、所有原输出/失败前缀、完整stdout/stderr和真实终态。result 文件本身不足以证明成功。生成后另做完整 Core/CFG/ABI/helper 原字审查，再谈 SDK 资格。

## 仍然没有授予的范围

没有新候选、训练/评分、私有数据执行、SDK lease、owner stage/CAS、adopt 或生产权限；没有实际 NumPy/Torch 后端、ACT、完整 NDU 或金融收益资格。未来事务仍须绑定同一 candidate/current/original-parent/全部原行/RMS/Core/环境和 typed-head/epoch/generation，沿原 AlwaysRestore。旧 Guard48 的实际资格不转移给此38-limb新模块。初始未执行作者草稿、旧错误 parent 相等门及旧实验失败均保留。

审查没有发现阻断源码或生成控制的实质问题；实际生成和所有科学准入继续为 false。
