# 优化候选原生 logits 的严格概率审计：执行前资格

这是新候选原生输出的独立只读审计，不调用原生模型、不加载参数数组、不修改权重。已保存 native arrays 的 SHA256 为 `b4d501a82b91a4bab20cafa9c898bf15f5b32c1164354954bfc72e149e5b767c`，其中 candidate_logits 原始 F32 数组 SHA256 为 `1f100e812a6bf4b4ac9d55511705a9a1f8119eb20e99a1614c9bbe70f28be61a`。实际只解码 candidate_logits 与原输入 target_slots 两个数组。

## 算法与复用

严格算法核心 `native_probability_core.py` 的 SHA256 保持 `42910e77f792efb4fd58ea82c6be95989be87309bf2ecccc4dfea756d5ce9f60`，operator 保持修正 stdin 二进制接口后、已运行验证的 `912110a6defb6f990f75442151d764bf9f05cfe4cf63a800cf8078b2986b613d`。不重跑之前的 31 项数学/API 资格，引用其既有完整回执。

F32 logits 经精确可表示的 binary64 promotion 再转有理数；目标必须严格大于其它六项。每个差 x 属于 (0,64]，减半到不超过 1/2，以精确交错 Taylor S33/S32 包住 exp(-x)，每次平方以 128 bit dyadic 向外舍入。所有 canonical Fraction 分子/分母采用 8192 bit 上限，随后按正确方向倒数得到实数 softmax 上下界。界针对已保存 F32 输出被视为精确数值时的实数 softmax，不等于完整浮点网络的解析误差界。

## 新适配层

新 runner 保留原文件快照、NPZ 安全读取、两个数组精确解码、promotion、数学计算、失败 trace、源前后身份检查和成本路径。新增 metadata 绑定把六份完整文件串起来：保存数组、原输入、原生结果、实际参数 manifest、原生 operator 回执和原生协议。它拒绝错误候选/父身份、十字段记录、原生源身份、原生协议、数组归档、返回码、timeout、自动重试以及 started/returned/verified 不是各 6 的记录。原生结果六组 baseline 已逐位通过且十个 applied fields 全匹配，是这次审计的固定父证据。

## 资格真实记录

首次新资格共有 15 API + 2 CLI = 17 个用例，16 个通过。并列最大值拒绝用例的预期 completed exponent 计数写错：第三组的 target 在 slot 2，tie 在 slot 3，处理到 tie 前已完成第三组的 slot 0、1 两项，因此总计应为 14，不是前两组的 12。算法已正确拒绝；错误位于测试计数断言。原失败测试源码、完整回执与成本保留。

修正版只改测试的该断言、在断言前保存 trace、以及允许只执行这一个修复用例。数学核心、runner、operator 均未修改。单独补跑 1/1 通过，观察到 groups completed 2、exp completed 14，失败 trace 和先前工作量完整。旧十六个已通过用例没有重跑。资格合并记录因此是 17/17 个不同用例拥有通过证据、实际用例执行 18 次，不能描述为第一轮 17/17 全通过。

两个 CLI 用例经过真实 operator → runner main → sys.stdin.buffer，分别验证成功和输入 SHA 拒绝。其所有数据均为合成小数组。整个资格阶段真实研究 NPZ 解码 0，真实概率审计 0，模型前向 0。

首次资格 operator wall 1.487926605 秒，child CPU user/system 1.094061/0.262859 秒，peak RSS 26,400 KiB。单修复资格 operator wall 0.320948548 秒，CPU 0.245851/0.055958 秒，peak RSS 25,884 KiB。内层 case 计时是这些外层的子区间，不重复相加。

## 实际执行计划

新协议、源、操作请求和原件身份都已封存。实际只读审计计划恰好一次，1 CPU 亲和、512 MiB 地址空间上限、CPU 30 秒、operator wall 40 秒。先由 root 审核冻结内容，再执行；任何失败保留原件、partial counts 和实际成本，不自动重试。六组仍是三个已暴露样本的两种排列，不属于持出泛化检验。

原始 native 数据已在单独的原生结果 Library 文件中保存，本资格包仅存源码、协议、测试与其身份引用，不重复读取或重新构造候选。
