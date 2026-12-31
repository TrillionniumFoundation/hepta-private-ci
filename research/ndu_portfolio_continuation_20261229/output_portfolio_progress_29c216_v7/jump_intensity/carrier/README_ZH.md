# Jump 强度风险的有限执行载体

本包只把冻结数学库 5f052aa49352e8b82410f24f6fb1c28957ad05ca8941d69cd18356395317e99f 接到父 a3fa09fac1b5c2f6ec9dfb3b42f63e5dde58a858a4a6a5d9ba4137e594c69636 的已有有限 owner。数学库的全部28件，包括原三份 active、输入、理论与来源，逐字保留在 core/。本包未运行；root flags 仍 false，actual 仍 null。

新 task 为 ndu-jump-intensity-global-29c21622-v1。支持明确区分的 root_local_process 与现有正式 colab_private_cpu600 两条入口。相同科学源码可先由 root 在独立本地目录实际执行；本地结果不能称 Colab/HIA/native 或 CTMC 模型通过。

## 唯一数学范围

四个固定分配目标仍严格在 Delta4 上。输入不是神经模型或随机过程模拟：它把有限 mutually exclusive marks、原始强度系数、完整共同事件映射、费用、同一 critic 与预算放在一个可独立检查的目标里。目标保留 jump mean 常数以及 jump variance 的 affine 项。

四例为零jump父回归、controlled_birth、joint_fee_budget、paid_noop_beta0。六项诊断分别覆盖有效率因子的正/零/负边界、真实cojump与错误边际和、零强度支持开启、正定R仍可能出现正曲率。零/负因子只作诊断，不借此准入全局比较域。细节与精确输入都在 core/；不据本包标签扩大原定理的假设。

producer 在新进程中调用四次 solve、一次包含六项的诊断入口及八次原始输入负例 qualify。fresh reader 只导入 verify_jump_saved 与冻结的纯变异模块，不导入 jump_allocator。它验证四条完整trace、六项诊断的保存平方见证、一个cap-zero正对照，以及20个完整且非no-op的预注册负例。它没有 isqrt 或新根构造。

所有原始输入和trace都完整保留。每项负例保存完整 request JSON 字符串，含完整原始输入/原record/替换record和路径，并记录完整基础trace descriptor、物化后全records SHA和实际拒绝码。字符串封装保留故意无效的0.5/2048.0类型，不能在metadata解析时把它们改成有理字符串。基础trace只保存一份，无损base+exact patch不等于截断。

## 执行与实际准入

RUN_FINITE.py 在任何output创建前检查新的root review、完整source目录与SOURCE.zip。producer成功且全namespace/EOF/原流/receipt/source前后闭合后，owner才按root预先批准的固定规则生成reader请求。两角色顺序独立进程，没有第三次producer、自动重试或另一个科学key。

成功目录包含四个完整trace及六个独立诊断原件；reader的20个负例逐文件保存。数学完整HOLD与失败前缀不同：完整边界且精度未达可保存HOLD；字节/位宽/硬时钟/IO错误不伪造完整HOLD。没有完整基础证据或某个预注册变异源record时整轮失败，不能跳过该负例。

状态passed只表示该有限执行与保存关系成功，不保证四例都达到epsilon。root应直接读取各case的status/gap，并把真实外部exit、全stdout/stderr、原normal与调用回执连回STATE。READ_COLLECTION.py只核全部14片及每个ZIP member的完整字节；它不代替root的实际来源准入。

预算见 RESOURCE_PROFILE.json 与 RESOURCE_PROOF_ZH.md。所有新调用/记录计数是源码上界，未冒称已经运行。Clock、非退款Writer、owned child进程控制和流式ZIP主体沿父原字；变更清单与完整差分在交付中。
