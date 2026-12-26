# 八槽 Q24 版本迹：六源独立静态审阅

结论：GO_STATIC_WITH_LIMITS。六份源码均完整读取，实际 bytes/SHA 与 SOURCE_DRAFT_A_V1.json 相符；未发现确定性 Core 算术、状态结构、分支或先写入阻断。本结论仅到源码静态可继续冻结；未 render、组装、编译或执行 native，不能把计划 220 f0 / 6 host 拒绝写成已执行。

输入根：
/home/qian-qi/hepta-cell-fcf2-version-trace-q24-20261223-v1/draft-a/
清单：2162 B / 7ea12382b458bd22d86e9d1573532a5111d93161900ea7c94a0a436809fb5e66。
对照原 CONTRACT_DRAFT_V1_ZH.md、ABI_DRAFT_V1.json 和已审 CONTRACT_AMENDMENT_V2_ZH.md。没有改这些输入或候选源。

## 1. emitter 与真实算术路径

emitter.store_word 使用零结果的 `_ = buffer.store.u64.le(...)`，没有重新引入原 A1 的错误 store 返回值。变量按函数/块显式传递，进入新块后清空常数缓存；已逐处检查使用值来自当前块参数或当前块产生的值。scalar_ok/state_ok/slot_ok/transition_status 的返回 u64、rne 的 i64 与 f0 的 u32 调用类型一致。

rne 使用有符号 n 的安全绝对值、非负 quotient/remainder、两倍余数与奇偶商判断，再恢复符号，是最近偶数舍入。select 为 eager 值选择，因此两个 int.neg.checked 都必须安全；本片实际调用满足这一点：
- 迹更新 |3E+4b_active| ≤ 4Q+6 = 2^26+6 < 2^27。
- 信用 |Eg| ≤ (Q+2)Q = 2^48+2^25 < 2^49。
- d 仅为 4 或 Q，正且 ≤Q；余数 <d，两倍余数 <2Q；quotient 加一与恢复符号远在 i64 范围内。
这覆盖了新 emitter 注释的 <2^49 调用域，不能借用旧 A1 <2^48 注释作为证明。

advance 实际生成 `rne(3*E+4*b_active,4)`。它没有把整体舍入拆成先舍入 3E/4 再加 b。只有 slot0 注入，所有已占用旧槽继续衰减；unused 槽结果显式选零。read 的信用用原输入 E 和当次 g，birth/advance 的 g 已由转移检查强制为零。

b_values 中仍会计算未选择分支的 increment、RNE 和信用，已核这些 eager 路径也安全：v+1≤9、tick+1≤129、revision+1≤137、count+1≤17、age+1≤129。即使 read 不采用它们，也不会在合法输入上触发 unsigned 溢出。BIRTH 的 b=g=0、ADVANCE 的 g=0、READ 的 b=0 都在 native transition_status 内，而非仅编码器约定。

## 2. 范围之后才计算结构关系

f0 先检查 source 恰 832 B、workspace 恰 0，再检查 output 容量至少 832 B，随后 scalar_ok → state_ok → transition_status → b_values。source 长度门在任何 word load 前；错误长度与 short-output 的优先级符合合同。

scalar_ok 对魔数/版本/配置、四个非零 32-byte ID、op/target、reserved、b/g、state header 和每槽独立范围作比较。恶意 i64-min 的 trace 或 b/g 先作为位解释再与区间比较，没有先取 abs/neg。0…9 的 target 域保留了合法到达 FULL 的第九版请求。

slot_ok 的依赖算术有真实分支前置：
- 只有 j<v 才进入 used，故 v−j 不下溢。
- 只有 j>0 才进入 retired，故 j−1 不下溢。
- active 先分支确认 birth≤tick，再算 tick−birth。
- retired 先分支确认 birth≤retire≤tick，再算 retire−birth、tick−retire。
retire 的 MAX_WORD 哨兵不能绕过该安全分支进入 retired 减法。j 来自 state_ok 的八个固定字面量，不把该内部函数看作任意外部 j 的独立接口。

非空 state 要求 K=N=v−1、revision=v+tick、所有 count 之和为 tick；每个 used slot 都有连续 version，active/retired kind、age/count 和相邻 birth/retire 关系；最老版本 birth=0。unused 全八字为零；genesis 独立检查 state 动态部分全零。active count=0 强制 E=0。所有动态 offset 最大到 input word103，仍在 832 B 中。

## 3. 操作、布局和零写入

transition_status 依次处理 expected_revision/target、op 参数、genesis 仅 birth、非 genesis birth 前至少一个原 tick；随后检查计数/每版16步；最后检查八槽已满。完整八槽且计数未耗尽时 target=9 进入 FULL；计数与满槽同时违反时 COUNTER 优先。read 可读取刚出生的零迹，并不改变计数。

birth 的新 slot0 为 v+1、birth_tick=t、retire 哨兵、E=count=age=0；旧 active 原 E/count 移到 slot1、retire=t，原退休槽顺次后移。j≥2 的切片起点 8*j 正是旧 slot(j−1)。满槽 birth 在此搬移前已拒绝，不覆盖最老版本。advance 只增加 active count，给每个退休槽 age+1；tick/revision 各+1。read 对全部 72-word state 逐字保留。

输入为 24-word header + 8-word controls + 72-word state；输出为 24-word header + 72-word state + 8-word credit，均 104 words / 832 B。输出 state 在 word24 开始，输入 state 在 word32 开始，信用在输出 word96 开始。输出 magic 替换，其余 header 1…23 原样回显。所有输出数据值、函数调用及潜在失败的 checked arithmetic 都出现在首次 store 之前；错误状态块只有 ret。store_word 会在各次 store 前生成偏移常量和 wrap cast，这些偏移固定为 0…824 B、均在已接纳的 832 B 前缀内，没有新的拒绝分支。store 范围仅 word0…103，不能覆盖较长 output 的尾部。

这是正常 ABI 调用中的返回/零写入合同，仍依赖有效且不重叠的宿主 buffer。它不是 crash/power-loss atomicity，也不是编译器、FFI 或非法地址行为已经经过执行验证。render_module 的静态数量门尚未实际运行，不把代码中的限制常数称为本轮测得的指令数。

## 4. wire、host 与 native 拒绝

wire 的 int64/u64 bit packing、signed two's-complement 解码与状态/输出偏移一致。bind_frame 对实际原 state bytes 生成 predecessor 身份，再对清空 frame-ID 槽的完整输入计算 frame 身份；decode 核原输入绑定、完整输出前缀和 header 回显后提取实际 576-byte state。

这些 ID 在 Core 中只核非零并回显；host 的字节身份不是来源授权、防重放或持久 owner 提交。bind_frame 有意允许结构畸形的整字输入，用于重新绑定后进入 Core 的负例；不能将 hash 不匹配而在 host 拒绝的输入计为 native 拒绝。

reject_overlap 是调用前的宿主 guard，要求整数指针/长度、无端点越界，并拒绝非空区间相交；它没有被错误包装进 f0 的状态码。workspace 长度为零，空区间不产生数据重叠。资格 runner 仍须真实调用此 guard、分列 host0 与 f0 返回、保存未修改尾部/红区和输出原件；六份源本身尚不是该 runner。

## 5. 两份 oracle 的独立范围

reference_integer.py 是完整字面整数说明：独立于 emitter，检查整个 frame/state/转移和返回码，并生成完整输出 bytes。它的 RNE 使用 Python abs/divmod 与商奇偶，而非调用生成器的 RNE 函数。

reference_fraction.py 的 nearest_even 使用有理数 floor、半格比较和下侧整数奇偶，负数路径也不复用整数 oracle 的 abs/divmod 实现。one_step 独立计算 admitted state 的迹/信用；ContinuousHistory 在精确 Fraction 上保存每个独立版本的零出生灵敏度，所有版本每原步传播，并与实际输出状态比较 2/Q 与 5/(2Q) 界。

独立性要精确表述：两者共享 wire 的常数、pack/words/signed，因此不是两个完全独立 ABI decoder；Fraction 版也不是第二份完整结构/拒绝码验证器。它提供独立数值与历史参考，整数版提供完整状态/字节参考。Fraction.one_step 仅用于已证明结构/转移有效的调用；ContinuousHistory 的注释不能替代实际前驱来源检查。

从真正 genesis 开始的实际零 birth 链才适用误差结论。资格器必须直接提取上次实际输出 state 作为下次输入，不得由 oracle 重建前驱。人工边界帧只能列为单步域/算术资格。精确参考依赖既定 b/u/g、独立新参数、固定日程和参数无关初态；不证明训练时自适应不同版本策略的损失界。

## 6. 尚未声称完成的事项

当前没有核心源码修正请求。仍待完整有限名册/runner 冻结和 root 的阶段 GO，再观察真实 Core admission、B3 编译、u32 FFI、220 f0 与6 host的原件及失败；每个计划数必须来自实际记录。未执行这些步骤，不因六份静态源码看起来一致而提前批准正式资格。

本片依旧是八槽、每槽 scalar、全保留、无截断的纯核；没有参数更新、跨版本祖先映射、生产 owner、真实任务收益或 RSI 结果。原 V1/amendment 与旧资格均保留，不修改 B1/B2 科学参数和任何 Git ref。
