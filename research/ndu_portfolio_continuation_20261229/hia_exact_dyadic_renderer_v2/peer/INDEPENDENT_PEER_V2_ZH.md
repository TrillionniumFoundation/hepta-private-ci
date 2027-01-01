# HIA 双候选精确 F32 renderer V2：独立数学与源码审阅

结论：PASS_SOURCE_MATH_WITH_EXECUTION_BOUNDARIES。
最终源码13b1c85d7c5228e0a43a3e429e19c73aa51ef4bc与合同2fb658cad9fa74d419a73181dffd81acef7f0ddd
在本报告限定范围内未发现剩余必须修复项。V1 的一个失败语义错误已由 V2 合同精确修正。
本审阅者不是候选或合同作者；作者的材料没有被重标为独立审阅。
本结论不表示 Core 已准入、候选已编译/运行、安装执行路线已绑定，或机器码已全域精化。

## 1. 精确审阅对象与方法

| 对象 | 不可变身份 |
| --- | --- |
| 最终 HIA V2，45024 B /1242 L | 13b1c85d7c5228e0a43a3e429e19c73aa51ef4bc |
| 最终合同 V2，10802 B /204 L | 2fb658cad9fa74d419a73181dffd81acef7f0ddd |
| 历史 HIA V1，33783 B /934 L | b3bc202c93ba5da83c95ae73a00e4d6356d8fe5a |
| 历史合同 V1，8986 B /180 L | 32813fe42bbde7d9223d7f7bdadd1ccdba788c3e |
| 原 Python words.py，正常语义依据 | 1478ef13eba381c2cbec6a5385ba6a174ce1fe84 |
| 原 Python render.py，Work/失败范围依据 | cc47caefc564247fa2572757be9e3eaf7e47f8d5 |
| 原 renderer152 ROOT 接受 | 4c1f928171f9dd75bcd7c55096d6c352f185a429 |

全文阅读 V1、V2 三个展开组、两版合同、原 Python 两模块及必要 ABI/VM 源码。
字面段比较确认19函数中仅zero/copy/compare/add/sub五函数改变，另外14个函数完全相同；
加上模块名v1->v2，可逐字重建完整 V2。三个展开组中的10个函数段与最终源完全相同。
这种文本/哈希/计数核对没有调用 HIA assembler/parser/verifier，亦没有生成或执行 AST。
全部 AST/import/compile/candidate/reference/test/model/provider execution/ref write 计数为0。

## 2. R1：V1 的 commit 中断反例与闭合

V1 §6 声称内部失败或进程中断时 commit 必须保持0，过强。
finish 在 commit=1 的 store 后仍执行 const 和 ret；参考 VM 在每个 op/term 前计 tick，
所以 store 成功之后、正常返回之前仍可发生预算停止。原生 OS 中断也可发生在这一区间。
首次 buffer.fill 不是跨进程中断原子事务；前置拒绝则完全不触 output，可能保留旧 commit=1。
这不是数值公式错误，也不要求伪造一个可原子提交进程返回值的内存写协议。

V2 §6 已逐字确认修正：只有初始化完成后至最终提交写前保证 commit=0。
接受输出须同时具备本次确认正常返回、外层ABI status=0、Core status=0、完整本次字节、
magic/version/n/kind/count=n/commit、source/input 身份和返回后绝对截止检查。
ABI 拒绝的低32位 Core status 可以为0，故两个状态层必须分别检查。
R1 状态 CLOSED_BY_EXACT_V2；旧 V1 原文仍保留。合同§1..5与§7逐字不变。

## 3. 域、权重与稀疏乘法

把符号位去除后的原字与0x3f800000比较，恰好准入绝对值<=1的有限 binary32；
图像额外拒绝负非零，语音允许两符号，负零均准入。无 NaN/Inf 或零权重免检支路。
header 仅准入(kind,n)=(0,784)/(1,4096)，之后才计算长度和循环范围，不能利用巨大 n
触发前置乘法溢出。两完整向量域检查、精确 shape/k/padding 均先于首次 output 写入。

k的前三 limb<=B-1，末 limb<=B/2；末 limb=B/2时前三为0，等价于0<=k<=Q=2^127。
四步 Q-k 带借位减法 t=q_i+B-k_i-b 的每个中间值非负且小于2B，末 borrow 为0。
k=0、k=Q及跨 limb 借位均由同一推导覆盖；没有浮点权重归一化。

令 M<2^24、a<=126、M2^a<=2^149。四步小乘法的 carry 满足 c<=M-1（M=0单独为0），
故 k_i*M+c<=BM-1<2^56。每个 limb 都规范到32位，五个积 limb 后没有遗漏 carry。
两候选共八个32x24乘积；这只是算术结构，不能换成已测性能结论。

## 4. 高到低原地 shift5 的等价性

审阅的实现确实是高到低原地移位，而合同给出了等价的逐 limb 数学式。
设原 p0..p4 有效，其余原 limb 为0，a=32q+r。处理 j=4..0 时：
已处理 h>j 的写入地址 h+q 与 h+q+1 都大于 j，故尚未读取的 p0..pj 未被破坏。
当前 j+q 先写(pj<<r)的低32位；j+q+1已保存高一项移位后的低部，
其最低r位全为0，或在最高边界为初始0。因此 OR 当前 carry 等价于无进位相加。
r=0时 carry=0，上述论证仍成立。末尾清零0..q-1。
得到的每一目标 limb 正是基数B的完整左移；不截断低位，也不覆写尚未读取的原项。
最高写入下标q+5<=8，limb9保持0；每个 p_j<<r<2^63，不依赖移位溢出的行为。

## 5. 有号合成、舍入与误差

非负积满足 P0+P1<=Q max|Ui|<=2^276；这是相加前的界，不依靠相消。
十个32位 limb 足够，最终 carry/borrow 为0。不同符号先按高位比较再大减小。
完全相消时 dr_combine 可保留其中一方的内部 sign，但 dr_round 的零分支
无条件返回正零；最终原字符合合同，不能把辅助 sign 当作已编码的负零输出。

highest-bit 的十 limb 扫描与16/8/4/2/1测试给出 R；全零返回独立 sentinel320。
A<2^150时d=127；否则d=R-23，故127<=d<=253。两相邻 limb 足以取得至多24位商。
guard 是d-1位，sticky 是它以下的完整 OR，且仅 guard&&(sticky||odd) 增一，
与原 Python quotient/remainder ties-to-even 相同，不是二次舍入。

次正规进位至2^23直接形成最小正常数；正常进位至2^24时右移并增加R。
R=276只能来自 A=2^276，其商为2^23，故不会进到指数128；输出仍在原模态域。
原负零、相消、舍为零全部规范成正零。所有机器移位计数<64。
参考 VM 的 shl.checked 主要检查计数，值仍经过机器字 wrap；本证明另证全部实际被移位值
不会丢失高位，不能只凭 opcode 名称断言无溢出。

error_update 重新解码实际输出，构造 |Uout|*2^127，再完整求 |Aout-A|。
RNE 不反转非零符号，故该幅值差恰等于有号误差 |Uout*2^127-N|。
[-1,1]内最大相邻间隔为2^-24，半间隔给 E<=2^251；端点1不能向域外舍入。
代码核 limb8=limb9=0、limb7<=2^27；等号时继续核0..6全零，正确包含最大误差边界。
全局 max 用完整 ten-limb 比较/复制，没有只比较高 limb 或把误差填成零。

## 6. 缓冲、重叠与完整前缀

输入大小 image6340/speech32836；输出大小 image3652/speech16900，均小于单缓冲1MiB。
最后输入 load 始于len-8，低32位是末词，高32位正是四个要求为零的 padding 字节。
最后输出 read-modify-write 也恰好以四个 padding 字节收尾；高32位被原样保留。
每词都在完整域检查后渲染，写回后读取相等才增加有效词数。
[64,144)、[144,176)、[176,256)、[256,336)、[336,416)与[512,512+4n)
各自用途明确；保留区416..511及尾 padding 不被 scratch 写入。

实际 add/sub 调用的目的/源区域互不交叠；copy 是 error256 -> maximum64。
每 limb 都先读取所需两个输入再写结果；不声称这些辅助函数支持任意部分重叠。
必须以 dr_render 为唯一外部候选入口，不把内部 helper 的前置条件删掉后导出。

Hepta固定commit1865c09114f039395a7e6f9060cb10e9e8dfb91a下，
hia_agent_buffers.py 8c1074a9437d4343f0d00c36b8dc3c24c68ce2a0为两个参数建立不同外部根；
hia_native_byte_runner.py b05029de348e0b1322e66f88423c77d8a75381c8拥有独立实际缓冲副本。
hia_native_byte_abi.py 1c5e935b9544f824b1f589c36d34c8bf8a3aadce的原 policy
在 Core 前检查 extent/null/address-wrap/重叠。实际选择的安装实现仍需单独身份绑定；
这些源码规则不能认证任意裸 native 指针，或替代服务创建的真实活分配。

中断时 maximum E 可已包含当前尚未推进 count 的词；count 则只声称此前逐字读回成功的前缀。
部分 scratch、count、E 都须作为原状态保留，不能据它们补造完整返回。
已有 reference_observation 返回外部 buffer 长度/哈希，不能单凭该摘要宣称完整原字已交付。

## 7. Tick 与 Work

独立逐函数/逐循环推导见 TICK_DERIVATION_V2.md，逐块字面 op/term 清单见身份附件。
正常 dr_render<=171+2180n：image<=1709291，speech<=8929451。
连同每词一次本不应到达的内部 bad 返回额外裕量，可用171+2181n，speech<=8933547。
两个单次界都小于10M，但 image+speech 正常界合计10638742，不能称为共同10M预算。
最大调用深度4；Core没有 buffer.new。外部根、填充、封装、编译、复制/hash及运输不是免费。

这是固定上游 VM 的逻辑 tick 界；不是 native 指令数、CPU秒数、实际基准或安装worker证明。
原 Python 1024n 等 Work 单位也不是同一种计量。后续调用须继续使用同一 caller Work
预留与绝对 deadline，保留全部 native/build/transport实际费用，不能重置、回退或退费。
本核是单模态完整向量入口；image与speech两调用使用同一k及同一任务身份由外层完整绑定。
原152接口/trace并未被本稿替换；正常原字等价不等于拒绝或中断前缀完全一致。

## 8. 安装边界与剩余实际义务

ROOT随后提供的只读安装观察：checked_release artifact a-c79bc2c38b1c4d7f9705145f80a382f9，
SHA4ef11a4069ccac96b42120274667ecf6b8a038cc2fefa2a3501573f023822485，available=false。
其原因是严格release要求既有checked scalar-call或selfhost scalar owner选择。
同一manifest的selected_profile_permits_target_execution=true，whole_native_delivery_qualified=false。
这组新观察来自ROOT提供的原身份，本审阅未再次调用provider，也未冒称独立复测安装状态。
checked_release缺项只限定该严格release/adopt能力，不能据此推断普通hia_evaluate禁止。
普通有限候选验证与checked release须按实际已广告工具/profile分别绑定；不改owner配置，
不以裸native或另造入口绕过拒绝。当前buffer独立refinement仍unsupported。

必须分别保留：源码数学接受、实际Core准入、编译image身份、有限正常/拒绝回执、
完整交付、安装执行资格与全域机器精化的不同证据范围。
当前本审阅只闭合第一项，并给出有条件的ABI/VM源码依据；不声称其他项已完成。
原输出银行、同任务质量、NDU tick跳变/费用、owner权限及自然校准不由该kernel建立。
不存在通过哈希一致或8项乘法而推得全网加速、真实NDU收益或机器证明的结论。

## 9. 审阅清单

30项覆盖：冻结身份与五函数差分；原Python正常语义；raw域与负零；header/shape；
k及Q-k；四padding；写前完整准入；外部非alias；小乘法；原地移位；
符号合成；320位界；highbit零哨兵；正常舍入；次正规边界；
guard/sticky ties；输出重解码；E端点低位；最大E；固定工作区；
相邻词保留；zero/copy展开；compare/add/sub展开；ABI/Core状态；
R1晚中断闭合；逐函数tick；每调用及聚合计量；同Work边界；
严格release与ordinary区别；执行/机器证明范围。
结论只针对上列精确V2源码与合同。无新增科学调用、测试框架、runner或权限变更。
