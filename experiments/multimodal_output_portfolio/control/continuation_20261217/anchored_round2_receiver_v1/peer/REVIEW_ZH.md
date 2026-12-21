# 第二轮 anchored 数据接收器：独立静态差分与模板审阅

## 结论

对作者 DEL 86c611fd946c570743dcd911e38617e8dfa2ba45 的固定三份新源、四份不变数据核、完整 INPUT/PROCESS 模板、菜单、预算及理论完成静态复核，未发现阻断性的源码或模板矛盾。此结论允许 ROOT 在取得真实第二轮正常终态与完整原件后，做明确的实际绑定审阅；不表示当前模板可以执行，也不表示任何新候选已通过质量门。

作者和审阅者均未在本交付中执行接收器、模型、VJP、范数核、Gram、LP、编码器、媒体 codec、H 或项目测试；未运行 Python AST/import/compile，未移动 Git ref。391 项元数据检查仅涉及文本、JSON 字段、既有原件身份与逐字差分，不是科学接收的检查数。

## 1. 源码继承与本轮精确变化

| 文件 | 已审前像 | 本轮完整后像 | 精确差分 |
|---|---|---|---|
| receive_anchored.py | 51a9ad9e7f65dbafddc71ce5860d051f3f947217 | 07fa028d1b9b3c10276483ead3a13d1e8f99431f | 14 hunks，60 增 / 40 删 |
| anchored_endpoint_data_core.py | 00d8dad684cf15b8a75a955691bb997123fa1b8b | 471dff7009a2fdb928ac21d23f00155f81fdad5f | 1 hunk，7 增 / 3 删 |
| anchored_phase_data.py | fce7860fc636129078748ff75b72897730e80aac | 1fe7d00736fc7960ebf9a7aa29517974e9f3fa4f | 1 hunk，仅 producer schema 字面值 |
| anchored_model_data.py | 3ad93bc115bceb7a7ee3bc7b821ffd0167595438 | 同一完整 blob | 无变化 |

三份完整 patch 都对完整前像做正向逐字重建，并对完整后像做反向逐字重建；两方向均相等。identity/rational/media 三核仍为 a929d590、6f019091、a676f183 的原完整对象。本轮没有借重新命名来漏读源变化。

继承的上一接收器独立 peer 是 057401af087b49e65756eafe5322361b148de3c3。此次完整读全部 243 行 wrapper diff、20 行 core diff、11 行 phase diff，并重读修改函数与调用上下文：wrapper 1–85、164–285、570–660、900–1200、1330–1455，core 795–914，phase 207–245；不将这些增量阅读重新计成 1504 行新全文审计。model 219 行重新全文读取。一次合并输出被工具截断的 wrapper/core 部分已另作完整补读，未给截断区间阅读信用。

原 phase helper 是本审阅者 T 编写；N 对其完整 354 行的独立审阅是 bdb271e18acb6aeb32092f7c3416ca0f5b2d4c3a。本轮 N 只修改 producer schema。我对这一字面值与实际第二轮源的一致性检查，不冒充对自己原实现的独立审阅。

## 2. 三个参数身份的关系正确

源码与模板一致区分：

- 原始 theta0：677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8，继续作为全部候选总距离与 Q0 诊断原点。
- 上一轮生成/filter 锚：0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2，只解释第一轮原接收记录。
- 本轮生成/filter 锚：d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b，来自第一轮 PARAMETERS.endpoints[1]、lambda_1_2。

core 不再读取 endpoints[0]，而是明确校验 half 的 index、原始 baseline、旧 generation anchor、original_theta0 radius 和完整 827123 字身份。随后对原始与新锚 checkpoint 的 F32 数值距离独立重建；保护四块比较原字节，包括负零。半径余量由实际 theta0→新锚距离的 dyadic 上包围得到，候选最终仍独立检查到原 theta0 的 L2²<=1/64，没有把每一轮当作新 1/8 球。

wrapper 改用第一轮完整 manifest 中的 lambda_1_2 checkpoint/layout/assessment/8 ZIP，原 manifest SHA eb2b55e4…与前驱 RESULT 完全一致。原源/schema、INPUT SHA、全部 14 个 producer 源的路径及完整身份与已经审过的第二轮 INPUT 1f7cafa59f374715e74a48b89562ae4565c1a86f 一致。

## 3. 历史结果重连与新结果验收没有混用

新 receive_historical_reference 对照实际正常原 RESULT 15ffd5caac3e08cc78a5fca72d86539a72bae335、PARAMETERS d1a66f5e…、RATIONAL 03e118c6…、STRUCTURE 16de0db4…逐字段核对。实际原件确为 normal、30,126,092 checks、half/index1、PARTIAL_RESTORATION、thetaF=null；旧 filter 是 0f54，新生成锚是 d082，原总范数起点仍是 677d。

接收器将重新检查该 half 的全 96 个固定坐标与原 kappa/Q0，对 saved H/S、79 个已通过位置及旧接收门作完整重连。本轮静态元数据只核保存字段与坐标完整性，没有重新计算这些质量或推出新的 79/96 结果。新生成源 admitted_previous_partial/compare_previous_partial 的完整 reference/history 对象与接收器的字段、schema、旧点同值保留规则相符。

新锚的 8 个实际媒体档案仍会重新解码；其重建全 96 质量必须与此前独立接收的 half 各坐标相等。随后三个新端点全部处理，即使两个 proxy flags 为 false，仍保留参数、实际媒体、三分配律、全部原始 kappa、有限 filter 与域状态。历史严格 H/S 改善另存；条数、NDU 或 heldout 不参与此次恢复排序。无选点、partial 或完整可行均由实际数据决定，模板未写入本轮候选分数。

## 4. 保留的真实接收范围与未证明范围

完整菜单不变：5 cohorts、40 ZIP、32 train target、3040 actual payload、三种 law 与三个 profile、每候选全部 96 个原始质量位置；3×827123 个候选词重建，外加 theta0→锚的 827123 字距离。四块保护字节共 875760 个候选词，其他 1605609 个自由词独立核 F64 规定更新和 F32 ties-even。域不可用、文本失败、CELL_EXIT、PARTITION_CHANGED、参数半径、原质量门与额外 nonregression 诊断仍分开；nonregression 没有重新变成硬门。

represented-model 核仍只用保存的 A 与实际系数做 96×48=4608 个原单位有理 primal 乘积，精确验证系数 L1 及 d/dbar 两个 flags。它不重放 HiGHS、不重证弱对偶、不重新求 48 个 VJP/范数或 2304 个 Gram 值，也不重建 direction 来自梯度的代数。全部 48 个原生文件双 hash 是字节来源验证，不能外推神经导数正确。

phase 仅改结果 schema。215 scopes、430 boundaries、432 snapshots 与 56×1495=83720 bins 的形状、来源顺序及完整事件关系保持。未加权重算 bins；嵌套累计 wall/CPU/RSS 不是独占耗时，RUSAGE_SELF 也不是 LP child 总 CPU。phase normal 不替代候选可行性。

## 5. 模板绑定、预算与正常/失败出口

INPUT.template faf1b4bb6fefab7ba75073270abbbad62e0937ce 与 PROCESS.template cef7bfde57cbd38b84286016bc696961b2072f43 已完整读取。新 wrapper 101392 B，小于显式 source cap 131072 B；七源合计 312576 B。模板 10 件阶段载荷目前合计 340500 B，实际 INPUT 绑定后的确切总量必须重新固定。旧实际原件按明确路径只读，不替换或重建。

明确尚缺八类绑定字段：manifest 三针、原件总字节、job id、完整原 terminal、normal observation pins、binding state。PROCESS 仅有 request_template，--input-sha256 仍是显式不可执行占位值。ROOT 只能绑定真实正常原件后冻结具体 INPUT/PROCESS，再核 source/admission/全部阶段后像；不能直接 dispatch 当前模板，也不能将新 unknown/失败改填正常。

原上一同规模接收器实际 CPU 42.205917352 秒、wall 45.21007045870647 秒、读取 530338510 B，已从完整原 RESULT 对照。当前保留 90 CPU/140 wall 工作门，99/100 CPU 与 150 wall 出版门，155 秒 service、170 秒外层，实际 1 GiB/no-swap、CPU5/100%/nice15，1 GiB 总读量和 64M 检查帽。相同 40 档案工作量仅增加很小身份/历史检查，作为前瞻预算依据合理；它不是完成保证，资源失败必须保留原实际失败前缀。

最多九份正常输出和固定失败出版逻辑保持，科学失败门可作为正常接收的数据；文件、schema、资源或不支持的域错误不能写 normal=true。旧 producer 的完整实际终态由保存原件绑定，不重查状态、不重跑。PROCESS 没有覆盖 HOME、home 或 CODEX_HOME。若 ROOT 另加 pre-exec 载体 wrapper，须单独核精确增量，不能把本 peer 自动套到未见实现。

## 6. 当前判定

静态代码和模板无新增阻断。实际新 producer 终态/manifest 尚未在本模板绑定；本 peer 对真实新运行结果保持未判定。ROOT 完成八类字段的可审具体绑定后，才能进入唯一实际 data receiver；本交付不授予作者执行权限，不宣称共同 thetaF 已存在。
