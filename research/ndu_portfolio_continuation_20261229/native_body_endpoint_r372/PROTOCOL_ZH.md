# 固定 body endpoint 菜单、执行接口与资源

状态 SOURCE_ONLY / UNRUN。新名称 `native_body_endpoint_poll_v1`。旧 head/source/actual、tail28/40、HIA173/178 均不改、不重放。本阶段仅全文读取、写源码、元数据/哈希和 AST 检查，不 import 候选，不生成八个实际权重，也不运行 NDU/native。

## 数据与 source

唯一 base 是 accepted head AFTER model。四个入场原件：

| 名称 | 字节 | SHA256 |
|---|---:|---|
| BASE_AFTER.hcsnq | 1526 | 1f87cab3767633a8507537cd05d489c1585b2b9bdfded8023daf748b2ee6fc42 |
| FIXED_INPUTS.bin | 14112 | 25d780570c0b6ddf772a8341b6fec57b8953a03856bf6c26d6f122b774431268 |
| BASE_CAPTURE.original.json | 40226 | 01728afc43a048dda25a75d6e3ebecebd4cb23af2ad9b1f6c00f03c44b57c959 |
| native_capture | 1312880 | 24552ebf6560f165369acdf05eda340c7fe446a9d39072e5dd9a5264b54dbd02 |

前三件来自原 science/AFTER.hcsnq、INPUTS.bin、AFTER_CAPTURE.json。ELF 是原正常 CPU600 已运行的 stripped static ELF，可从原 FROZEN_INPUT_ARCHIVE 按完整输入 ZIP pin 恢复；不是新编译，也不是把大档改名。它是明确声明的已构建 native 依赖，不能称为纯数据来绕 source/执行许可。私有模型与输入字节不进入公开 source 包。

复用 `head_math.py`（6224 B/da296346…）和 `head_contract.py`（5336 B/edb35a47…）原字。原 hcsn_qvi.rs/capture.rs 完整保留。新 source 全部核 SHA/bytes 后才从已核 bytes compile/exec；拒绝已加载的同名候选模块，禁 pyc 二次读取。输入/source 首末九字段身份与已封输出逐件核验。源码、输入及新 output 必须为正常 owner 私有部署；leaf O_NOFOLLOW 与同 fd 核验不声称已防恶意并发祖先换链。

## 八个设置与固定工作

方向为周期 `+,-`、`+,+,-,-`，覆盖 i=0..75；步长 1/64、1/256；各取正负。顺序 direction0 大步正负/小步正负，然后 direction1 同序。全部八个模型在第一次新 forward 前从同一 base 生成并 create-only 保存。

header198 B 和 head 尾段 `[806,1526)` 逐字不变。每个 proposal 保存76条 old/step/new word、actual Delta、norm、changed-by-group。raw gain 不做正投影；真正 softplus positivity 仍由原 native decoder 判断。零变化、native reject、负、零和 unresolved 全保留，不调步长追正。

| 操作 | 完整正常数目 |
|---|---:|
| base + candidates | 1+8 个模型设置 |
| native 子进程 | 9，每次原 capture 处理6输入位置 |
| native forward | 54 |
| native ticks | 9×352=3168 |
| 唯一输入 | 4；6位置各权重1/6仍保留 |
| body RNE 加法 | 608 |
| joint-law 端点 | 54，gradients=False |
| P128 integer reciprocal-root bracket | 54 |
| body/head backward | 0/0 |
| 自动 adoption/覆盖原模型 | 0 |

共用一个 analytic work 字典；entry attempts 在 moments 前记，原 law/root 完成计数保留。native 内的 exp/expm1/ln1p/sqrt 等运算仍真实执行，不能将54个 integer brackets当成全部机器数学调用。native错误/缺capture时将失败部分0..6 forward记为未知范围，不记零成本；已经保存的capture/streams原字保留。rc=0而shape/source/case合同失败也标记partial-work unknown并停止。

fresh baseline capture必须与原BASE_CAPTURE逐字相等；不等则保留双方，不执行后续候选，不以旧分数替代新环境。所有候选有效后，正下界最大者只产生recommendation；没有正界也可完整完成，adopted=false。任一候选无效，不给recommendation。

## 截止与存储

source admission及收口由后续normal owner全生命周期帽覆盖。科学entry共同正常合作期限180秒；每个native child最多min(10秒,共同剩余)，不重试。Popen返回handle后，所有异常统一对自有进程组poll/必要kill/wait，再逐流close；constructor无handle则明确unknown，不自行重派。poll只证明直接child，不伪称整组quiescent。

不提高继承硬限制。normal CPU600须有真实profile回执：AS16GiB、CPU550/560、FSIZE4MiB、单核affinity、cgroup_enforced=false，不写成aggregate2GiB或CPU quota。对capture子进程另降低soft FSIZE到至多128KiB；其六例输出形状固定，正常完整JSON约40KiB。每次先为stdout/stderr/capture预留384KiB，失败前缀也计费。

ordinary24MiB，独立final reserve2MiB，单件最多4MiB。RESULT帽1536KiB、FINAL帽448KiB、最终stdout帽64KiB。STDOUT_FAILURE若能落盘，仍用剩余final reserve。正常数据不能侵占final reserve。RESULT/FINAL/最后stdout按实际pin接合；最终stdout失败或文件缺失，不能凭早期complete字段接纳。

每个完整case law独立文件保留四原子、精确均值/方差、P128括区间、risk/value端点，不只PASS。保留rational numerator/denominator最多65536bit，超限诚实失败，不改菜单。

对finite binary64 logits，全部数可写为分母2^1074、分子绝对值小于2^2098的有理数；一个正平方pair的共同分母可用4198bit上界，完整四atom共同分母整除五个pair分母的积，可用20990bit上界。variance/risk端点用43008bit保守上界。按固定15个fraction字段的实际分组计入JSON开销，case每件可用256KiB正常上界。跨四唯一输入聚合的分母可能更大，仍须通过65536bit保留门；不承诺任意finite模型均在帽内完成。

条件于保留位数门通过：54case≤13.5MiB；native三件预留总3.375MiB；8proposal按128KiB≤1MiB；8candidate summary按384KiB及BASE128KiB≤3.125MiB；ELF、固定input、9model约1.28MiB；9process receipt按8KiB约0.07MiB，总计低于24MiB。RESULT仅保summary pin、分类、gain区间与changed count，不再复制所有case/summary，因此独立1.5MiB帽不因重复证据可预见耗尽。异常hard-cap与正常形状上界分开；大异常以不完整/非零保留，不声称物理写失败时总能完成回执。

## normal wrapper尚需独立接合

本包含完整scientific CLI，尚未派发request，不能把旧head wrapper改名就当新资格。后续normal owner须独立冻结：四原件物化、完整新source、argv、实际继承profile、全生命周期600秒帽、child双流、最终独立OWNER_RESULT，并按source pins验收。

可复用已窄测V3 lifecycle结构，但旧7×2MiB archive slots不足新26MiB逻辑预算，不能原样冒用。建议固定7×4MiB ZIP_STORED slots（28MiB总帽，每件≤继承FSIZE），保全120正常输出成员。另显式声明OWNER_RESULT、CHILD.stdout、CHILD.stderr、BUILD_PROVENANCE和两个自动attestation。当前已装router的数量/profile/审批门仍由Root派发前核实；此处不宣称新wrapper已运行或资格。

## 首错与完成条件

create-only，不删除任何原件。原异常对象先保存在Errors，str失败只追加格式化错误类型；cleanup分别追加。首错之后仍独立核已读取输入、全部source和已封输出。完整成功须八候选全有效、固定计数、首错/cleanup为空、RESULT/FINAL及外层实际stdout/exit共同成功。未封部分文件及失败流必须由正常owner归档，不能只依已封列表枚举而漏掉失败文件。

本包当前只做AST/源码身份检查；新IO/lifecycle和native菜单都UNRUN。Root全文审阅后才决定正常一次执行与必要的有限异常资格，不从旧head/native/wrapper实际记录继承新菜单PASS。
