# Raw-F64 96 字段诊断与 actor 融合：A 组 codegen 候选

本组只有 `core_templates.py`、`rne_codegen.py`、`actor_codegen.py` 三份 Core 构造源。当前允许 AST／字节身份和静态结构审阅；尚未调用构造函数、枚举案例、读参数数组、编译、加载、FFI 或模型推理。不是完整运行资格，也不是性能结果。旧 scalar／integer actor／格式源均不改。

## 固定入口与格式

| 工厂 | 对外名称 | 输入 | 输出 | 用途 |
|---|---|---:|---:|---|
| `diagnostic_program(arm, scale)` | `ndu_raw_f64_quantize96` | 768B raw binary64 | 768B signed i64 | 资格逐字段核对 |
| `actor_program(profile_raw, prepared_manifest_raw)` | `ndu_raw_f64_actor96x3` | 768B raw binary64 | 24B signed i64 | 三个完整整数 score |

二者都使用同步 borrowed-buffer packed-u64 ABI；`foreign_exports(kind)` 只返回本程序的一个入口和 extent=768。不能截断高位 ABI 状态。原 i64 输入入口不复用。调用者须独占输入／输出分配、保证其存活且调用期间输入不变；dtype、little-endian、连续性、复制与所有权由后继 loader 明确核验。

诊断只支持 confidence/state/blind × s20/s24 六种格式。actor 只接受 SHA256 `2f55ad79e5ee1e7c11560d33c258198a2874728923061e29775c745928b20aba` 的旧 prepared manifest 所绑定的完整 profile 字节；新训练权重不能混入。完整 profile SHA 进入 Core module 名，包含 s/t、共同 D、全部 W/b、输入／累加界和动作阈值。构造时重核整数 shape、signed-i64、固定原始域和每个前缀的绝对和界；不重选格式、不重新解码 F64 权重、不用 validation 调参。

## 共享验证和舍入

Core 顺序固定为 input 长度→output 长度→全 96 有限→连续字段域→used→one-hot→remaining 快域→全部 RNE→全部 dot（actor）→stores。对应拒绝码 10/11/12/13/14/15/16；0 是成功。ABI 之前的 extent/null/alias 拒绝沿用固定编译器。合法有限 r 快域外的 16 才允许上层进入原 F64 路径。其它输入错误不能笼统回退。状态定义只适用于新命名入口。

连续域与旧 `visible_input` 一致：h∈[-1,1]；token/image/used/confidence∈[0,1]；state 最后三项全零；blind 另将前 90 项全零并跳过 one-hot。used 为 0/1 且和≤1；非 blind token 为 0/1 且和=1。±0 均作为零接受。任意 lane 的非有限优先于全部有限字段错误。r 可为负且上层可超出原预算域；只有 native 快域限制 |r|≤1024。

两入口调用同一 `rne_function(scale)` 模板。它有 readbuf 和 offset 参数、返回 i64；由于包含资源参数，不是自动 scalar C export，也不加入 foreign export 清单。公开入口验证后，每个 lane 调用一次，共 96 次内部 Core 调用。该组合／内部调用接线是新的实际资格范围，不能只借旧 scalar 通过记录宣布通过。固定 a2bc7 `call` lowering 与资源签名目前仅作静态依据。

RNE helper 的输入域由公开入口和独占不可变缓冲区保证。E=0 返回零；正规数按原整数位公式分离 r≥54 的 CFG 零分支，只有合法 14≤r≤53 才移位。偶数 ties、checked cast／neg、负零归一不变。无需 F64 指令，不借非法 shift 的 select 短路。诊断计算全部 96 个 q 后才写 96 项；actor 计算全部 q、288 个 checked product/add 后才写 3 项。任何预声明拒绝均不写 output。

每列仍从原 signed bias 开始，按 i=0..95 顺序求和；不跳过零权重。`|c_j|+ΣQ_i|A_ij|≤2^62−1` 保证乘积／前缀，score 差不越 i64。共同尺度和严格动作条件不变；整数接受阈值本身是可接受边界。其对 exact-real linear 的结论不能扩大为全域旧 NumPy softmax 等同。

## 后继独立门

尚需源码／编译器／linker／原 scalar 和真实 18 actor 总体终态闭包、可执行 owned-buffer loader、有限 fixture 清单与精确计数、整向量 Fraction 参照、逐 profile score 比对、完整 buffer 不变性、单路径和真实费用核验，以及新独立 owner wrapper 的真实 exit/ECHILD 收尾。全部源先审阅发布，之后才授权唯一实际资格；本组没有提前生成任何案例或给未执行计数。

首次 guard 集成继续保留原可见性和账本／坐标检查，DECISION_RESERVE=576、admission=6368、实际严格快路288／回退576／合法快域外F64 288合同不改。96 次内部调用、输入复制、重复字段检查和 FFI 均是实际非 Linear 工作，后续计时不得隐藏。本组不声明原生加速、F64 全域动作等同或新的 NDU／质量结果。
