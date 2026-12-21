# B56 固定源码语义审计：数值 qualification、资源证据与实际 memory 消费者

## 接收范围与结论

本批固定于 `9b849ab60cb26677831b3fcac409317093e9585e`、tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`，完成原定50个文件、275,873字节、7,157行的全文语义阅读。87条实际显示记录中86条完整有效；`b56r039`的工具返回明确截断，保留零信用，另以`b56r086/087`连续覆盖1–96行。没有待确认显示，未执行项目、测试、模型、H、native、AST/import或Git refs。

ROOT已经正式接收B55至2,743路径：回执 `290b154300e5cde63ba6c19136df5fef93932a8a`，新50增量 `5e9d78e39abda1c92b026682691fd6f9051a4acd`，此前完整2,693集合 `cd5ff621f0bd4cb14797d58089db2f7e9b7da199`。本批形成2,793候选并集，ROOT尚未接收这50项；12,636固定路径中候选余9,843。早期INITIAL_PINMAP和snapshot保存B55当时未决观察，最终前驱另附，原件未改。

本批确认了实际数值冷加载/forward、跨crate shadow组合、产品provider/memory lifecycle三类接点。它们没有在已读边界中接成当前多模态全局NDU的生产训练与推理链。本批没有新增已确认的生产功能修复postimage；具体剩余接点见GOAL_INTEGRATION与FUNCTIONAL_FOLLOWUPS。F55资源owner两项修复由ROOT另行交给T，本包不重做或改其候选。

## 1. 窄数值 forward 确实有真实消费者

`qualification/hcsn_boundary_telemetry_20261201/pen_phase_reader/` 的build.rs、src/lib.rs、src/aten.rs、src/main.rs完整阅读：

- src/lib.rs，Git `1bde6ac05c523b0c92aa14224266df9ad77e84a1`，278行：加载精确长度、magic、调用者给定摘要和有限参数；8步、24维状态、10类readout，输入为8个二维pen坐标。mean/sd、price table、embedding、gain与readout是真实数值参数；scalar forward包含归一化、drive、first-hit/reset、filtered phase和logits。
- src/main.rs，Git `c7f20c58748e950ba6cd55e512672c3285c519ff`，96行：模型路径及pin→PEN8RAW1批量输入→模型load→scalar/ATen预测→PENLOG01 class/spike/logits输出。这是实际CLI调用代码，本批没有启动它。
- src/aten.rs，Git `1b3ba3151a8a53aed0a2d794856eb265a43b8340`，59行：每批至多512行，经C ABI调用固定C++实现并检查返回状态及spike范围。
- build.rs，Git `87651b5137f54d67f321fad43bbfb839f364611a`，48行：feature aten明确编译本地C++桥、链接torch_cpu/c10，并要求已配置libtorch路径/ABI；这不是本次环境安装或编译成功回执。

C++ callee原不在50菜单。为核实后端边界，另完整只读src/aten.cpp Git `18f21d425a4dd8812c2fdf784de18cd690c33dbf` 71行、3,425字节，作为context-only、额外覆盖0。它实际设置InferenceMode和单线程，projected、signal和result均有finite检查。不能仅凭Rust包装未再查logits而称其缺finite门。InferenceMode同时说明这条接口提供推理，不提供该调用的autograd训练链。[CONTEXT_ONLY_READSET]

原始pen坐标、固定2664参数与当前多模态研究模型不是同一模型。此处没有文字、声音、图片、视频encoder联合训练或四输出decoder，不能把这个窄forward直接算作用户主目标完成。

## 2. Lane F 是跨crate真实调用，但仍是固定shadow fixture

`qualification/lane-f-shadow/src/lib.rs` Git `0f50f0f56b0fc0af3a993aefccf0449a65c3d51a` 291行，真实调用sparse_tick、calculate_local_shadow、decide、compose和propose_v2，并把checkpoint/receipt/objective身份依次传递。输入drive、utility=10、delta=1、artifact和评价均为固定fixture；函数明确无模型/provider/文件/网络/selection/promotion writer能力，每步要求无authority，neuron仍需calibration。两项inline tests未执行。

`tests/plasticity_structural_canary.rs` Git `0ba0c909396cfdee1a315e889f7708b785594dc6` 363行，有真实durable registry append/reopen及合法observer API驱动canary的正常回归；健康与拓扑仍由fixture给定。只审既有库的功能、状态和证据绑定，不做密码分析或故障利用。

`verify_lock.py` Git `43751d628e401c7701e22d8e223519691a2fbd64` 95行，核外部package身份为seed子集及harness八个直接依赖名称；它不替代完整path manifest/Bazel/编译门。没有运行。

## 3. CNS与WSP数值证书的外部前提必须留下

CNS reference Git `eb2a7fab89816f4cc439d7b99d7e96ccec54fd60` 全313行和4个测试全读。BodyGraph检查dependency/fallback两类图；HomeostasisController先保floor再按priority分配；ReflexController在dispatch时重验当前fused state；ActuationLedger把丢失ACK保留为Indeterminate。CNSController.select只消费调用者给定的整数expected_utility和成本，没有计算recursive NDU。module-binding测试把hnmf.reference明确列作qualification reference；registry映射不等同生产数值执行。

WSP三组完整数值源码支持的内容各不相同：

| 源码 | 已读行为 | 不能由本文件推出的结论 |
| --- | --- | --- |
| native_belief.rs，Git `2745a673c000300befc107041913521d322ab9a1` | 给定law六步forecast，completed observations条件化，概率区间严格分侧才换末两score | 未学习law，未调用多模态encoder；输入law的概率解释仍需外部归一条件 |
| endpoint reserve.rs，Git `588b379efe79bd18c9557b86a6b37be00f3c0577` | 从147对finite binary64字得到B0/D，清分母检查saved slack reserve与finite margin | 证书明确不认证模型、all-row audit或原policy-cell；不会改写旧acceptance |
| wide_dyadic.rs，Git `74346a98c735075723da356ed7f9c7d5f31e622a` | 有界整数limb精确加减乘比、finite字解码与失败前缀计数 | 没有general rational division、float rounding、tensor autograd或完整模型lowering |
| native_gain.rs，Git `7bad2dd147c97619b0147520cf5683e86304f728` | 绑定固定DAG/terminal置换，逆拓扑传播保守gain lower bound | 不改weights，不校准环境，不能套作当前fullθ全局upper或最优证明 |

dense-router三脚本完整读过：历史final-once协调器、development字节验收及保存预测复核。后者要求原primary失败、final pool已消费且禁止repeat，不能被本批源码阅读升级为新成功结果。

## 4. 产品真实消费者与状态类型

- `core/src/session/review.rs` Git `2ef895de81dd832d0dd4b0d4dece6bf5babfd8d9` 205行：生产model slug/metadata、provider与TurnContext→Session::spawn_task。没有数值θ读取；190–192行已标注review缺parent TurnStarted的既有TODO，不在本批冒称修复。
- `core/tests/suite/memory_provider_policy.rs` Git `e3650ed651445b45448ed0afe6d11017d9f7824f` 576行：真实ModelClient/extension接口，detached memory复用父turn scope；active policy控制transport前block及每次terminal完成顺序。输入/输出是mock文本，三个测试未执行。
- app-server memory/reset、memory mode、SessionEnd原回归分别检查文本memory文件/rows、stored或loaded thread模式、结束前完整transcript及graceful drain。本批未运行这些门。
- `external_session_observation_rpc.rs` Git `a37fecae720a8affb6424d36d225311f6132507c` 535行：真实public detect/import/thread-read路径消费owner捕获的原始文本。fixture明确不代表用户consent或训练authority；成功import不能自动变训练资格。
- MemoryCitation与SessionId是协议类型，不是embedding或模型checkpoint。

## 5. 20项schema的数值集成边界

authbus4项、evidence14项、operations2项DDL全部全读，原宽度、lease、owner、fence、terminal、replay、revocation和immutable lineage保留。具体类型不能混用：

- quota reservation保存可用/预留/已消耗及真实状态；守恒由checked Rust owner实现，SQL不求最优portfolio。
- authority/replay checkpoint是恢复前沿，不是θ。
- memory shadow projected writes是dry-run预期，不是实际学习写入。
- invocation response、provider effect ACK、uncertainty为不同证据；indeterminate不是成功。
- time floor只由保留的owner观察时间播种，deadline/expiry不是时钟观察。
- qualification receipt有loader/product_writer角色，但名称不证明数值loader已执行。

## 6. 可独立接收的增量与剩余范围

COVERAGE_DELTA只包含新50身份/范围，并引用ROOT2693完整对象、ROOT正式B55增量及B55作者旧完整coverage用于交叉核对；没有再复制旧全部notes/coverage。SOURCE_READ_NOTES保存每件语义、调用链和限制，COMPLETE_READ_LEDGER保存真实有效段与唯一截断历史。context-only C++不计第51件。

新42项原classifier待核（22qualification、20SQL），8项既有产品角色可辨；author角色为19implementation、11test/support、20schema，不能拿这些临时语义标签替代原inventory分类。formal pending124，candidate pending166。按当前候选集合Hepta前缀仍117路径未读；扩展名盘点不能替代剩余构建、文档、证据文件的审计。

本包Git不可变对象均正常create/full-fetch；未声称本地Library已落盘，计划路径仅供ROOT恢复。下一固定50为359,877字节，NEXT_SCOPE Git `1c6c510b18112f9928a12802b1942f091c2f43a5`，继续真实数值callee、memory import/state消费者和code-mode cell owner；不把code cell命名当作Hepta neuron同义。整个仓库审计仍未完成。
