# 严格三候选 USPS：最小装配与元数据复用

## 本次只准备源码

本目录没有运行装配、metadata、AST、模型、LP、USPS 解码或 Git。Root 独占正式派发。
已发表 core 来源为 47ccf051773ae2260ffc01fcd85d602884d89c4c；其 43 项资格由 Root 实际完成，本装配器不会重跑。
原 core/source、旧 USPS 49 件、strict 训练失败 H 及 retained H 均保持字节不变。

## 精确装配面

REUSE_MAP 使用已发表 core 中的完整固定 47 条映射：44 件逐字旧源 + 3 件新准入。
三项替换仅 INPUT_BINDINGS.json、execution/usps_upstream.py、source/usps_admission.py。
47 件合计 254493 字节，逐一对照旧 SOURCE_FREEZE 或当前 core SOURCE_MANIFEST 的 bytes/SHA。
没有复制旧 execution/RUNTIME_EXTRA.json 与 SOURCE_FREEZE.json；两件必须由新 metadata 在新 root 生成。
原 MECHANICAL_REFERENCES 的 19 项和母源身份不变；新的 strict 来源由新 upstream 另外核实。
所有新目录和文件 create-only，任何失败保留部分与真实 H，不覆盖、不清理、不自动重试。

固定新根：/home/qian-qi/.cache/ndu-strict-usps-retest-runtime-282018167c22-v1
科学冻结源：/home/qian-qi/.cache/ndu-strict-usps-retest-runtime-282018167c22-v1/frozen_v1
装配结果：/home/qian-qi/.cache/ndu-strict-usps-retest-runtime-282018167c22-v1/assembly_v1
装配实际产生的 SOURCE_PLAN：/home/qian-qi/.cache/ndu-strict-usps-retest-runtime-282018167c22-v1/SOURCE_PLAN.json
metadata 与科学/cache 的全部固定位置见 ASSEMBLY_CONTRACT.json；装配不会提前创建它们。

## 字节装配与关闭

assemble_once.py 仅使用标准库，先读取绑定的 map/core manifest/old freeze/PLAN，再复制 47 件。
每个输入必须为规范绝对路径、普通单硬链接、首末 inode/size/times 身份一致，完整 SHA 匹配。
每件 origin 再完整读一遍；新树完整读回一次，写 RESULT/MANIFEST 后再完整读回一次。
输入读保留/已见/完整读分别计账；输出逐写/fsync 并最终检查全部 50 件。
50 件为 47 源 + SOURCE_PLAN + assembly RESULT/MANIFEST；后继 metadata 文件不混入装配成功计数。
资格不等于本字节作业已成功，RESULT.passed 还必须结合实际 H0、完整持久 confirmed、双 EOF。

装配 H 120 秒、512 MiB、CPU100%；内部工作100秒、最终110秒。
总读预留16 MiB、写4 MiB、单文件1 MiB、输出最多50件；初始空闲512 MiB、结束保留256 MiB。
source 文件内容只复制，不执行/import/AST；未知/异常不记为科学拒绝。
stdout flush 后仍检查期限与空闲；晚失败使 H 非零，即使此前 RESULT 已写 passed。

## 唯一 metadata 的原样复用

装配真实 H0 与 SOURCE_PLAN 完整读回后，Root 填实际 plan SHA 至 METADATA_REQUEST.template.json。
复用 execution/prepare_identity.py 5300 B / 43cc59591176cbb4c5439deab8f0c2350ea29d8bfa67d89837136dccc2f3bdba。
该入口用新位置和新 47-pin plan，核完整源/旧 runtime/全部来源输入，前后相同后实际生成两件新文件。
生成前源47件；生成 RUNTIME_EXTRA 后48；生成 SOURCE_FREEZE 后49（freeze列48 payload，不列自身）。
metadata 输出独立 RESULT/MANIFEST，不混入49源，也不声称已运行科学 evaluator。
复用原 bootstrap 3404 B / 150412b59506ceeeca42a91163df70faff2ff172a41e1775a4ecc33ada473c87。
原 runtime_extra 3633 B / 7c233862337678bf0aa2d456da3ade3d40718e5e8e710a6fab1d90d56154f01c。
新 extra 必须实际采集；旧 pin 190225 B / e1a9c84ba624ec090e277ab9d1249df121efa291ea6cb862204afa1f3c614e93 仅作来源引用。
metadata H180秒、512MiB、CPU100%，固定原 venv 与 -I -S -B -X 新 cache，不新造 owner。
metadata 沿用原身份证据；不把装配器读账本冒称 metadata 全部隐式读取已逐项登记。

## 后续科学与发表

Root 全量核新49件与真实 metadata RESULT 后才发表并生成正常 ref/full-content/blob receipt。
原 bootstrap.frozen 合同要求 receipt 的 files 正好为新49件、freeze SHA、实际 normal ref H0。
如以 SOURCE_FILE_MAP 复用旧正常 Git 路径，必须同一最终 commit 逐件全字节/sha/blob 核等，不声称一个新目录副本。
当前47件除生成2件外已有实际来源，映射可在源发表时保留以减少冗余。

原 science/owner/collector、保存父复核和 PLAN 完全不改：12042 endpoints、6021 pairs、2007行×3。
科学 H1500/child1200/owner1320/final1490 秒，CPU200%，内存/输出2 GiB，初始3GiB、保留1GiB。
此处没有启动 prelaunch 或 collector。实际新科学 H0 与全部原保存门闭合后，独立后置 root 分析才能读取其 CE。
后置 root 分析有独立输入/预算和结果，不把其四门替换原三门字段，不运行外部梯度或 Armijo。
