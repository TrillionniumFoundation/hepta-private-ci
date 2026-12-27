# Multimodal stem → shared Encoder bridge：类型与接口静态审阅

## 结论与范围

在已逐字读取的 main beab161a409ec0c621d016065c632a7af905cae3 API、V2 sibling-test 候选和独立五行布局文档增量范围内，**未发现确定的 Rust 类型、借用、模块导出或测试依赖遗漏**。这是一项源码审查，不是编译通过、格式检查通过或测试通过；本轮没有调用 rustc、Cargo、Bazel、H 或模型。

最终审查对象是：V2 的 sibling tests 与 main-base lib 三行插入，加 V3 的 4025 B 实现。Root 后来报告已将相同实现、tests 与保留研究分支原 exports 的 lib 合并到研究提交 aeef87d64aee3aa00d23697c81de41dad00dd40b（+333/0）。该提交本身未由本审阅再次拉取；下面的类型结论基于实际已读原 API 与上述精确候选。

## 1. 逐项接口核查

| 项目 | 源码事实与静态结论 |
|---|---|
| crate 可见性 | 原 neuron lib 已公开导出 bridge 使用的 stem、owner、request、batch、error 与 canonical digest 符号。候选只新增 private module 和两个 public re-exports；不存在依赖尚未加入的 crate API。 |
| StableId | 原定义是 BoundedText<128>；new 接受 impl Into<String>，测试 helper 的 &str 可用；Clone/Debug/Eq/PartialEq 具备，测试所用 colon ID 符合原验证字符规则。 |
| Generation/Digest32 | Generation 的 new(u64)、get(self) 与 Copy/Eq 支持当前调用；Digest32 的 Copy/Eq、of_bytes 与 as_array 与摘要构造匹配。 |
| 输出 PartialEq | MultimodalStemOutputV1 与 SharedFeatureBatchV1 原来已派生 Clone/Debug/Eq/PartialEq；其 Arc slices 支持内容比较。因此新 wrapper 的派生与 Result 错误比较没有缺失 trait 前件。 |
| owner 借用 | encode_for_cells 返回拥有数据的 batch，不返回借用 owner 的引用；取得 batch 后再计算摘要、移动 batch、随后 into_driver 不产生重叠的可变借用。 |
| 摘要临时借用 | Digest32 临时值的 as_array 仅在 extend_from_slice 调用中借用并立即复制。局部 batch=&features 的借用在 block 结束后消失，再将 features 移入输出合法。 |
| Arc pointer 检查 | 原 features_for_cell 返回同一 batch 的 feature slice。std::ptr::eq 接收这两个 slice 引用的原始指针强制转换，比较地址与 slice metadata；不是比较两个外层 Arc 变量的栈地址。 |
| sibling tests | cfg(test) 与显式 path 指向同目录 sibling；子模块 super::* 可见父模块私有 imports。Rust item 声明次序不构成调用次序限制。 |
| pretty_assertions | 原 Cargo.toml 已有 workspace dev dependency；新 tests 只使用既存 pretty_assertions::assert_eq，无新增依赖。 |
| Bazel 输入 | 原 package BUILD 不设置 crate_srcs；原 codex_rust_crate 默认 glob src/**/*.rs，unit test 使用原 dev dependencies。新 sibling 不需要另造显式文件枚举。 |

依据为已完整读取的 [types exports][types]、[identity][identity]、[Digest32][digest]、[原 owner][owner]、[原 stem][stem]、[原 head][head]、[Cargo.toml][cargo]、[BUILD.bazel][build] 与 [defs.bzl][defs]；未将目录枚举或 manifest 列表当作源码审阅。

## 2. 四个 fixture 的精确语义检查

令 Q=2^24。第一个 case 的 image projector 权重 Q/2、输入第一坐标 2Q，其 accumulator/Q 精确为 Q；text 缺失输出为 0，随后 missing mask 是 text=Q、image=0，所以向量恰为 [0,Q,Q,0]。head 的 action 行为 [0,Q,0,0]，bias=0，结果恰为 Q；value 与 uncertainty 两行全零，原阈值规则给 abstain=false。所有除法都整除，未借用 RNE 与 trunc 相同的含糊说法。

第二个 case：generation mismatch 在 wrapper 入口返回；重复 Cell 在原 owner preflight 返回，两者都不调用测试 driver。它们并不声明所有前置分配或摘要工作为零。

第三个 case：输入第二坐标分别为 0、1，而 projector 第二权重为 0，因此数值输出相同；原 source digest 仍不同。使用相同 request/cells/encoder 后批次内容相同，而包含 stem digest 的新 binding 不同。这只证明该 fixture 的 Q24 来源区别被保留，不证明所有不同 F32 原始词都能在量化后区分。

第四个 case：driver 已返回之后，故意错误的 feature digest 由原 owner 拒绝；错误不被替换，也不重试，driver 计数为 1。此 case 不能表述成“拒绝时没有发生 driver 工作”。

四个未来 fixture 中测试替身调用数分别为 1、0、2、1，总计 4；**这些是静态预期，不是执行计数**。EchoDriver 仍明确只是 fixture，既没有自然 Encoder forward，也没有完整 MP1/joint-law/decoder 工作链。

## 3. AGENTS 与构造差分

已全文读取固定 main 的 AGENTS.md（22519 B，blob faa57cc0db48123e1011f1eb47692cd3bbbcfc3a，SHA c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480）；固定路径 codex-rs、hepta-neuron、src 三层的额外 AGENTS 查询均为不存在。

V2 将 inline tests 移到 sibling，使用 pretty_assertions，并按实际参数名补数字参数注释。除了布局、注释与该 import，四个 test 的 token 序列核同；一次性 binding_digest helper 被原字内联到原调用点，摘要域与字段次序保持。main→V2 四 hunks +328/−0，V1→V2 四 hunks +242/−223，均已做精确 forward/reverse 重建。V3 仅加五行 API 前件文档，一 hunk +5/−0，所有可执行语句、API、错误、tests 与原 core 不变。

没有运行 AGENTS 要求的 fmt/fix/test 命令，因为本次授权是 source-only；这里不以“静态看起来符合”替代这些真实工具结果。

## 4. 必须保留的语义前件

bridge 绑定的是给定 stem 与原 owner 返回的共享批次。caller/driver 必须已经同意具体 stem manifest、有序投影、Q24 尺度和末尾 missing masks。原 owner 不保存 expected stem manifest，generation 相同不自动推出不同模型布局兼容。

原 stem 与 head 的 checked i128 除法仍为向零截断。本包附带的 F32→Q24 合同是独立输入规范候选；它没有被加入已发布 bridge。有限输入误差既不是未知 Encoder 的 Lipschitz 界，也不是共同 law 风险、策略改进或多模态生成能力的证据。

## 5. 精确对象身份

| 对象 | bytes | SHA256 |
|---|---:|---|
| 最终 bridge implementation | 4025 | 85a98b9e271323078fbe69788719583af842608ee48e4406b1b51fd16af6257d |
| sibling four-case tests | 7741 | 5a67d2b62faa81fdd750f5b63a58ad634331e1dcc11936b892bb7daa2cf1c100 |
| main-base proposed lib | 17279 | ab737669cb45fd17c288fedd47a69fa947ce485cddd017328d7d01d0b1e1d0c9 |
| identity.rs | 13353 | b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d |
| digest.rs | 4681 | 76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1 |
| types lib.rs | 7350 | 7f880011d6ec539f07143035758a5cca85d0c61ddc158b9da41b0e642ec3d1f8 |
| defs.bzl | 35262 | e50295ae5155e5ec28ae102edb7aa3b054dde494e6332e7a2e551862de1cf813 |
| neuron Cargo.toml | 495 | 1ebe7dcf2b82b8143aa298059afff3ea17ee76f7c6140aae41d099bed5031c48 |
| neuron BUILD.bazel | 662 | 72535de3943fd1cf8b9595c7a005afb03158251a67bf7a8a3301ad87c7206b25 |

原 V1 自然包 ebb0ab1c7c92b223f9161ed89ebfe8fa606cac01 保持原字；V2 sibling 包 060b55bff62d665fe47cdf175f896ab84595104d 与独立布局文档包 3de0dd8e7b19f2f5a169f20a414c7a03f65c1de9 都已整件远端 readback 相同。本文件是该已完成静态审查的紧凑持久记录，没有新编译或模型执行。

[types]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-types/src/lib.rs
[identity]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-types/src/identity.rs
[digest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-types/src/digest.rs
[owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/shared_encoder.rs
[stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/multimodal_stem.rs
[head]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/cell_head.rs
[cargo]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/Cargo.toml
[build]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/BUILD.bazel
[defs]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/defs.bzl
