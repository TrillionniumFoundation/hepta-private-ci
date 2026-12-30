# SharedEncoder 代际与缓存失效边界的补充审查

本次直接读取的代码固定在基底 `e468c34cfab97c3649c9cfb0082ae7f02823c311`；后继控制源码为 `4047df0d4fcc2d60bd3b5c9a129f30d8c60952fe`。下述是源码核对与**待执行**回归设计，不是新的 native 通过回执。

## 1. 实际 batch 的 generation 从哪里来

`hepta-neuron/src/shared_encoder.rs`（blob `de693d7e60bbee25ce132f63c6c93d643e65f5a7`）中，`SharedEncoderOwnerV1` 在构造时固定 encoder digest 和 generation；`encode_for_cells` 在调用 driver 前检查请求身份，调用 driver 一次，再检查返回的 request/encoder/generation/input/feature digest。只有完成这些检查后才构造字段私有的 `SharedFeatureBatchV1`。批次没有“更新 generation”的公开 API。

`from_runtime_config` 从 `NeuronRuntimeConfigV1` 的 encoder/generation 建立同一个 owner；它没有迁移或采用能力。对应 runtime 配置定义位于 `runtime_types.rs`（blob `9cc2f10905d4c702f460f5879b6eead69298fd4e`）。配置字段、native kernel、generation、head digest 和 calibration 有各自的一致性检查，不能用改配置字段代替实际宿主授权。

因此：

- 当前 numeric head 升代后，旧 SharedEncoder owner 仍是旧 generation。
- 给旧 owner 发送新代请求必须在进入 driver 前失败。
- 合法新代 batch 必须由匹配当前契约的真实 owner/driver 调用产生；不能复制旧 batch 再改标签。
- encoder 权重内容可以不变，但本次调用使用的 owner generation 和真实输出身份仍须匹配。
- 本语义入口不会创建、安装或批准新运行时 owner。

新增 `an_old_encoder_owner_cannot_retag_outputs_and_a_new_owner_really_calls_its_driver` 保留旧 owner、实际执行一次旧 batch，向它发新代请求并检查 driver 计数不增加；随后创建明确的新 owner、实际执行一次 driver、检查新 batch 身份。旧 batch 被语义 resolver 拒绝，新 batch 可继续。driver 是明确的 Echo 夹具；这是原生产类型/方法的机制控制，不能宣称已经在普通 CLI 安装实际模型 backend。另一个已有控制真实发布 generation 9 head 并只接受新生成的对应 batch。

## 2. 已核对的实际运行路径与剩余采用边界

| 固定源码 | 已有行为 | 本轮不能据此声称的内容 |
|---|---|---|
| `hepta-neuron/src/bin/hepta-cell-population/models.rs`, blob `f8ccc8057eb200f8be88d5607e53005ccb2312cd` | 非测试程序按显式 encoder generation 建 owner，真实调用 `encode_for_cells`，然后算 head | driver 是 IdentityEncoder；这不是有用的新编码器，也不是普通 Agentd 的已授权在线 head 升代 |
| `hepta-infer-worker-host/src/neuron_feature_control_v2.rs`, blob `5c9d45924ffa8696f64413b750213ce3d37c0068` | 真正 FinalUse、worker WAL、durable inference control、实际 backend 与 receipt；严格绑定 worker/plan/request/runtime 身份 | 返回 `NeuronFeatureReceiptV1`，不是本语义接口的 `SharedFeatureBatchV1`；不能自动重贴 generation |
| `hepta-infer-worker-host/src/sequence_reader_provider_v1.rs`, blob `a9e2eea9894ddc5b2218e4ac9d106c8aed5cc026` | 持有真实 sequence/selected head，重建完整 plan 后进入上述已授权路径 | sequence runtime 和 head 合同不同于 ridge payload；不能仅凭新语义记录替换其 provider/head |
| `hepta-agentd/src/neuron_runtime.rs`, blob `58b196367826f87b9a0c65f7d24fd229b8d47413` | Agentd 持有原 NeuronRuntime/inference-control，tick 与 journal rollover/recovery 保持原 owner | 未在这个对象中加入或声称存在自动 CellHead semantic-record 安装/采用 |

对普通生产路径，宿主仍需要真实的 selected model/driver、适合当前 head 的运行配置和最终采用授权。这个边界是实际配置/执行/采用资源的需求，不是增加一个转发 trait 就能关闭的缺口。本轮未放宽 Native/FinalUse/lease/generation/journal 合同，未伪造 worker receipt 或 Ready。

## 3. CURRENT 失效与磁盘载荷替换不是同一事件

新记录复用原 `RevalidatingCandidate` 合同：缓存的是已对独立 pin 验证的不可变 bytes/decoded value。每次使用重新检查实际 CURRENT、full manifest、selection 和 bundle/component 身份；它不从同名磁盘文件自动换入新内容。

实际 full V2 owner 读取 `manifests/{manifest_digest}.manifest-v2`，绑定同一 CURRENT 中的 Register、原 publication checkpoint 与 ACK。见 `hepta-learning-artifacts/src/owner_manifest_record.rs`，blob `9fee0e0adee2eeb2d8084f9e892d15ade65ee76c`。这里验证 canonical manifest body 和原 checkpoint；它不为缓存消费者重读全部 payload tensor bytes。

新增控制分别处理两条路径：

1. 已加载后，删除 base、adapter、head 或 semantic record 任一真实 full-manifest body。后续 resolver 必须失败并关闭；这是逐组件 owner readback，不能依赖先前成功的 cached view。
2. 已加载后，把磁盘上的 semantic payload 改成同长度的错误 generation。新的冷载必须因 payload pin 失败；已有缓存不能换入新含义，在新 CURRENT/manifest/selection 检查通过时仍只能返回原来验证的声明和 digest。

第二条**不声称磁盘替换会自动撤销已加载的原始不可变值**。若宿主把发现文件篡改视为全局停用条件，须使用现有 `close`/独立撤回或宿主策略处理；这里没有发明全局 poison 状态。该边界保持了原 CellHead cache 合同，同时阻止“同路径新 bytes”偷换语义。

## 4. selection 与 lambda 的补充控制

- 真正轮换到另一 fixture selector key/trust，旧 resolver 关闭；只有在新 trust 下重新签名并冷载，才能读取同一原内容。选择权限仍只限内容加载。
- 实际 registry append 后，未过期但绑定旧 CURRENT 的 selection 必须拒绝；使用当前签名重新冷载后可读取仍合法的原记录。
- lambda 为 0、负值或超过原 prior 上界必须拒绝。已选声明的 prior 与实际 solver 传入的不同 lambda 也必须拒绝。
- 在 canonical body 中替换为另一个合法 lambda、却保留原 contract pin，不能获得 capability。
- 明确声明一个有界的新 lambda 可以生成新的 record/contract/prior；这不是修改已选记录，也不是篡改原统计。没有新超参数搜索或重跑冻结实验。

这些新增控制将总数从 13 项增至 **19 项待执行**。生产逻辑仍为前一提交的 5 个文件，没有新增依赖、没有更新正在排队的 Cargo/Bazel 锁，也没有启动第二个 Rust 队列。
