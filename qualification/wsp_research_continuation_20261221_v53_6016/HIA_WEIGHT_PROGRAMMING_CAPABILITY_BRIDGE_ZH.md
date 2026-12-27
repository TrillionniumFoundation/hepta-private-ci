# HIA 权重编程：当前真实能力、双重语义门与下一实现接缝

状态：本轮为已公布契约、当前主线和原始控制回执的读取与静态推导。没有调用新的编译、模型前向、权重编辑、训练、slot 采用或生产服务。原件为 `ROOT_HIA_LIVE_CONTRACT_ORIGINALS.json`，111272 字节，SHA256 `1f79824cf9c2adb0ed956ce54fc2459532b7a8a119417ec5726d2f8421048fca`。

## 1. 三层能力必须分别核对

| 层 | 本轮实际来源 | 能确认的范围 |
|---|---|---|
| Hepta 主线语言 | commit `a2bc7dd6d479ca667098b83bc4c9fcce87e92580` 的 `docs/hia-opcode-catalog.v9.json`；Git blob `a61f1a76cf756d2d8eb03b7976fb352ea855d244` | v9 有整数、布尔、buffer、borrow、call 等操作。该 catalog 没有 F32/F64 算术 opcode。仓库语言定义不等于当前服务已安装的语言版本。 |
| 已公布的 HIA 服务契约 | catalog `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`；backend profile SHA `8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee` | 支持 Core v1–v8；外部入口为整数/布尔标量输入、最多一个标量或 unit 结果。内部有 buffer、borrow、call。目标为 Linux x86-64，SysV AMD64 LP64。 |
| 公布的权重工具 | 本轮保留的工具说明，未调用工具 | `weight_linear_forward` 明确是 Rust 的有限 F32 顺序线性前向；`weight_artifact_patch` 是 safetensors 单张量有限字节修改；不能据工具名把它们称作 HIA 实现或完整 Hepta Actor。 |

当前 hepta-runtime 主线固定为 `7c9ed8d93ea3e5b976375315abef3526135ece5b`；hepta-private-ci 主线固定为 `7e6060e2290d126527565933ba74a50836990ed0`。本次使用这些返回的完整对象记录版本，没有推断其它工作线程或未读取分支的状态。

对应主线来源：[Hepta v9 catalog](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/docs/hia-opcode-catalog.v9.json)、[HeptaRuntime commit](https://github.com/TrillionniumFoundation/hepta-runtime/commit/7c9ed8d93ea3e5b976375315abef3526135ece5b)。私有运行契约的完整原件保存在上述 JSON，摘要不能代替原件。

## 2. 已保留的 profile 与可执行服务不是同一事实

本轮 manifest 和五份 profile 的原件读取均成功。单独的 backend describe 返回 observation unknown 后，只观察同一个原始 job `1a201b8904a-ffbe-249b`，没有重新发起 describe。其权威终态为 failed、exit 127、terminal publication confirmed；启动错误是安装解释器路径不存在，stdout/stderr 都是完整空流。没有编译或科学计算执行。

因此，本轮确认的是这些服务公布并保留的合同，而不是服务启动或原生执行已恢复。另建隔离研究编译环境与更改共享服务安装是不同操作；本轮没有修改共享服务配置，也没有把失败转换为一个成功调用。

## 3. 当前机器验证的精确边界

公布的 validation profile SHA 为 `32cab06e6b8b75e9afb7aea35041e69c6ab002b8084930c8fa6477b07d1f7b32`。它明确区分 Core admission、重导出编码核对、行为等价与独立 native refinement。通用 canonical Core-to-machine refinement 仍标记 unsupported。

独立 native refinement 当前限制为一个无环 unsigned 标量函数，无借用/foreign 外部入口，最多 6 个 ABI 参数字、64 个操作、16 个 block、16384 字节 stack，验证对象是保留的确切 Core/object/final ELF。它不允许从若干数值样本通过推导出全输入机器正确性。

这对精确逆像求解的直接影响是：26-limb 有符号有理数端点、多字长除法和循环扫描可以先设计为内部 buffer/call 程序，但不能直接声称已经拥有通用 26-limb 外部 ABI 或覆盖整个循环的现有机器证明。有限固定输入入口可以用于资格试验，必须同时报告入口范围、编译器身份、实测覆盖与未证明的通用部分。

## 4. 程序正确性与有意改变模型行为采用两道门

记固定推理程序为 P，参数为 θ，输入为 x。编译正确性应连接：

`native(P, θ, x)` 与 `Core(P, θ, x)` 在同一明确的数值合同下具有要求的语义关系。

权重修复则有意把 θ 改为 θ′，通常不应要求 `Core(P, θ, x) == Core(P, θ′, x)`。否则真正修复错误动作的候选都会被“等价门”排除。权重门应检查的是参数域、行为保留要求、真实价值与修改成本；编译门检查的是实现是否忠实执行所声明的行为。

可审查的组合次序是：

1. 固定程序 P、参数布局、数值语义、完整输入与状态轴。
2. 用解析结构把有限行为/价值要求转成显式参数约束，保留规划前提和全部不可行结果。
3. 生成 θ′ 的确切存储字；修改工件身份和求解器的连续点分开记录。
4. 在已限定的实现关系下核对实际 θ′，核验全部质量要求与资源费用。
5. 只在对应研究 owner 的完整门通过后，才提交该确切候选；失败恢复其原始父工件。

若候选同时改变 P 与 θ，必须分别验证程序修改及参数修改的组合，不能沿用旧 P 的数值界。当前 Q56 原生端点与软件逆像的关系只覆盖固定保存 H、顺序 RN64 Q 头和相应参数字，不能扩大为整个 Actor 的编译正确性。

## 5. 真实目标编译应复用已经得到的策略分段

固定隐藏表示、合法 mask、其它参数和 first-legal argmax 时，单坐标顺序舍入头的每个状态最多切换一次动作。因此一个 319 状态编辑族最多有 320 个完整策略区域。一个边界上的多个状态变化必须同时应用，safe→safe 变化也必须保留；只保存“安全集合是否通过”会漏掉价值变化。

V52 已完成的 Q56 两端点在 319 状态上逐字同策略，加上单调性证明，排除了在该 4339 字区间内继续搜索相同固定策略价值收益的必要。全部 147 族的新编译应以共同父 563a 的参数为基准，保留 52 个原几何空族和 95 个非空族；不能把 Q56 的 e6 父参数推广到所有坐标。

当前真实全部 147 族程序正在独立冻结，不把其 SOURCE_ONLY 存在视为已运行。即使未来每个策略区域都被完整枚举，也只得到原单坐标族的有限规划问题；它不自动给联合多坐标、表示修改、Reset 或全局 NDU 的最优解。

当 NDU 的全体 organ、contribution 轴、输入次序、feasibility posture、全部 hard gate、资源项和评价 law 都固定，并且数值价值只经完整策略依赖参数时，同一策略区域可复用价值。若 NDU 还使用连续 Q、softmax、仓位、置信度、参数范数或候选自身的状态律，就必须把这些量保留在目标和门中。当前消费者的 Q32 聚合也不能消除量化前的 hard floor。

## 6. 工件恢复与动态状态恢复分别建模

完整执行状态至少为 `(P, θ, z, ω, generation, epoch)`，其中 z 包含动态 Belief、Reset/FIFO 等状态，ω 包含 law、布局和控制配置。只恢复 θ 的文件字节，并不必然恢复已经推进的 z 或已经改变的外部行为。

离线研究可以在冻结 z/ω 的副本上评价候选，让实际 owner 保持不变；这样失败后丢弃候选即可保留父状态。若未来在线采用候选，必须明确采用点所对应的完整状态与 owner 版本。恢复旧权重时，要同时处理适用的状态快照或原语义重放，不能把文件逆向 patch 的成功写成所有动态状态已恢复。

已有研究 owner 的正常质量失败恢复可以继续复用它已验证的范围。本轮没有开展进程终止、崩溃注入或故障重放试验，也没有把此前未完成的这类资格写成通过。

## 7. 下一项可交付的原生增量

优先实现精确 F32 投影的整数内核：保持已资格化的开放/闭合端点、负数方向、零、有限最大值、subnormal、24-bit 小商以及有界 limb 语义。源代码接口先明确可由当前 HIA 表达的部分；超过现有外部 ABI 或独立机器验证范围的部分保留显式边界。

随后把此内核接入共同父 checkpoint 的完整状态逆像结果，而非重新训练同一个已排除的受限目标。编译、功能资格、真实输入运行、端到端质量与自动 owner 采用分别给出独立原始回执。它们的完成度必须由实际结果推进。
