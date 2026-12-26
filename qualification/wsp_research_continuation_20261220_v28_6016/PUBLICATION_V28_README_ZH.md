# WSP 续接交付 v28：量化稳健点、独立质量审阅与原生输入来源

日期：2026-12-20。主报告 Library v28，222,097 字节，SHA256 c55e08fc162f51a2da2c044976208fb67c8509a66ffcd2b45f0a01e6251bd4cf。本文对应本次已完成结果；后续正在执行的独立原生及 Belief 请求以各自原始终态为准。

## 实质结果

| 问题 | 已完成事实 | 仍需验证 |
| --- | --- | --- |
| 旧 F64 成功点直接转 F32 失败 | 原 7 条负比较保留；并行一次量化稳健 LP 产生唯一 F32 可表示点，通过原 36,364 条精确门及原 Actor/价值验证 | 实际原生算术和新环境 |
| 原成功点的 Fresh16 质量 | F64 accepted_lp 确实进入冻结四臂；全部根相对 reference/R3 不变，局部状态改善，IID 相对 parent 退化保留 | 稳定根收益提升与匹配预算训练对照 |
| 原生迁移输入来源 | 33 世界、13,452 状态、8,202 组的完整 H/mask/世界顺序映射通过 | 原生全部动作与已接受动作相同 |
| F64 原生参数编辑 | 独立 F64 头、typed patch 和事务核心源码已在 hepta-runtime 发布并全文静审 | 冻结 27 用例实际资格与真实 owner 发布 |
| Colab 正常阶段检查 | 14 源正常版本 CAS 登记及两项实际 stage-inspect 完成 | 原 runtime 已消失，两个原科学结果仍未知；未来事件回执需持续完善 |

## 量化结果及实际成本

[87928fb 的原实现与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/87928fb77bf39317b7ffb37c2059b89ae47bed71/qualification/wsp_q147_quantization_robust_lp_20261220_4e1f_r1)先在固定域中计算 RN32 误差上界，再收紧比较与参数盒。一次 HiGHS dual simplex、931 次迭代，得到唯一模型 SHA256 57645267cdc92df5504804a9bfde44fe4debc46688fd70a45c58b8c591624156。19,959 比较、16,404 trust 和原半径全部精确通过；13,452 次原 F64 Actor 与 66 个 law DAG 通过。保存动作和值与旧 F64 成功点全同，收益仍属于原 33 个已曝光世界。相对 reference 的 20 条改善 state-law 是 10 个状态、5 个世界；改善的两个 root-law 属于同一个世界。

该事件实际 CPU 30.856872438 秒、wall 31.48281064999901 秒。未舍入点全部稳健行的精确验收仍为 false；最终存储候选的原 exact/Actor/DAG 才是本次成功依据。根恢复 186 成员完整私包并核对 184 份原 manifest 文件，未重复科学执行。

## Fresh16 的独立结论

原四臂包含确切 F64 成功点 326b49f09f9703e3d15744550abaa09258159da21b1cbb47934777b201d49588，不包含之后的量化点。16 新模拟世界为 IID/OOD 各 8；相对 reference/R3 的全部 32 条 world-law 根差精确为零。唯一局部改变来自一个 OOD 世界的两个状态，不能当四个独立成功。

三编辑臂相对 parent 的 IID learned/independent 平均根差为 −0.048320486593／−0.044610664114，OOD 为 +0.004236880998／+0.005540177572。协议没有规定部署域混合权重，故不任意合并成全局收益。原 quality_admission=false 保持。每域 n=8，状态和 law 不构成额外独立样本。此次审阅新增 Actor/DP/RNG/优化器 0。

这些 Fresh16 结果现已曝光，后续方法不能把同一批世界再次标记为未见检验；当前 B49 科学输入和参数在审阅前已冻结，没有使用该结果调整。

## 原生与控制路径

[F64 源码 a9eac32d](https://github.com/TrillionniumFoundation/hepta-runtime/tree/a9eac32d759048370d84f298e88865252ab2199e/experiments/weight/hia_f64_q147_bridge_20261220_v1/source_preparation_v1)直接处理 F64 原字；回滚保留完整原 gzip，不能用重新压缩代替原件恢复。实际新点迁移优先评估现有合格 F32 参数→F64 顺序头和 argmax，以固定七批验证，避免重复构建或 DP。此文件形成时仅记录已完成源级准备和输入映射，不提前宣称在途原生门通过。

Colab 只读控制版本已经正常安装。两项原任务检查都返回 fixed_cloud_runtime_no_longer_exists，远端对象读取 0，原科学 unknown 不变。本次发布保留完整 14 源及实际功能/安装/观察证据；原未知任务未重投、未释放、未改账本。

## 复核入口

主报告新增 8.42–8.44、9.6–9.7 与 10.4 节。Git 包含源码、证明、冻结协议、保存结果的独立审阅及实际回执；模型、矩阵与完整原始输出按已核实 Library 身份保全。

- 量化完整结果：Library libfile_fde3_f-e4f406a3b67c81918843ef5a7273e634_8da960a3c0b48191a74898256d846263。
- Fresh16 独立审阅完整包：Library libfile_fde3_f-3781096db9808191bc209b26439487f6_8da960a3c0b48191a74898256d846263。
- 原 13,452 映射核验：Library libfile_fde3_f-d59dd8f52718819190b2b3b384712ff8_8da960a3c0b48191a74898256d846263。
- Colab 安装及实际观察完整包：Library libfile_fde3_f-a482ef4f03788191a59ce8f0e351c979_8da960a3c0b48191a74898256d846263。

Pocket4 最新完整观测仍是 11:53 纽约时间的权重未变、0 训练运行；未来窗口与内存准入待实际满足。Fit53 研究候选的改善没有写成 Pocket4 当前交易模型或未来市场收益提高。
