# F32 原词 → Q24：独立 Rust 模块候选

## 状态、父版本与最小改动

本候选基于研究提交 aeef87d64aee3aa00d23697c81de41dad00dd40b。0 Rust/format/Clippy/Bazel/test/H/model 执行，不标记 CI-ready；Root 统一发布正常 ref 和调度实际资格。

三文件：新增 f32_q24_input.rs（73 行）及 sibling f32_q24_input_tests.rs（119 行）；lib.rs 仅增加 module 声明和两个 public re-exports（3 行）。总计 4 hunks、+195/−0，forward/reverse 均精确。父 lib 是 18667 B/SHA d84899ac6ea478f7600f20903e0d34aaa32d1fa8ca9721f550712ea0f0e98b97，候选 18770 B；原 HCSN exports 和 bridge 全保留。没有新依赖、Cargo/BUILD/lock 修改、stem/projector/driver ABI 修改或 learned projection。

原 1637 B 参考文件的 pub fn 转换函数全文逐字不变。模块化只增加 API 文档、错误 Display/Error 标准实现与 sibling tests 绑定；独立 REFERENCE_TO_MODULE.patch 保存该关系。

## API、错误与数学目标

~~~rust
pub enum F32Q24InputError { NonFinite, OutOfRange }
pub fn f32_word_to_q24_v1(bits: u32) -> Result<i64, F32Q24InputError>;
~~~

NonFinite：exponent=255 的全部 infinity/NaN，两个符号和所有 payload，优先于范围判断。OutOfRange：有限值 |x|>8，在舍入与移位前拒绝。成功值为 RNE(2^24 x)，最近整数、恰好半数取偶数；两种零都返回整数 0。

输入是 raw u32 bit pattern，不是浮点十进制文本。byte caller 仍须声明 endian。API 不解析文件、不选择尺度、归一化、张量、模态顺序、投影或模型。输出尺度/舍入与既有 NumericProfileV1::SignedQ24NearestTiesEven 相同，没有新建或注册 numeric profile。

normal 原词给 Q|x|=M·2^(e−126)，其中 Q=2^24、M=2^23+fraction；subnormal 的 Q|x|<2^-102。域内左移最多 4 位，用于舍入的右移为 1..24；输出幅值≤2^27，全中间量均在 u32，符号在 i64 中恢复。没有浮点运算、unsafe、分配或外部调用。

完整证明及布局边界沿已封 F32_WORD_TO_Q24_INPUT_CONTRACT_ZH.md（13649 B/SHA 5a09f2afc62131810284c2d17772c100248f2e8fc9a6837484af538020afc654；包 a8e532c05e47b7675e3e6fd5884c43e22dee1870）。本候选不把有限 fixtures 当作 2^32 原词的机器穷举。

## 去重检查：现有 integer rescaler 与该边界不同

限定 code search 的实际索引为 main beab161a409ec0c621d016065c632a7af905cae3；随后相关生产源码按候选父 aeef87d… 全文读取。没有把搜索空结果说成所有分支/全仓语义覆盖。

| 查询范围 | 实际结果与使用范围 |
|---|---|
| hepta-neuron + f32 | 10 命中；两个生产 library 文件 hcsn_pen_phase.rs、task_head_native.rs 按候选父全读 |
| hepta-infer-core + f32 | 0 |
| hepta-types + f32；hepta-types + from_f64 | 各 0；仍从实际 exports 追到 numeric_conversion/profile 并全读 |
| codex-rs、Rust、f32 与 q24 同文件；Rust、to_q24 | 各 0 |
| hepta-infer-worker-host + q24 | 35，仅用于相关链定位，不宣称 35 件逐行审阅 |

实际源码结论：

- rescale_signal 接收 NumericSignalV1 的 i64 values，只有既存 PPM/Q24/Q32 工程 profile，做整数有理缩放并保留 unit/shape/normalization。没有 IEEE exponent/mantissa/NaN 入口。
- rescale_signal_registered 还核原 registry；本候选不替代或绕过生产准入。
- task_head_native 的 checked_f32 是 F64→F32 finite 检查，非 Q24 转换；hcsn_pen_phase 是原 F32 模型解码/推理，并无该 raw-word helper。其 point/portfolio 子模块本轮未逐件重审。
- 因而在该已核接口链内未找到可直接复用的等价 API；新模块没有重复整数 signal rescaler、profile enum 或 registry。

两次舍入不能替代直达转换：word 0x33000001 是 x=2^-25+2^-48。直达 Q24 得 RNE(1/2+2^-24)=1；若先 RNE 到 Q32 得 RNE(128+2^-16)=128，再经原 Q32→Q24 rescaler 得 RNE(128/256)=0。此为解析反例，不是原 rescaler 的 bug；原词已在 neighbor test 内，不增加独立运行。

## 六个 sibling tests 的固定预期

tests 只用 raw 十六进制词和整数预期，没有 F32/F64 round、decimal float、模型或已有数据。通过 crate 两个 public re-exports 调用，pretty_assertions 比较整个 Result。两个复用 helper 对每个正幅值词分别检查正、负符号；成功预期对称取负。

| test | 正幅值词 | 计划调用/断言 |
|---|---:|---:|
| exact_targets_signed_zero_and_normal_shift_boundaries | 14 | 28 |
| signed_half_ticks_choose_the_even_integer | 5 | 10 |
| adjacent_words_on_each_side_of_half_ticks_are_not_ties | 8 | 16 |
| signed_subnormals_and_small_normals_round_to_zero | 5 | 10 |
| finite_values_beyond_eight_are_rejected_before_conversion | 3 | 6 |
| infinities_and_nan_payloads_use_the_nonfinite_error | 4 | 8 |
| 总计 | 39 | 78 |

实际执行均为 0。64 个成功预期、14 个拒绝预期；不是运行计数或物理价格，也未执行原 bridge 四例。

关键解析目标：

- 0x33800000 为一个 Q24 tick；0x3effffff 的 Qx=Q/2−1/2，向偶数 Q/2 舍入；0x3f000000 与 0x3f000001 输出 Q/2、Q/2+1。
- 0x33000000、0x33c00000、0x34200000、0x34600000、0x34900000 的 Qx 分别为 1/2、3/2、5/2、7/2、9/2，目标 0、2、2、4、4。
- 0x40ffffff 输出 8Q−8；0x41000000 输出 8Q；0x41000001 在舍入前拒绝。
- exponent=255 总是 NonFinite，不因幅值 bits>8 误分成 OutOfRange。
- subnormal 以及被列小 normal 的幅值低于半 tick；两个零原词分别被调用并得到同一个整数零。

这些期望由 binary32 有理值和 RNE 定义推出，没有运行转换器后抄写输出。

## 规则、执行边界与具体来源

父 AGENTS.md 已按 exact ref 全读，和此前已审 main 的 22519 B 原件全文同（SHA c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480）。父 Cargo.toml（495 B）与 BUILD.bazel（662 B）也原字同，已有 pretty_assertions dev dependency；精确源目录中两个新文件名均不存在。

新 module 私有，仅显式导出 error/function；没有 include_str/include_bytes、fixture data 或新 BUILD 项。numeric 参数注释使用准确 expected 名；无测试静态常量的多余 case。原 test source glob 规则沿此前完整 defs.bzl 审阅。没有宣称 rustfmt、argument-comment-lint 或编译通过。

后续由 Root 决定使用仓库既有 just fmt/just test，package 为 codex-hepta-neuron，可筛 f32_q24_input::tests。本交付不发 H request，不更动原 MiniLM integration 的 key/预算/状态。

≤2^-25 输入误差不解决 dense 768→768 的 262144 参数帽，不产生 learned projector 或 Encoder 的布局同意，也不证明 argmax、风险、NDU 或训练梯度。旧 stem/head 向零截断保持。

| 去重全文来源（均在 aeef87d…） | blob | bytes | SHA256 |
|---|---|---:|---|
| hepta-types/src/numeric_conversion.rs | b7fb413b4ad7b17ab554802f67a8e3a6a422ace4 | 9561 | 5a1b77d29c9505a63549c7bf0cfe9e675a080003ddd8fe5036c067059a7c94cf |
| hepta-types/src/numeric_profile.rs | 9fed9828bcd2c1534b2971c6bb87770034a0f1ed | 9382 | 982c119e70fff515326f9ce2e321a4cacb250c72c928f11183a456fa228ca2ca |
| hepta-neuron/src/hcsn_pen_phase.rs | 440097e5b6f048dd55655eda80260fbd4a897c81 | 17146 | 3c97712b113a92f68b16460d9ef28b1722cd220713483f4096c7e3e52475cf36 |
| hepta-neuron/src/task_head_native.rs | de86c6716dc495f257f16b3f17fea66d13f7b232 | 12910 | a75cdad0fbcb4e99141e1b35d6525f595b06a1759e56e32fe0f4df7f3986c227 |

源码可从[精确父目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aeef87d64aee3aa00d23697c81de41dad00dd40b/codex-rs)按上述路径打开。本轮未读取模型权重、PEN/UJI/CAL/test 数据或新自然输入。
