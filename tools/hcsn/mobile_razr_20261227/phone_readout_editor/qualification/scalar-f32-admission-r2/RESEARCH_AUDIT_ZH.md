# 固定提交的研究增量核对

本轮读取的 main 固定在 `8065b452c18e6ae08a15252757164abd695996c0`，相对上轮固定点 `7e675161a3c9c8c3b7985389c7c63d41de622323` ahead 71 commits、behind 0。Compare 返回文件列表封顶 300；本记录是对相关原始研究、实现和 commit 元数据的有界核对，不声称逐文件审计了所有 71 次提交。

## 与当前权重编辑最相关的三个结论

### 有限程序参数修复确实增加了直接权重求解的证据

[trace_repair_r2 原 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8065b452c18e6ae08a15252757164abd695996c0/research/hcsn/stem_weight_programming_20270101/trace_repair_r2/README_ZH.md) 记录：15 个开发用例得到 4 坐标、L1=4 的子程序修改；5184 个有限列赋值中 8 个满足条件，最小成本解唯一。144 个二进制输入中 143 个保持既定输出；原 HIA 整数库冷消费 288 个有效／232 个无效／2 个错配用例零差异。54 个明确合成的两阶段工作流中，parent 完成 6、child/direct 完成 16。

这些是有限程序及其已有子程序字节的证据，不是手机 foundation 权重，不是实际 app 任务，也没有提供本手机编辑所需的新独立验证 episode。因此本轮复用其“明确参数、成本、保护域和冷消费”原则，未移植该小程序充当本地大模型。

### 新 Q77／dual-word FP32 endpoint 成功，完整事件保护失败

[实际 RUN 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8065b452c18e6ae08a15252757164abd695996c0/tools/hcsn/quadratic_readout_fp32_20270101/RUN_ZH.md) 比初版 README 更完整：实际 GitHub run `53253031833` / job `164914469752` / attempt 1，运行 49,985 个 Stem 步。dual-word FP32 满足 639 项 endpoint 约束，而 single-word 在 row 6 失败；但完整事件保护远未达到 0.01 门限，COLD RMSE 为 2075.07474956，另 767 个事件 RMSE 为 1797.776972。记录明确未采用候选。643/768 对比 parent 637/768 仍来自同一已曝光面板，不能作为独立 heldout 成绩。

该实验使用的源 FP32 参数、F64 state 和 readout 不是本机 28×71 的 ABI，也未证明手机／HIA／NPU 移植。其直接教训是：存储权重达到端点约束，不等于实际执行和保护域成立。本轮据此修复了当前手机编辑器确实存在的 F64 累加与逐步 F32 参考之间的验收缺口，而没有采用失败的 Q77 候选。

### Cell 全局 NDU owner 仍未集成

[原实现审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8065b452c18e6ae08a15252757164abd695996c0/research/ndu_portfolio_continuation_20261229/cell_global_ndu_interface_20270101/AUDIT_ZH.md) 明确当前 Cell kernel 尚无已集成 global NDU owner。新增 advisory binding／ABA 身份绑定和 20 项有限元数据测试处于 DENY_ALL 路径；实际 policy、definition、admission、owner、journal 和 cost codec 仍需有版本的集成。因此不能把 HOST 编辑入口、手机连接 health 或单组数值测试写成端到端 owner 已完成。

## 本手机实现绑定

HOST 编辑器及已发布手机原件固定读取 `68a8dec4c4c85439526cc9c0db959fda7307975e`；B1 episode 与 partial 请求引用原 `864fd4b4c658c6ce0fb780b93856d83a01509894`。本轮读取了根 AGENTS 和相关目录树；未发现本改动子树内额外 AGENTS，也未修改 Rust。

- [原 phone editor](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/68a8dec4c4c85439526cc9c0db959fda7307975e/tools/hcsn/mobile_razr_20261227/phone_readout_editor)：原解算器和 F64 验收路径保持为审阅基线；实际路径以 `SOURCE_BINDINGS.json` 为准。
- [原 027 JNI backend](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68a8dec4c4c85439526cc9c0db959fda7307975e/tools/hcsn/mobile_razr_20261227/candidates/027/native/source/htpa_backend_qnn.c) 校验原 flat 权重位模式并调用已建 bank；不能据此确定 DSP 是否 FMA／重排。
- [原 combined production builder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68a8dec4c4c85439526cc9c0db959fda7307975e/tools/hcsn/mobile_razr_20261227/grouped_htp/production/build_production.py) 引用原 package 并派生 ARM 链接参数；它没有提供实际 lsq_w10 DSP 算子的完整 Hexagon 编译契约。
- [原 B1 提取器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68a8dec4c4c85439526cc9c0db959fda7307975e/tools/hcsn/mobile_razr_20261227/candidates/027/learning-data/notes-b1-leased316/extract_leased316_b1.py) 给出 F32 输入、单独乘加舍入的参考复放。本轮对精确原系数和原 12 行样本复放，得到 336/336 位一致。

`inputs/lsq_parameters.c` 保留 910429 字节原件；从其明确的 `lsq_w10[1988]` 提取出 7952 字节小端 F32 readout，SHA-256 `936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929`。这不是新训练参数。336 个固定原样本不能证明任意新权重或所有编译选项的同舍入性；本补丁报告始终区分参考验收和真实设备资格。

## 本轮明确未改变的事实

没有新独立真实 episode，没有新增真实正例／负例，没有真实模型采用，没有 NPU 性能或功耗实测，没有后台虚拟显示器的新增 app 测试，没有清理其他会话文件，没有更新 branch ref。原 B1 数据不足以构成适用于 razr 的独立 foundation 训练；本轮交付的是可直接接入原 CLI 的新算术验收源码和完整原始资格记录。
