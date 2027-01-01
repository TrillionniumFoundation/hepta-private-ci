# joint76 native88 入口独立静态终审 V1

## 结论与实际范围

对固定 tree `a1d1594c72722d6c814f6f1b5180edac5e391420` 的全部 21 件、175203 B 文本作完整源码/协议审阅，并逐件计算 UTF-8 bytes 与 SHA256。20 个被 freeze 绑定的文件全部匹配；freeze 自身为 2989 B、SHA256 `d3ae179f84a937f5254d9ac7fcb1c630294ca61269b886b199421af687cd87d5`。本轮未发现阻挡固定入口由 Root 作一次独立执行准入的数学、接口或生命周期错误。没有要求修改这版冻结源，也没有建议增加资格套件。

本结论是静态审阅：0 源码 import/AST、0 Python/进程执行、0 NPZ/模型/实际 capsule 解码、0 前向、0 RNE/求解、0 测试/资格、0 provider 请求。没有检查当前资产是否齐备或运行环境是否符合锁定版本。PREPARATION_STATUS 的历史可用性记录不能当作当前 readiness；只有后续真实准入可确定该事实。

本报告只写入未引用 Git payload，不创建 commit 或修改 ref。全部 21 件的完整 blob/bytes/SHA 与阅读分类见 REVIEW_IDENTITIES_V1.json。仓库为 TrillionniumFoundation/hepta-private-ci；来源树和原作者身份保留，审阅者不把该源码或既有科学结果归为本轮实测。

## 1. 来源与 producer→consumer 接线

核心新源身份：

| 文件 | bytes | SHA256 |
| --- | ---: | --- |
| joint_native_inputs.py | 12341 | d95371f36a4dae41d71ed5fd3fdaa90a8e93bd5ace5c580b8c74135bc4373b61 |
| joint_native_driver.py | 26377 | c339064f5fc4503f94971b3be67fd80755bd9d8491e2d8e082853d33948a2969 |
| joint_native_outer.py | 20047 | 81ac59969922a972a78b30c210f7c5e400f982cfb7bbd2a9d7da07a06239eec9 |
| PROTOCOL_V1.json | 4769 | ee74529f5ba07e5efd10846818a1bc32fe73c8a684c4fd1bd2a9ac3d96c55689 |

已对照原 run_kl_comparison、kl_metadata、kl_io 的写出位置：新消费者使用的 parent_parameter_state、checkpoint_file_identity_before/after、tokenizer_partial_inputs、native_stage_artifacts、forward_records 的 key、dtype/shape/bytes/SHA 结构与生产代码一致。旧两个协议和旧 runner/kl_metadata 是来源说明，不由新 driver 调用；不能把它们的 152 次旧实验预算、tokenizer/候选构造或“新样本未拟合”标签移植给此次运行。

九个输入全部按固定长度/SHA读入并校验，才 import 数值库。model 原字节会在这一 metadata 阶段实际读过，随后 load_file 还会读取；“尚未初始化模型”不能写成“未读取权重文件”。新源码对输入、源和 manifest 的 instrumented read 在 read 返回后、with 退出前累加 returned/bytes，close 失败不会抹去已经返回的字节。

输入 manifest 只指定既有原件的 canonical absolute path，不改变 protocol pins。缺原件、错误身份、76 个父状态/旧 operator/存储 receipt 不一致会拒绝，不进行下载、安装、基线前向或重构来补缺。

新候选1536 B固定 SHA为 `3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7`。storage receipt 和 terminal 必须完成、无错误、源前后相同、candidate 输出与 Schur witness pin一致。这里只验证该继承链的代码；本轮没有读取那些实际输入，未重新证明 Schur 或存储算术结论。

## 2. 唯一旧父 NPZ 与数组接线

原 PARENT_NEW32.npz固定为6456106 B、SHA `1d771654b9207b8e17618354ee55a37243167324dc8c0dd7f64f20110da6e112`。driver先对内存中的同一原字节作 ZIP roster/layout检查，再作一次 np.load，按固定顺序读取 call_ids/hidden/logits各一次。前者不是第二次数值数组解码；它仍有真实解析成本。

每数组均核原 producer 记录的 shape/dtype/raw bytes/SHA，核 C 连续及有限；随后核 call_ids 顺序和32行 hidden/logits SHA与原 forward_records。不由概率摘要反推父 logits。使用标准 ZipFile/NumPy解析及固定 whole-file identity，不声称这是新独立实现的恶意 ZIP/NPY 全格式验证器。

old capsule 为26296 B既有8段布局，与后来42008 B的研究复用 capsule不是同一对象。新 driver只将本次需要的4份 old F32段和候选创建为视图；row_ids、全部段 offsets/length/SHA在 stdlib admission中验证。两份旧 hidden逐行SHA继续核对。prior_npz_decodes_completed 表示数组读取阶段完成，后续行身份门仍可能失败；不得把该计数当成所有来源验证已完成。

## 3. 真实四阶段预算

| 阶段 | 调用上限 | 输入位置上限 | 来源/门 |
| --- | ---: | ---: | --- |
| teacher | 12 | 120 | 同一目标前缀，hidden位一致、outside SHA、全词表margin≥1 |
| old32 | 32 | 210 | 旧开发保护，cached三logits与完整outside SHA |
| exposed32 | 32 | 230 | 已暴露开发保护，真实父 full logits/hidden |
| free | 12 | 120 | 4条实际argmax递归，每条≤3步，EOS=0 |
| 合计 | 88 | 680 | 一个已存在的联合候选 |

旧 evaluator 的宽上限是152次及六标签；新 call 包装在任何 evaluator调用之前额外锁定四标签、总88次/680位置和各 stage cap。两个旧 baseline标签的 attempted 必须为0。

teacher 的12个前缀长度和120，等于四个prompt长度和乘3再加12，因此prompt长度和36。四条最多三步的 free 序列处理位置总和最多120，得到680；这不是逐token FLOP计数。自由序列提前EOS时实测可以少于88。外层要求76个固定前缀加4至12个实际free调用、四序列完整记录及阶段 attempted/invoked/returned/validated一致，不把“少于最大值”自动视为成功。

reserved位置在 evaluator入口计数，invoked/returned/validated位置从逐次record分别求和。一次调用事件写失败可以已有 reserved而没有模型invocation；数值返回也不等于schema/hidden验证通过。新字段没有把这几类工作混合。

free使用实际argmax追加token；只有tuple(input_ids)精确匹配时才引用对应teacher hidden，否则 expected_h=None。不存在给偏离目标的前缀强套另一条hidden的接线。其他stop规则、缓存、sampling或logit processor均未引入。

## 4. 模型、参数与接受门

模型按固定config一次初始化、CPU F32/eager、一次safetensors加载、一次strict copy；软件须与 SOFTWARE_LOCK逐值相同并为little-endian，单线程/确定性门保持。本文没有验证该运行环境当前存在。

实际输出层必须同时等于get_output_embeddings、model.lm_head及schema helper返回的模块；无bias、形状50304×128，且与输入embedding不共享storage。完整父head SHA、三个父行位值和全部76状态字段须相同。一次index_copy只安装固定行0/2502/4797；安装后核全head为预期替换、其余字段不变，所有前向后再核完整状态。

finally复制回父完整head并核76字段。parent_restore_completed仅表示copy返回，parent_restored_bitwise才表示最终状态匹配；后者是completed的必要条件。失败恢复、source/input post-check或capture cleanup均不能生成完成结果。

logits_metrics从实际F32全词表取argmax及best competitor，再以F32到Python float的精确提升构造Fraction差。不是F32减法后的rounded gap。full和3行+outside最大值压缩gap还要求精确一致。原生teacher门为margin≥1。

旧32先核完整outside SHA；新32直接比较全部outside原字节。之后三编辑坐标逐个作精确dyadic差，最大绝对差≤1/5000且全词表argmax不变才通过保护。附加oscillation²/8是这几个实际有限logits在outside不变后、温度1的逐点KL上界，不是总体/序列保留证明或原生softmax区间求值。本 driver没有调用 approximate_summary/four_mass_kl；它们虽随原模块保留，不能记为此次已做概率计算。

teacher、两组保护、四条含EOS递归门全部为真才scientific_gates_passed。完整运行且门为false仍可成为 completed_with_failed_scientific_gates 的真实负结果；外层accepted_scientific_terminal不是“候选通过全部科学门”的同义词。要看单独的科学布尔值。

## 5. 生命周期、费用与资源

outer用一次Popen(start_new_session=True)启动同一解释器 -I -B；官方数值库从既定site加载，父入口使用-I -B -S。源代码没有新provider plan/execute、额外worker或自动重试。

child CPU450/460 s、AS8 GiB、wall480 s、1 CPU affinity、nice≥15、FSIZE32 MiB、NOFILE128。父CPU500/510 s及550 s alarm；480 s从Popen前开始，普通wait4终态返回后再检查deadline。阻塞的Popen还受550 s父alarm限制，不能因此保证480 s时刻已经中断或取得handle。

原5292 B cleanup（SHA68fb08f9…）逐字复用。known handle被kill/reap最多5 s；已收到wait4终态时不重复等待。Popen attempted而没有handle时，新outer在finalize_cost之后明确覆盖为terminal_unknown、complete_child_cost_available=false、CPU/RSS=null，没有沿用旧helper的None分支误判零工作。正常wait4的user/system/RSS与observed_reaped观察保留；后续验收失败不抹去已经观测成本。

child内部cost截止最终JSON序列化/stdout/退出前，完整child成本由父wait4提供。父自身CPU、RSS及main起wall另列；不把两个RSS相加称单进程峰值。Python instrumentation不是物理磁盘/网络字节计数，第三方库内部读、源码sha helper读和模型state原始内存hash另有边界；whole CPU/wall承担这些实际开销。

四个stage最多17752768 B raw payload，加4×698 B得到17755560 B NPZ上界。总artifact≤24 MiB并为最终receipt预留65536 B，文件数≤24；stdout/stderr各有256 KiB/1 MiB门。实现的1.5 MiB metadata计数包括events/JSON与receipt预留，但排除native.stdout/native.stderr；两日志仍计24 MiB总量和各自上限。不能把旧reference-only EXECUTION_PROTOCOL中“所有logs计metadata”的旧规则当作此新outer已经实施。

较小output/aggregate caps是轮询和最后准入门，不是OS即时写入限额；FSIZE的OS上限仍32 MiB。越界可能短暂发生，随后拒绝并保留部分文件。source/manifest后验、完整output inventory和child-result第二次身份读取都在最终completed门之前。输出write/fsync、stdout flush失败或进程级硬终止不能被解释为科学完成。

## 6. 仍然没有被静态审阅替代的事实

这次门针对固定一个候选、12目标前缀、64已暴露开发保护和4条有限greedy链。它不是新的holdout、一般知识保持、全分布风险或全权重识别实验。不能把未来native结果与先前“固定hidden的stored-real等式/保护”混为同一个计算对象。

现有schema loader明确不独立遍历所有tensor作finite证明、不复写safetensors header parser；Python audit hook也不是第三方native库/OS网络隔离证明。源码固定、正常runtime可信与最终身份检查是本入口的适用前提。没有据静态审阅扩充这些主张。

必改项：本轮没有发现。后续仅由Root绑定真实资产/环境/host和一次执行准入；缺原件就失败，不能改pin、补基线前向、回放旧suite或用新实验掩盖缺失。

## 来源定位

- 新源码/协议/全部身份：[固定源树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a1d1594c72722d6c814f6f1b5180edac5e391420)。
- 历史来源固定commit：`cd22ed74ebb6943f146a3e62225a9d8e825d9a96`；11件复用的逐blob映射由SOURCE_REUSE_V1给出并与当前freeze比对。
- 原生结果/存储receipt/checkpoint/NPZ当前仅为协议中的待准入pin；本审阅未读取其实际字节。
