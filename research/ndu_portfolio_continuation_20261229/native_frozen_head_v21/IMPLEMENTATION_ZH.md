# R371 实现合同与可审运行入口

## 已完成与未执行

本包给出完整证明、固定菜单、精确有理参考、原生端点捕获器和一次固定更新入口。状态 SOURCE_ONLY：作者未执行 Python 候选、Rust 编译、native forward/backward、head 更新或新求根。当前本地环境 offline，故没有新 AST/编译检查回执。源码存在于不可变 Git 和完整包；不得把 V8 文本误记成已落盘文件。

## 唯一模型与六输入

trained_raw.hcsnq 的 1526 字节及两份输入文件在 HEAD_MENU.json 和 head_contract.py 中固定 bytes/SHA256。前 198 字节是完整 header，接 166 个 little-endian f64；前 76 参数与 header 一共 806 字节，更新后必须逐 bit 相同。最后 720 字节恰是 90 维 native head。

原 whole-curve 六 base 来自三套模型，不能直接拼接为单一 90 维 theta。本包改为同一个 trained_raw 模型读取六份固定输入内容。development sample 0/1494 各重复两次；teacher 文件仅提取两条输入。全部目标人为预冻结为 (0,0)。原分类标签、golden logits、golden state 和 teacher 参数不用于新 payoff 或梯度。

## 文件与职责

- head_math.py：精确 f32/f64 提升、有限 binary64 RNE、带符号零的两算子、十 raw logits 的完整 shared-latent law 一阶导数、固定倒根区间。
- head_contract.py：固定输入提取和位身份、单模型/完整参数身份、前 806 字节冻结、六输入与 features 两端一致。
- head_certificate.py：精确基点真实梯度区间、唯一 1/128 梯度步、完整 actual Delta、operator L、两端 epsilon 和严格接受下界。
- capture.rs：只调用原 Model::forward，保存全部输入/166参数/8features/10logits 的 raw words；失败保留每 case。它不计算 NDU 或更新。
- head_negatives.py：16 个明确的保存数据合同拒绝，禁止追加 forward 来修补失败。
- run_head.py：先核全部源码、固定 fixture、外部已建 binary 和 build receipt 的 bytes/pins；再运行 before capture、唯一提议、after capture、精确资格。所有科学产物 create-only。

## 正常构建和执行

hcsn_qvi.rs 是原生产源，完整包给出精确副本便于审核；普通 Git 提交不再复制该 541 行文件。正常构建时根据 UPSTREAM_PINS.json 将已核原件放入隔离 stage，与 capture.rs 同目录。所有 SOURCE_PINS.json 成员都在 stage 中。禁止修改生产前向式。

标准无新依赖构建命令为 rustc --edition=2021 -O capture.rs -o head_capture。若正常 Colab 没有 rustc，可按 Root 已采用的正常静态构建路线使用相同源码和已有 musl target；构建来源、完整 stdout/stderr、binary pin 必须另真实保全。本文没有执行这条命令。

执行入口为 python3 -I -B run_head.py --execute-reviewed-head-menu，并提供 source-root、SOURCE_PINS 的 bytes/SHA256、fixtures、native-binary 的 bytes/SHA256、真实 build-receipt 的 bytes/SHA256、全新 output 目录。所有参数名在入口 argparse 完整列出。private build receipt 只保存其 pin；候选不据 receipt 自称独立编译或正常 provider 资格。

明确开关只允许 Root 在全文审阅、正常资源/源码身份接合后执行一次。现有正常 provider gate 未闭合时，本包不擅自选择替代资源或开始本地科学。

## 完整产物与固定成本

成功路径保留 INPUTS.bin、BEFORE.hcsnq、AFTER.hcsnq、两个完整 CAPTURE.json 及各 stdout/stderr、BASE_GRADIENT.json、UPDATE_OPERATIONS.json、CERTIFICATE.json、16 行 NEGATIVES.jsonl、RESULT.json。根式、mu/v、一阶项、全部90坐标 ghat/e/Delta、逐输入 cfeat/epsilon 均在完整原件中，不只存 PASS。

正常完整预算：12 forwards、704 ticks、24 次有限 law 计算（其中6含解析一阶）、24 次固定精度整数倒根 bracket。一次 head 梯度更新不是完整 body/encoder 训练。所有失败保留，step/labels/模型不变，不自动重派。

单 artifact 上限4MiB，总12MiB，有理数单整数上限262144 bits。source、fixtures、binary 和 receipt 均检查前后身份。计数仅在实际完整运行后能作为事实；失败时未完成/部分未知明确保留。

## 证明对象与失败边界

native-logit objective 使用捕获 f64 logits 的精确实提升加数学 square-positive joint law。它不自动覆盖另外的浮点概率归一、抽样、实际多模态 decoder 或部署成本；若有这些步骤，另扣两端目标误差。

强制实际 f64 Delta，不使用拟议 real step；强制实际 cfeat，不无条件写 c<=9；强制同一个模型与固定 features。只有 B_native>0 且完整身份/负例通过才接受。point NDU 区间只作额外一致性检查，不能反向回填整段 L 或训练误差。

HIA adapter 可直接接受 UPDATE_OPERATIONS.json 的 g64/old/alpha words，按每坐标乘、加各一次对比 new words；S23 继续用未舍入有理 ghat/e。HIA 编译器锁、raw gate 与正常实际资格属于另一条明确接口，不由本源码包宣布闭合。

当前owner为v2：finally逐项保留全部输入/输出身份和原失败，普通数据11MiB加最终RESULT1MiB预留；详见OWNER_V2_ADDENDUM_ZH.md。原数学证明和v1 source-only包不改。

owner v2.1 是后续失败保存窄修正：完整 AFTER 的计数来自成功读回的 seal，部分/未知状态另列；RESULT 最终写入/读回异常时保留原失败与新增最终错误并以有界 stdout 退出非零。原1MiB预留细分为960KiB RESULT和64KiB应急stdout，含该应急输出仍不超过总12MiB；HEAD_MENU 的科学部分和原v2完整字节不改。详见 OWNER_V21_ADDENDUM_ZH.md。
