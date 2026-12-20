# 七类 Cell 的最小 HIA 接入切片

审查日期：2026-12-19。**本轮完成源码与接口设计审查，没有编译、执行、部署或采用新的 native kernel。** 下文分别标注现有事实、接入建议与未关闭的依赖。

## 1. 建议：冻结的 MEM Q12 shadow 实例

第一步复用已有 HMCELL3 参数格式、三阶段 HIA kernel 和 Rust `NeuronRuntime` owner，增加一枚冻结的 MEM 实例。它仍属于现有七类 lineage，不增加第八种 lineage，也不消耗新的 plastic update point。

最小实验路由可使用现有 `deterministic/tool_wrapper`、exact `ToolCell` 和 `HostToolPort`。Python owner 管 population/intent/accounting，Rust owner 管 numerical checkpoint/journal，固定 native worker 完成整数计算。这是**待实现的方案**：现有 qualification driver 缺少与 `ToolInvocation.operation_id` 对齐的持久 execute/readback 协议，不能直接充当可恢复工具端口。

验收目标是 native 整数计算、owner 提交、进程重启后的真实 next-use，以及原请求恢复不重复推进状态。本切片不证明语义提升、性能收益、产品 serving admission 或 RSI。

## 2. 固定源码和实际能力

| 源码线 | 固定 commit | 已确认范围 |
| --- | --- | --- |
| 七类研究实现 | `b98332e42a15986c576b7adbdaf6bd53a10c4d65` | [population][population] 定义 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN；7–128 个逻辑实例；默认 2、最多 3 个 plastic 实例 |
| HIA 产品候选实现 | `e20ab931d1ebe5c4facf218a1e08df998b90c58c` | [模块角色表][roles] 将 Q12 dot/clip/logits 列为当前 opt-in 模块；旧单调用 memory_cell_q12 仅保留为 oracle |
| 固定 compiler | `ef784f65c50bcc3c72ffffbb715caadcf0f96b44` | [toolchain][toolchain] 固定 Hepta revision；当前 native target 是 Linux x86-64 GNU |

两条源码线尚不能相互代替集成证据。模块 inventory 也不等于本轮 fresh build、native 执行或产品 caller 已通过。

本轮通过 HIA discovery/read 实际读取的 installed backend profile 为 `hia-backend-v1`，摘要 `8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee`。它仅声明 Core v1–v8、integer/bool scalar inputs、至多一个 scalar/unit result；没有声明浮点外部 ABI 或产品 Q12 所需的 borrowed-buffer 外部入口。内部存在 buffer opcode 不代表外部 buffer ABI 已可调用。

一次 backend discovery 的 worker 观察按原操作身份追查后，确认终态退出码 127，原因为配置的解释器不可用。未重新提交新操作或改安装。本文不保留账号、主机身份或私人路径。

**两条可选执行路线必须区分。** 产品源码有固定 compiler 的构建与 Cargo 链接路径，可以独立于该 hosted service 验证 Q12。只有选择 service 路线时，恢复 worker 并正式提供 v9/buffer profile 才是前置条件；不应让该服务缺口无理由阻塞产品源码构建。

## 3. 可复用函数与 owner 边界

| 层 | 已有函数 | 保留责任 |
| --- | --- | --- |
| Artifact | `MemoryCellArtifactV1::from_bytes` | 完整格式、维度、参数数目、长度和权重摘要 |
| Model port | `MemoryCellModelPortV1::from_bytes/execute` | config/model generation、manifest、encoder、preprocessor、source set、weights/head/numeric-profile 绑定；Q24 输入检查 |
| Typed adapter | `native::predict_owned` | 唯一借用、权重切片、逐阶段长度/状态/范围检查、bitset 核对；native 失败不暗中改用 Rust 重算 |
| HIA kernels | `memory_cell_q12_dot/clip/logits` | 规定的整数数值运算；不选择模型、不写数据库、不授予 authority |
| Rust owner | `NeuronRuntime::tick_reference_memory` → `prepare_model` → `commit_prepared` | checkpoint、journal、witness、资源和 calibration/abstain |
| 七类实验 owner | `CellOwner` + `ToolCell` + `HostToolPort` | population、intent、预算和 readback；原结果及原始成本被确认后才 settle |

这些入口在 [memory_model.rs][model]、[memory_model_native.rs][adapter]、[FFI][ffi] 和 [runtime.rs][runtime]。底层 C ABI 是三组 pointer/length，返回 u64 容器中的受检查 u32。scalar service API 不能凭相同函数名承载它。

公开普通 `NeuronRuntime::tick` 在非测试构建拒绝任意 model callback；本方案复用明确的 reference-memory 或已有 inference-control 路线，不新增绕过 final-use admission 的通用 callback。

## 4. Q12 不是 float64 shared head 的等价加速

| 项目 | 七类 Python shared semantic | HMCELL3/Q12 |
| --- | --- | --- |
| 计算 | [semantic.py][semantic] 的 float64 linear / low-rank affine head | int16 weights、整数 dot、hard-tanh clipping、i64 logits |
| 输入 | provider/encoder 绑定的 feature 数组 | 有界规范 Q12 feature；model port 从有界 Q24 转换 |
| 模型范围 | 原 head/objective shape 合同 | 输入 n 为 1–512；hidden h 为 1–1024；output bits b 为 1–32 |
| 输出 | task objective 对应 float logits | b 个 Q24 raw logits 与 little-bit-order u32 prediction |
| 时间预测 | 由具体组件合同决定 | 无 forecasting head，prediction_q24 明确全零 |
| 更新 | Python 局部训练及 candidate lineage | 本切片只验冻结推理，未完成量化训练/导出研究 |

将 float head 导出为 Q12 必须另行冻结 exporter、舍入/饱和、任务损失和容许误差，进行独立候选评估。native 与整数 oracle 一致，不证明与 float teacher 等价。

建议先保持原 MEM/PRED plastic points，加入独立冻结实例。以后若新增 semantic native kernel，必须新绑定 numeric profile、output schema、implementation identity、shape 和 state semantics，并显式扩展 [population owner][population-owner] 的 exact-type/kernel 准入；不能靠 subclass 或改标签伪装现有 shared_head。

## 5. 精确数值和三阶段 buffer 合同

[staged contract][contract] 及 [dot][dot-source]、[clip][clip-source]、[logits][logits-source] 三个源码要求 **Core v9**、`f0(readbuf,mutbuf,mutbuf)->u32`、`borrowed-buffers-u32-v1`。每个 buffer 独立上限 1,048,576 bytes。令 Q=4096，feature∈[-Q,Q]，weights 为完整 int16，矩阵 C 行序，bias 为最后一行：

```text
dot[j] = sum_i(feature_q12[i] * first_weight[i,j])
hidden[j] = clip(floor((dot[j] + Q*bias[j] + 2048) / Q), -Q, Q)
hidden[h] = Q
logit[k] = sum_j(hidden[j] * second_weight[j,k])
bit[k] = (logit[k] >= 0)
```

floor 是向负无穷除法，half tie 向正无穷，不是 ties-to-even。例如 floor((-2048+2048)/4096)=0。Q24→Q12 同样使用 floor((x+2048)/4096)，输入先检查在 [-2^24,2^24]。不可误用 temporal-credit/plasticity 的 ties-to-even 量化器。

无 bias 的第一层 dot 幅度≤512*4096*32768=2^36，bias 再增加至多2^27；第二层幅度≤(h+1)*4096*32768，均在 i64 中有界。`execute` 随后将 drive 裁剪到 [-8*2^24,8*2^24]，补宽到 max(b,5)，prediction 全零。golden 必须分别比较 raw logits 与 owner drive，不能混为同一输出。

| 阶段 | source | output | workspace | 最大字节数 |
| --- | --- | --- | --- | --- |
| dot | n*h 个 packed int16 weight | h+1 个 i64；dot 加2^40表示偏置，tail=0 | n 个唯一借用 int16 feature，内容不变 | 1,048,576 / 8,200 / 1,024 |
| clip | h 个 packed int16 bias | 原 hidden 原地更新；低16 bit 表示 signed Q12，tail=4096 | 空 | 2,048 / 8,200 / 0 |
| logits | (h+1)*b 个 packed int16 weight | b 个 signed i64 raw logits | 原 hidden allocation；prefix不变，仅tail改为u32 bitset | 65,600 / 256 / 8,200 |

成功返回精确 output 字节数；非法 shape/range/phase 返回0xffffffff，合同要求拒绝前不改变 mutable buffers。typed adapter 检查 feature、phase tail、hidden/logit 范围与bitset；raw ABI gate另外比较 source 与guard bytes。

最大完整 HMCELL3 artifact 为24+2*((513*1024)+(1025*32))=**1,116,248 bytes**，超过单buffer的1MiB。三阶段切片解决此边界；不要退回旧单次打包入口或把权重展开成i64大数组。execute借用已拥有的feature数组；公开predict_q12共享slice API另有一次feature copy。

## 6. 最小适配器合同（待实现）

为新增冻结 MEM 选择已有 deterministic/tool_wrapper。现有 [ToolCell][deterministic] 是effectful，其tool_digest应绑定worker、ABI profile与build identity；arguments绑定模型manifest/artifact和输入摘要。现有 [CellOwner][lifecycle] 已有pending/readback/settle合同。

port必须先固定operation ID、partition、epoch、component/tool digest、参数、预算，在既有owner机制中保留原intent，并把该operation映射到稳定Rust tick identity及唯一checkpoint frontier。返回ToolReply前保留raw结果、native commit/witness、原始elapsed和资源/逻辑work units。

readback只观察原operation。native已commit但Python acknowledgment丢失时，依据原回执settle，不再次推进native state。结果或原始elapsed未知时保留pending，不能新建tick或把未知成本写成零。Rust与Python各写各自的状态，由回执绑定两者，不让两个owner竞争写同一个checkpoint。

[memory_cell_read示例][driver] 已有真实model read与bootstrap/recover，但tick ID只按qualification sequence生成，没有上述execute/readback合同。其calibration刻意位于整个journal lifetime之外，每次owner signal均应abstain且不授予authority。这个示例可以证明数值与持久化行为；不能证明Agentd serving caller、source freshness、principal/scope授权或实际delivery。

## 7. 分层验收与真实 next-use

### A. 构建身份

从固定product commit与compiler revision构建，沿用[build.py][build]的source-bound archive/link manifest与B1/B2/B3资格验证；seed-only开发模式不满足production link合同。记录compiler、source、object、archive、shared image、target/profile和测试源码摘要。

### B. 整数 golden parity

复用[三阶段raw ABI gate][abi-test]及其固定原始Rust oracle，逐字节核对phase、raw logits、bitset、输入/guard保持。该gate要求151个original cases、256个concurrent cases及实际boundary corpus；这是待重跑库存，不是本轮通过数。已核对CLI：

```text
python3 hia/tests/test_memory_cell_q12_dot_abi.py --library-dir NATIVE_BUILD_DIRECTORY --build-profile current-locked --report NEW_REPORT_FILE
```

还需[typed native测试][typed-test]验证signed-half rounding、最大shape、错误传播和响应保持。默认与hia-native consumer模式分别保留证据，native错误不能经默认实现重算后标成native success。有限corpus通过不扩大为全语言证明。

### C. 两进程 Rust owner next-use

使用实际构建driver的既有参数合同：

```text
memory_cell_read ARTIFACT MANIFEST QUERIES_A STATE_DIRECTORY bootstrap
memory_cell_read ARTIFACT MANIFEST QUERIES_B STATE_DIRECTORY recover
```

QUERIES只含queries_q12，没有labels/training samples。第二条由新进程使用第一条完整state/witness执行。核对process ID不同、sequence连续、checkpoint before/after相连、模型/numeric profile固定，raw logits仍与独立整数oracle一致。abstain与authority不提升仍是qualification的正确结果。

### D. 七类 owner next-use

完成port后执行真实CellOwner调用，再重启Python/native进程。同request重放只读原结果，不增加native sequence、不重复收费；新request在承认的frontier推进一次。commit后acknowledgment丢失的功能恢复必须核对原operation、原结果与原始成本，不能用重新计算代替readback。

模型candidate adoption、native executable adoption、恢复原operation是三个动作。后续分别绑定model bundle generation、code/build identity和owner epoch；in-flight保留原版本，new use才选择已承认的新版本。HIA tool adoption receipt不会自动更新七类population的current identity。

## 8. 具体依赖次序

| ID | 当前缺口 | 关闭条件 |
| --- | --- | --- |
| HIA-01 | 本轮无固定product tree的fresh native build/qualification | 保存A/B层实际构建与通过证据 |
| HIA-02 | installed service仅v1–v8 scalar ABI，worker调用不可用 | 仅service路线需要：恢复既有worker并资格验证v9 borrowed-buffer profile；不能改名假装兼容 |
| HIA-03 | Q12与float64模型/输出/舍入不同 | 独立冻结实例与精确profile/schema；量化迁移另立任务效益实验 |
| HIA-04 | driver缺少工具operation execute/readback | 原身份正常执行、两进程恢复及acknowledgment丢失恢复通过 |
| HIA-05 | 七类population未实际调用此native port | population/tool receipts、Rust commit/witness及code/model identity相互吻合 |
| HIA-06 | qualification始终abstain，不是产品admission | 真实caller、source/principal/scope/freshness与final-use control行为证据 |
| HIA-07 | code与模型更新未绑定统一next-use版本 | 新旧操作遵守各自generation/epoch，恢复不换版本、不重复推进 |

产品源码路线先完成**HIA-01→HIA-03→HIA-04→HIA-05**；HIA-03的模型界定可与构建准备并行。HIA-06是后续产品接线，HIA-07在引入更新前完成。HIA-02属于另一条service路线，不应阻塞独立产品构建。

此切片之后才研究整数候选导出、量化误差、任务效益及受约束模型adoption。PRED/CTRL的GRU、diag-SSM浮点实现不会因MEM通过而获得native支持；LEARN改进器的效益也不能由kernel parity推导。

[population]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b98332e42a15986c576b7adbdaf6bd53a10c4d65/scripts/hepta_cells/population.py
[population-owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b98332e42a15986c576b7adbdaf6bd53a10c4d65/scripts/hepta_cells/population_owner.py
[deterministic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b98332e42a15986c576b7adbdaf6bd53a10c4d65/scripts/hepta_cells/deterministic.py
[lifecycle]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b98332e42a15986c576b7adbdaf6bd53a10c4d65/scripts/hepta_cells/lifecycle.py
[semantic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b98332e42a15986c576b7adbdaf6bd53a10c4d65/scripts/hepta_cells/semantic.py
[roles]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/joint_module_roles.json
[toolchain]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/toolchain.json
[model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/memory_model.rs
[adapter]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/memory_model_native.rs
[ffi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/utils/hia-native/src/memory_cell_q12.rs
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/runtime.rs
[contract]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/memory_cell_q12_staged.buffer_contract.json
[driver]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/examples/memory_cell_read.rs
[build]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/build.py
[abi-test]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/tests/test_memory_cell_q12_dot_abi.py
[typed-test]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/memory_model_native_tests.rs
[dot-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/memory_cell_q12_dot.hepta
[clip-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/memory_cell_q12_clip.hepta
[logits-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/memory_cell_q12_logits.hepta
