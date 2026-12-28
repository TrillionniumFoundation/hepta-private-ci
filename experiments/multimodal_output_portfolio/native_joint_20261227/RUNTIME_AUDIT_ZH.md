# NDU 多模态运行时、输入桥与 HIA 审计

日期：2026-12-27（America/New_York）。固定主干为 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。本文区分固定 main、最近研究分支、实际测试与生产启用状态。机器私有路径、认证材料和真实云账户名称不进入报告。

**主目标已有可复用的联合效用原语与研究分支实现。关键工程出口是把已有输入桥、联合行动估值与终端生成合同接到同一冻结版本，再验证实际完整执行。文档愿景与某个类型存在不能替代真实调用证据。**

## 1. main 与近期研究

| 研究分支 | 相对固定 main 的 ahead/behind | 实际相关增量 | 仍不代表 |
| --- | ---: | --- | --- |
| `research/ndu-joint-portfolio-20261226-61f530` | 27/90 | joint_portfolio、joint_emission、MP1 接口、轨迹测试 | 自然四模态 decoder 或 Agentd 已启用 |
| `research/ndu-output-control-20261227-84ab` | 22/52 | root-moment 控制、生成器/控制器联合训练与实际计算记录 | digit token/8×8 图像即完整自然语言、音频、视频模型 |
| `research/ndu-tv-stage1-20261227-84ab` | 1/53 | entropic sensitivity helper 与测试 | 经验联合律等于真实总体 |
| `research/ndu-stem-main-0ee2e903-282018` | 8/1 | binary32→Q24、按模态名输入与共享 Encoder 组合 | learned adapter 或全 Encoder 反向训练 |

ahead/behind 是祖先关系，不等于独立科学贡献数。compare 返回 changed files 分别为 181、300、5、8；返回 300 条的分支不声称完整文件库存。精确观察投影及已返回路径在 [RUNTIME_OBSERVATIONS.json](RUNTIME_OBSERVATIONS.json)。

固定 main 的 NDU lib 导出 feedback-generation，但没有上述 joint-portfolio 组合接口。主干 MP1 比较 supplied utilities、登记 MAC、要求实际执行确认；它本身不解 Bellman，也不执行 decoder。新 joint 分支已实现组合接缝，不能因 main 缺少该文件而宣称研究从未存在。

- [固定 main NDU 导出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/lib.rs)
- [固定 main MP1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/modality_portfolio.rs)
- [joint valuator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e802aa9b714ecb400f4489b619693816728859d/codex-rs/hepta-ndu/src/joint_portfolio.rs)
- [joint terminal emission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e802aa9b714ecb400f4489b619693816728859d/codex-rs/hepta-ndu/src/joint_emission.rs)

## 2. 估值与实际执行边界

JointPortfolioValuatorV1 检查 snapshot、objective、generation context、target/contract，再以同一不可变 model/continuation 估值全部合法 refinement，只调用一次 MP1 choose。缺少合法动作支持会报错，不补零；非法动作的零仅是协议占位。

choose_joint_emit 把 Emit 放入同一联合估值表，要求专用 terminal、terminal continuation 恰为零，并拒绝 refinement 直接指向该 terminal。实际 decoder acknowledgement 仍保留，预测不代替输出。

还需分别核对 generation context 的统计充分性，整个 episode 的 model/target/eta 冻结，continuation 与当前状态/horizon/效用单位的一致性，以及估值、refinement、decoder、传输的完整 wall time。结构 work units/MAC 不提供实际延迟保证。

主干 AgentdNeuronOwner 明确说明构造 owner 不表示接入 daemon startup：[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-agentd/src/neuron_runtime.rs)。

本轮集成 checkout 对全部 `codex-rs/**/*.rs` 的 joint 符号扫描中，非测试调用可见于 `hepta-ndu/src/joint_episode.rs:65` 创建 valuator、`:103` 包装 choose_joint_emit；尚未找到 production runner 使用 episode 的证据。finite joint solver 的可见调用在 `hepta-ndu/tests/joint_portfolio_trajectory.rs:420`，测试 joint choose 在 `:518`；实现入口为 `joint_emission.rs:166`、`joint_portfolio.rs:217`。新 risk planner 的可见 caller 仍是测试。这个结论限定于当时已检出的 Rust 源码与所搜索符号，不外推为全部未检出分支或动态系统的证明。

## 3. F32LE→Q24→shared Encoder 的独立源码审查

审阅 e6be547a 的三个实现模块和四个测试文件，没有在所审数值、shape、mask、单次 driver 调用合同中发现逻辑缺陷。本小节是源码审查，不冒充本审计 agent 已运行 Rust 测试；集成测试由协调 agent 分别记录。

`f32_word_to_q24_v1` 解析 binary32 bits，先拒绝 NaN/Inf，再在舍入前拒绝有限 [-8,8] 域外数。整数 nearest/ties-to-even 得到 scale 2^24 的 i64；±0、subnormal 和小于半 tick 的 normal 转为 0。最大左移为 4，中间 u32 不溢出。转换 RNE 与既有 affine 乘加的 toward-zero 截断是两个步骤，负 3/4 tick 测试验证此边界。

绑定保留 source model/contract、target Encoder、generation、stem manifest、模态/张量名与宽度。输入可乱序但按名称匹配；E64 的 text,image,audio,video 不会按位置误映射为 MP1 的 text,audio,image,video。

present 张量必须 rank one、shape 恰为 projector width、字节数为 4*width，检查全部坐标，不静默 flatten 或只检查投影用到的值。重复/未知/空模态集合拒绝。missing 的零投影加显式 Q24 mask，区分 present 零向量。raw F32 digest 保留 +0/-0 原 word；按 manifest 顺序计算，packet 排列不影响绑定。

owner generation/digest、source binding、转换与 stem 错误在 driver 前拒绝。进入 shared owner 后 driver/输出失败可能已发生一次实际调用，适配器不隐式重试；各 Cell 引用共享 feature storage。

审阅到 25 个普通测试函数与 1 个显式 ignored 私有 E64 测试。后者要求原 ZIP 派生 fixture 完整 SHA，检查 16 packet、49152 unit words；使用固定测试投影和 capture driver，打印 new_neural_encoder_forwards=0。普通测试通过不能把 ignored 测试记为执行，私有 fixture 测试通过也不证明 learned projection。projector 参数上限仍适用，不能用稠密768×768投影绕过规模合同。

[数值转换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6be547a/codex-rs/hepta-neuron/src/f32_q24_input.rs)、[命名输入桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6be547a/codex-rs/hepta-neuron/src/multimodal_f32_input.rs)、[共享组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6be547a/codex-rs/hepta-neuron/src/multimodal_shared_encoder.rs)、[E64测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6be547a/codex-rs/hepta-neuron/src/multimodal_f32_e64_tests.rs)。

## 4. 本轮实际 HIA 发现与新原语

当前 h 工具的 manifest/backend describe/read 实际可达。选择的 target 为 x86_64-unknown-linux-gnu、backend 为 direct-linux-x86_64。ABI v1 是 integer/bool scalar 与至多一个结果；v2 提供显式 readbuf/mutbuf snapshots。列出的 opcode 是整数、布尔、分支/调用与 buffer；未列原生 float/tensor/GPU opcode。shared linking 使用 linker，没有外部 assembler 或 LLVM codegen。worker 仍 hosted Python，universal backend refinement 没有被证明。

这些发现只确认当前合同；本轮随后实际新增并完成风险加权二状态行核。最终源为 `hia/range_proved_wrap/risk_weighted_row.hia`：质量全 u32、核整数 <=2^24、实值尺度分别2^24/2^16，输出尺度2^40。入口 guard 保证合法乘加和<2^57，u64MAX作为越界 sentinel。受 guard 的 wrap 与数学整数运算严格等价。

最终 Core dff0fa826b0a…、ELF c75a06bc6be3… 三项 Core admission、encoding、独立 lowering refinement 均 proved，且绑定同一实际执行 artifact。170个冻结case的两次原生观测共340项全部通过独立 Fraction 对照，包含边界、随机、拒绝、恒等与>1系数。前两版 checked cast/checked multiply 不在 Safe Core profile 的 unsupported 原始诊断保留。

完整合同、all-input 证明范围和假设、实际运行链、原始及压缩 SHA、复核方式见 [HIA新核说明](hia/README_ZH.md)、[独立重放](hia/range_proved_wrap/ORACLE_REPLAY.json)。该核没有计算指数、归一化或神经网络；输出可能超出下一步质量输入域，跨步缩放与保留总mass必须单独实现。它的成功不证明全语言、全filter、GPU、autograd 或完整四模态模型已完成。

joint 分支已有 correlated two-process Hamiltonian 核和282个历史case记录；本轮使用全新身份，没有借用旧运行。[前序核合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/hia/README.md)。

## 5. 正式云池与构建资源实测

本轮在已配置 operator 执行 `hepta-compute evaluate --accelerator cpu --timeout 20 --json`，完成于2026-12-28 00:14:29 UTC，即纽约12月27日19:14:29。三组 Colab 均 ready=false/authenticated=false/AUTH_KEYRING_LOCKED，三组 Kaggle 均 ready=false/authenticated=false/HTTP_ERROR。命令 ok=true表示发现成功，不表示可分配。

该发现没有分配云计算任务，也未修改 keyring、token 或 allowlist。前序分支记录的一个 Colab训练成功并释放，与本次较晚观察不冲突：[前序计算记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c689b229/experiments/multimodal_output_portfolio/continuation_20261227/compute/README_COMPUTE_ZH.md)。不能用旧成功记录替代本次可用性。

| 主机 | 当次空闲字节 | Rust/Cargo | just | 已安装编号工具链 |
| --- | ---: | --- | --- | --- |
| rog | 320295264256 | 1.100.0/1.100.0 | 1.58.0 | 1.95、1.96、1.99 |
| main | 424200224768 | 1.95.0/1.95.0 | 探测PATH未见 | 1.95、1.96、1.99 |

这些是只读快照，不是独占预约。名称匹配的 rog 审计目录经检查并非Git repository，不能借作worktree基座；git status失败时dirty未知，不能把空输出当干净。该检查未修改任何已有任务目录。

## 6. 可具体推进的出口与恢复记录

优先复用近期 joint-portfolio、terminal emission、F32输入桥和sensitivity增量，在同一冻结版本执行crate级回归。真实模型仍需要自然E64原始bank、兼容learned adapter、真实四模态decoder、独立评价数据；冻结bank没有原Encoder的autograd图，只训练其后模块不能称已联合更新原Encoder。

HIA 对已明确域、舍入/overflow/误差边界的小型控制原语已有本轮实际价值；原生算术核、模型质量、跨主机生产调用需分别验收。

本地workspace满盘导致执行环境重建。本轮源码和证据从保留内容恢复：三个HIA源码、4417字节原build_inputs脚本、v1/v3完整measurement及压缩包均重新核对原SHA；没有重起原生计算。重放器重新写入并运行，结果绑定其当前脚本SHA。原始服务回执与精确科学输入身份保持不变。
