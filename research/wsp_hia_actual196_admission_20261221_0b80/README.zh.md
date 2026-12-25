# 实际 196 参数的 HIA 字与边界准入：已完成原生执行与独立读回

日期：2026-12-21（America/New_York）。本目录保存实际 Hepta Neuron 196-head 联合候选的 HIA 资格事件。对应科学比较已发表于 [ee71992b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ee71992b317f7af6de27b6fd554d91e5303804c3)；精确 QP 检查发表于 [e4873152](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e487315222cf4c4400308b0c27ab33eb4a667676)。

## 1. 已完成的结果

对实际父/联合候选全部 196 个 F64 参数分别构造字检查与文件边界检查。每个核有 196 个固定输入，baseline 与 candidate 是同一实现，warmup=0、repetitions=1。两核合计 **784 次实际 native 调用和 784 次参考 VM 调用**；所有预期拒绝码均为 0，完整逐例回读没有差异。

| 项目 | F64 字核 | F64 范围核 |
| --- | ---: | ---: |
| 原始参数用例 | 196 | 196 |
| Core 操作 | 17 | 43 |
| baseline+candidate native 次数 | 392 | 392 |
| baseline+candidate VM 次数 | 392 | 392 |
| 独立解码机器指令 | 147 | 255 |
| 独立模型终末路径 | 8 | 16 |
| 符号机器步骤 | 339 | 769 |
| 最大观察栈字节 | 376 | 584 |

这项结果闭合的是具体输入绑定、解释执行与机器码返回行为的资格。原 305 例科学比较的七个候选仍未通过严格收益和尾部风险要求，不能由此把联合候选升级为可部署模型。

## 2. 实际权重身份

原始科学 safetensors 为 1968 字节，header 结束于偏移 400。network.w2 是 F64[4,48]，数据区 1536 字节；network.b2 是 F64[4]，数据区 32 字节。49 列数学视图每行的第 49 项是 bias；本核逐项检查该映射，未将 row-major 192 个 W2 数字与交错 bias 混淆。

| 科学原件 | SHA-256 |
| --- | --- |
| 父 HEAD196.safetensors | 05ba53e319dc0bec062edb0dd69738d6717a3ff67f7a13823635428c14cb222b |
| 联合 HEAD196.safetensors | c1a287f663206dd3a59cafaef04d9b9b9347946e72d238542bdd3795087a4f4c |
| 父 THETA49.f64le | 97999769775dcd1eb7c37e498500bcaf377a12d472343be36c718dc8124060c8 |
| 联合 THETA49.f64le | b242da13ff2d90384bd3ac209a309dcefe7ae5190c341f6141730a7986f4b075 |

word.workload.json 绑定每个原 F64 字的两半以及目标字；extent.workload.json 绑定声明的 2040 字节派生视图、header end=472、张量起点、长度和各元素索引。完整参数载荷来自上述已保存科学原件，无新拟合、forward、Actor、DP 或样本选择。

## 3. Core、object 与实际 ELF

| 核 | candidate Core SHA-256 | 最终 ELF SHA-256 |
| --- | --- | --- |
| word | 7bed9384ff415562516c025f1372da4a2fc40bdf2faa02997b08bbfc15e01216 | 7f489da5c92ad40f16db4c47f78e876bb92f208433a5a16570c8dc499b81b3db |
| extent | cc9a168eed83ab9047bebe518b814ec04882411cbea34322f19c1e5bcf6dade8 | 5ae01fa8c3a341dd02774729def15198c6e1d6083455825ebc174412fb53f015 |

两份 ELF 各 13728 字节。对应 object SHA 分别为 eb568758dd3f02798182780bb5f307797caa5c4983f3f108a5565f3d90df6c24、b5c9a9110d353d8ca438a517d0603964dccb5eb03ceb52e68f82ddb177853995。

独立 native 检查器直接约束已保留的 Core、object 和最终 ELF，没有重新调用生产者来冒充独立核验。每核保留 5 个 SMT 查询与结果：调用前提非空为 SAT；反例、内存边界、SysV 保存状态和终止关系检查为 UNSAT。完整来源见 retained 下的 build_receipt、native_verification、refinement_evidence 及查询原文。

## 4. 证明的明确范围

服务 catalog 为 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。采用已发现的 unsigned scalar、无环、单函数 x86-64 子集；本事件没有 borrowed/foreign 参数。

该独立模型覆盖声明域内的全输入返回/abort、所建模的内存范围、SysV 被调用者状态和终止关系，依赖记录的 caller/loader、Python 检查器及 Z3 前提。操作上限 64、ABI 参数词上限 6、blocks 上限 16、Core paths 上限 1024、machine paths 上限 4096、合计机器步骤上限 65536、text 上限 64KiB、stack 上限 16KiB。

它不是整个 HIA 语言、完整硬件 ISA、文件解析器、模型行为或生产运行时的证明。本事件 baseline=candidate；不能把它解释为程序优化或速度提升。

## 5. 原始失败、离线恢复与读回

首次 native verification 请求遗漏正式 base_program 字段，接口在执行前拒绝。原请求/拒绝完整保存在 LIVE_REQUESTS_AND_RECEIPTS.json；修正请求没有重复一次已开始的执行。

原本地工作区后来离线。恢复时从保留的 HIA 工件和已归档科学文件按原 SHA 读取，未重跑 HIA、模型或优化器。六份 RECOVERY_BATCH 清单保留 41 个恢复对象的原字核对。

保存工件审计也保留了两次具体 schema 错误：v1 把 traps 的空列表当成空对象；v2 把 future_execution_count 的字符串 "0" 当成整数 0。修正后的 audit_saved_v3.py 检查所有原生/VM 逐例结果、权重字、输入参数、上下文、构建及证明引用。两次失败没有删去，也没有新 HIA 执行。

**旧本地 AXIS_BINDING 完整文件和旧派生 header 原字未恢复。** 已恢复的原始 196 个参数及 workload 参数与科学原件完全一致，但这不能代替旧派生文件完整身份。SAVED_AUDIT_RESULT_V3.json 保留 original_axis_binding_byte_recovered=false 和 original_derived_full_header_not_recovered_in_this_audit=true。后续重新生成 header 的 native F64 文件事务属于明确的新派生视图事件，必须有不同完整文件 SHA 和单独记录。

## 6. 时间与成本

| 记录量 | word | extent |
| --- | ---: | ---: |
| context tool wall，evaluation 前 | 1.304990531 s | 1.885687713 s |
| evaluation 至 report | 3.007505169 s | 4.034316634 s |
| 其中 native child wall | 0.222259365 s | 0.224021911 s |
| 独立 refinement 记录 | 0.209750797 s | 0.725013997 s |

native child 和证明时间不能再无条件加到已包含它们的父级时间。全局另有 205.34976453 秒未分配 discovery/read wall，它不是本事件独占成本。外部模型、发现与完整研究成本仍不齐备，full_search_cost_complete=false；没有货币净收益或生产 NDU 通过的结论。

恢复后的 v3 保存审计为约 0.012912474 CPU 秒、0.012915578 wall 秒，峰值 RSS 25984 KiB。该审计的新增 native/model/fit 次数均为 0。

## 7. 文件与复核

- word.hia、extent.hia 和对应原 Core：输入源码。
- 两份 workload：完整 196 参数固定用例，不做去重或挑选。
- LIVE_REQUESTS_AND_RECEIPTS.json：正式原请求、受理、等待、完成和执行前拒绝。
- retained：实际 Core、object、ELF、独立验证、全部 measurements 与成本台账。
- audit_saved.py、audit_saved_v2.py、audit_saved_v3.py：两次失败版本及完成版本。
- SAVED_AUDIT_RESULT_V3.json：独立回读结论和明确保留的缺口。
- PUBLIC_FILE_MANIFEST.json：发布前原字清单。

复核应使用保存文件；不要把再次 evaluate 当作原事件回执。此目录没有 adopt 或生产文件修改。运行时的 F64 双张量 patch/restore 与科学候选采纳各有单独的通过条件。
