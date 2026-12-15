# 多模态输出组合研究：计算通道与 HIA 实际能力审计

审计日期：2026-12-14，America/New_York。以下区分本轮实时观察、固定源码事实与建议实现；没有把历史实验或静态配置算作本轮云端计算。

## 结论

现有 Hepta Runtime 已有适合承载研究任务的 Colab/Kaggle 编排源码：固定任务身份、分配、执行、回收和产物校验都有明确入口。初期发现调用超时；随后同一 Runtime 通道恢复，返回真实配置主机，且 `desktop` 已以 Rust 1.96.0 完成原生 solver 编译及独立差分：35 个模型、1,224 个单元全部通过；完整 Cargo workspace 上的 `just test --locked --offline -p codex-hepta-ndu` 随后 166/166 通过，`just fmt` 也成功。`rog` 上确实存在两个 provider 的启动器与账号配置文件，但本轮两次只读 readiness 的原任务均为 `launch_unknown`，按原 key 恢复也未获得 provider 结果。因此**已确认原生 CPU 验证通道，但尚未确认 Colab/Kaggle 账号资格、分配 GPU 或运行云端训练**。未知 provider 提交没有换 key 重放；没有凭空生成账号、设备或训练回执。

HIA 当前适合实现预算核算、离散动作可行性检查、任务状态机、确定性的候选筛选和经过验证的控制代码。当前 Hepta 主线的 primitive Core 类型表没有原生浮点、张量或自动微分类型；现有 Runtime 的原生 F32 Linear 只是受限 CPU 单层算子。因此不能把目前的 HIA Worker 当成已完成的多模态 GPU 训练引擎。完整训练仍需要独立的数值后端与模型实现，之后再按实际热点迁移到 HIA。

## 1. 源码身份与审阅范围

通过 GitHub 的实时 `branches/main` 读取确认：

| 仓库 | 本轮观察到的远端主线提交 | 本轮相关内容 |
| --- | --- | --- |
| hepta-runtime | `70ff5927b1605cef632ea5c15c2bd6847a2d4886` | cloud-compute 路由、两个 provider adapter、HIA 工具协议、受限 F32 Linear |
| Hepta | `167e21a84ee86a46d62b0c9ec600eb25cfb42e14` | primitive Core 类型与操作码、Core 验证器、Agent/自举边界、NDU raw-model 接口 |

只读使用已有检出目录进行源码审阅。所读 hepta-runtime 检出提交为 `1a5782c4cef7e74a24a10e4f252df3875a761c7c`，Hepta 检出提交为 `ba0129e203eea5feb6067ba2e69cdb0c31942618`。在各自检出目录中，针对下列相关文件运行 `git diff --name-status <已观察主线提交> HEAD -- <paths>`：

- Runtime 的 `tools/cloud-compute/`、`README.md`、`docs/HIA_AGENT_NATIVE_MCP.md`、`docs/weight-runtime/NATIVE_LINEAR.md`、`src/mcp/weight_forward.rs` 没有差异。
- Hepta 的 `hepta/hia_opcodes.py`、`hepta/hia_program.py`、`docs/HIA_PROGRAM.md`、`docs/HIA_RAW_MODEL_INTEGRATION_20261104.md`、`docs/HIA_NDU_STRONG_CONTROL_20261107.md` 没有差异。
- 本地新增的 R2 集成说明不属于所观察远端主线，未据此宣称主线或运行中服务已经升级。

没有修改上述两个只读检出目录，没有改变运行时配置或账号权限。

## 2. 本轮实际计算资源发现

### 2.1 初期运行时通道观察（保留历史）

已实际调用以下三个入口：

| 调用 | 实际返回 | 能作出的判断 |
| --- | --- | --- |
| `host_list({})` | `Mcp error: -32603: MCP request timed out` | 未取得配置主机清单 |
| `effective_config({})` | 同上 | 未取得当前生效能力配置 |
| `request_start`，operation 为 `host_list` | 同上；没有返回内部 request ID | 异步发现也未得到可恢复的结果引用 |

这些是连接观察失败，不能推断为 Google/Kaggle 配额耗尽，也不能推断远端没有安装或账号。没有猜测 host alias、网络地址或已有任务身份，没有对未知提交进行重放。异步调用的原始操作键保留在本次调用上下文中，没有换键重试。

### 2.2 当前容器的本地能力

通过 `shutil.which` 和文件存在性检查得到：

| 本地项目 | 观察 |
| --- | --- |
| `hepta-compute` | 未安装在 PATH |
| `hepta-colab-account` | 未安装在 PATH |
| `hepta-kaggle-account` | 未安装在 PATH |
| `hepta-runtime` | 未安装在 PATH |
| 当前用户 `.config/hepta-colab/accounts.json` | 不存在 |
| 当前用户 `.config/hepta-kaggle/accounts.json` | 不存在 |

只检查配置文件是否存在，没有读取或打印任何凭证。

随后使用上述固定源码，在两个独立临时 state 目录实际执行 router 的只读资源评估命令，分别传入 `--provider colab` 与 `--provider kaggle`、`--accelerator T4 --timeout 120 --json`。两次均返回 exit 2：

```json
{"ok":false,"error":{"code":"ACCOUNT_CONFIGURATION_UNAVAILABLE","details":{"provider":"colab"}}}
```

```json
{"ok":false,"error":{"code":"ACCOUNT_CONFIGURATION_UNAVAILABLE","details":{"provider":"kaggle"}}}
```

这些结果只说明当前容器没有 provider 账号配置；不能代替配置好的 Linux worker 上的实际资源评估。此次评估没有创建 notebook、分配 runtime 或发起训练。

### 2.3 同一通道恢复后的实时证据

后续 `host_list` 成功返回 `ai395`、`desktop`、`mac`、`main`、`pocket4`、`rog`、`x230` 等配置别名。主机别名来自实际返回，没有拼接 SSH 地址。只读探测和独立任务的结果为：

| 主机/项目 | 实际观察 | 可据此关闭的缺口 |
| --- | --- | --- |
| `desktop` | Rust 1.96.0 实际运行成功；rustfmt 1.9.0、just 1.51.0、cargo-nextest 0.9.137 可运行 | 可编译原生 driver，具备标准 crate gate 工具 |
| `ai395` | Rust 1.96.0 已安装；未发现 just/provider 启动器 | 备用编译通道，尚未用作本轮验证 |
| `rog` | Rust 1.96.0 已安装；just 1.58.0；两个 provider 启动器及账号配置文件存在 | provider 配置存在性已核验，账号资格尚未核验 |
| 原生 solver | job `1a27806046d-10ced-1c68b` exit 0、日志完整持久；35 models / 1,224 cells PASS | 原生编译及与独立完整策略枚举的差分验证闭合 |
| Rust crate gate | job `1a278148ddd-10ced-1c792` exit 0；标准 just/nextest 路径 166 tests PASS、0 skipped；just fmt/fix exit 0，fix 后源码与锁文件不变 | 包含 6 个新增 solver 单测和 1 个 typed feedback 集成测试 |
| Colab readiness | 原 job `1a2780008cb-10ced-1c619` 为 `launch_unknown`，原 key 重查 `reused=true` | 未取得 provider 结果；没有分配或训练证据 |
| Kaggle readiness | 原 job `1a2780014d1-10ced-1c61c` 为 `launch_unknown`，原 key 重查 `reused=true` | 未取得 provider 结果；没有分配或训练证据 |

provider 任务随后观察到远端 job 目录缺失；此结果不能证明远端评估完成或未执行。没有换身份重复提交，没有读取账号密钥，没有修改基础服务。当前原生验证只需 CPU，未为这项小型离散控制计算占用 GPU。原生差分的精确编译器、源文件和二进制哈希见 `NATIVE_REMOTE_RESULTS.json`、`FORMATTED_MANIFEST.json` 与 `DIFFERENTIAL_RESULTS.json`。最初受阻记录保留在 `DIFFERENTIAL_ATTEMPTS.json`。

## 3. 现有云端编排已经实现的契约

固定主线的 [cloud-compute 说明](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/tools/cloud-compute/README.md)、[router 说明](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/tools/cloud-compute/router/README.md) 与 [router 源码](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/tools/cloud-compute/router/hepta_compute.py) 给出的路径是：

1. Hepta Runtime 在已经配置的 Linux worker 上调用已安装的绝对路径入口。
2. `hepta-compute evaluate` 查询账号资格、现有分配、配额和 adapter readiness。
3. `plan` 固定 Python 源码摘要、任务参数、provider/account、认证身份摘要和产物路径。
4. `execute` 使用原请求 ID 推进原分配与执行，未知结果保持原身份。
5. `inspect` 和 `collect` 观察原任务；校验终态、输出及产物后，只释放该任务实际拥有的 runtime。

当前源码版本是 router 0.1.1、Colab scoped profiles v5、Kaggle batch 0.1.8。它们是独立 Python 工具链；原生 MCP 的 `process_start/status/read` 负责在配置 worker 上承载入口，不应把文档中的 adapter 工具清单当作当前聊天已经注册的工具。

| 项目 | 固定源码契约 |
| --- | --- |
| 路由优先级 | 默认 Kaggle，再 Colab；账号按配置默认值和稳定顺序选择 |
| 设备选项 | router 支持 `T4` 和 `cpu`；分配资格不等于实际硬件成功 |
| 超时 | router 1–43,200 秒；当前 Colab profile 至多 600 秒 |
| Colab 源码及产物 | 最多 262,144 UTF-8 源码字节、32 个声明产物 |
| Kaggle 执行 | 默认 private、internet disabled；必须通过完整 notebook ownership 检查 |
| Collection | 默认 64 MiB，router 上限 1 GiB；日志与任务产物分别保存 |
| 恢复 | 原任务 ID、账号、runtime/kernel/version、runner 身份继续绑定 |
| 结果解释 | `COLLECTED` 是生命周期完成；还要分别判断计算是否成功及实际设备证据 |

Colab 的 600 秒 profile 限制意味着较长训练应设计可恢复的小阶段，保存模型、优化器、随机数状态及精确数据游标，并用真实的科学进展决定下一阶段。不能用一个持续占用资源的任务代替推导与实验设计，也不能通过更换账号或任务身份掩盖不确定的既有提交。

Kaggle adapter 文档明确保留“不透明 notebook ownership 响应会阻止提交”的边界。该条件需要实时 provider 证据，不能由历史配额或离线单测通过来覆盖。[Kaggle adapter 说明](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/tools/cloud-compute/kaggle/README.md)

恢复通道后，已沿实际返回主机和已安装入口尝试两种 provider 的 `evaluate`；它们仍需回收同一任务的真实 readiness 结果，才能生成绑定源码与产物的具体 `plan`。本轮没有为不存在的主机或账号编造可执行命令。

## 4. HIA 与模型训练的实际边界

### 4.1 主线 primitive Core

[`hepta/hia_opcodes.py`](https://github.com/TrillionniumFoundation/Hepta/blob/167e21a84ee86a46d62b0c9ec600eb25cfb42e14/hepta/hia_opcodes.py) 的闭合类型表实际定义为：

- 整数：`i8/i16/i32/i64`、`u8/u16/u32/u64`、64 位 `isize/usize`。
- 其他标量：`bool`、`unit`。
- 资源：`buffer`、`readbuf`、`mutbuf`、`chain`。
- 效应：`alloc`、`read`、`write`、`trap`。

[`hia_program.py`](https://github.com/TrillionniumFoundation/Hepta/blob/167e21a84ee86a46d62b0c9ec600eb25cfb42e14/hepta/hia_program.py) 对不在该闭合表中的类型拒绝准入。这份主线 primitive profile 没有 `f32`、`f64`、张量、反向传播或 CUDA 运算原语。用整数和字节编写软件浮点在计算意义上并非不可能，但没有证据表明本轮审阅版本已交付可用的数值训练栈。

[HIA Core/Agent 说明](https://github.com/TrillionniumFoundation/Hepta/blob/167e21a84ee86a46d62b0c9ec600eb25cfb42e14/docs/HIA_PROGRAM.md) 明确区分类型/资源验证、独立解释器、受限原生编译与完整 Agent 服务。它不能由一个标量程序的通过结果推出全模型训练正确性。

### 4.2 Runtime 中的数值运算

Runtime 的 [F32 Linear 实现契约](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/docs/weight-runtime/NATIVE_LINEAR.md) 是实际 Rust CPU 算术：`input × weightᵀ + bias`，但仅限一层显式 F32 张量。限制包括 1–64 个输入行、每维至多 4,096、至多 1,048,576 个权重和 16,777,216 次 multiply-add。该算子不载入任意模型图、不训练权重，也没有 tokenization 或通用 GPU 后端。

[Runtime README](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/README.md) 的 resident weight workbench 是独立的 CPU 模型研究路径，允许有界探测与精确候选权重编辑；它不构成训练器。HIA 的 [Agent 工具集成](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/docs/HIA_AGENT_NATIVE_MCP.md) 也需要显式安装和固定 Worker 身份。

### 4.3 对输出组合研究的实现建议

| 层次 | 当前可采用的实现 | HIA 的直接作用 | 仍需的证据 |
| --- | --- | --- | --- |
| 模态编码器与生成器 | 经过验证的张量/自动微分后端 | 后续承接有真实热点数据的算子 | text/audio/image/video 的实际 forward、backward 和解码 |
| 动态价值与策略训练 | 先保留可复现数值参考实现 | 有限动作评估和确定性子程序 | 独立数据、相同预算基线、梯度与数值稳定性 |
| 组合可行域 | 显式整数预算、动作 mask、终止规则 | 有界预算扣减、资源所有权、确定性拒绝路径 | 原始状态与动作重放、溢出及边界语义 |
| 原生优化 | 先测总成本，再选择迁移对象 | 控制热路径、缓存与候选选择 | 编译、验证、切换和失败成本后的净收益 |
| 云实验生命周期 | 现有 runtime + cloud-compute router | 未来可原生化稳定接口 | 当前真实分配、设备算术、终态和产物回收 |

若先将组合权重离散化到整数格点，HIA 可以表达严格可行的预算与动作检查。不过格点最优只是该离散问题的最优，不能据此宣布连续控制问题达到全局最优。浮点连续控制、协方差估计、梯度训练与模型执行必须保持清楚的数值语义和误差界。

### 4.4 可直接对接当前 solver 的 HIA 边界

当前实现最适合先迁移的是精确的整数可行性 mask，而不是浮点 Bellman 价值。对状态 `s`、剩余预算 `b`、剩余步数 `h`、动作 `a`，先要求 `emit_units(s) <= b`；细化动作还要求 `h > 0`、`cost_units(a) <= b`，以及每个可能后继 `s′` 都满足 `emit_units(s′) <= b - cost_units(a)`。先比较再做无符号减法，避免预算下溢。当前 Rust profile 已在边界验证每条 outcome 的概率严格为正，因此该已验证输入上的后继遍历、预算比较和 mask 合成只需要整数、布尔与有界缓冲区。概率、单位和模型摘要的验证必须先完成；HIA mask 不能为未经验证的转移模型提供正确性背书。

本轮已沿这个边界实现并真实执行一个有界 HIA 小核，详见 `hia_reserve/README.md` 与 `hia_reserve/NATIVE_RESULTS.json`。接口为 20 个 u32 标量返回 bool，预算上限 4,096、最多 16 个后继；分支先验证预算，再做 checked subtraction。126 个固定边界及多后继案例由独立 Python predicate、实际 Rust Bellman solver 与 HIA 原生镜像对照：70 个准入、56 个拒绝，全部一致；Rust 侧含 117 个有效模型与 9 个无效 profile 拒绝。HIA 同一镜像执行两轮共 252 次调用、零 mismatch。实际 Core admission、direct x86-64 编译、GNU ld 2.42 链接和执行回执已回收；不是将 Rust 函数改名为 HIA。

这关闭了整数 reserve mask 的有限原生执行与交叉验证缺口。它没有证明编译器对所有输入的语义精化；encoding check 使用同一实现，20 参数程序超过当前独立 Safe Core SMT profile。镜像两臂相同，evaluation 为 unchanged，没有性能或净收益声明，也没有采用部署。完整目标文件已无损保存；provider 已保留并执行完整 shared image，但本地最后一页与更大 raw measurement 的尾部仍沿原 read job 等待回收。两份完整的逐案例 native report 已取得并逐项核验，未用不完整二进制伪装完整产物。全浮点 Bellman、张量及 GPU 训练仍不属于这次 HIA 小核实现。

未来若将价值近似为定点数，可以先给出误差门槛再实现。对于固定正风险厌恶系数，熵确定性等价的单调性和平移等变性直接推出其在无穷范数下为 1-Lipschitz；最大化操作也具有此性质。因此在相同的精确可行性 mask 下，若终值误差至多 `epsilon_0`、每层总数值误差至多 `epsilon`，有限 `H` 层的值误差至多 `epsilon_0 + H * epsilon`。动作价值误差界为 `delta` 时，只有最佳动作与次佳动作的间隔严格大于 `2 * delta`，才能保证近似计算保留相同最优动作；无法认证该间隔时应回退参考数值路径；确实相等时保留参考实现的确定性规则。这是未来实现的分析条件，不是当前 HIA 定点 exp/log 已交付或加速收益为正的证据。

## 5. 本轮未闭合项及可验证的关闭条件

| 项目 | 本轮状态 | 关闭条件 |
| --- | --- | --- |
| Runtime 实时资源发现 | CLOSED：初期超时后，真实主机发现与 desktop 原生任务已成功 | 已有当前配置别名、可达性及真实执行回执 |
| Colab/Kaggle 可执行任务 | UNVERIFIED：rog 配置存在；原 readiness 任务 launch_unknown；无远端分配证据 | 真实 `evaluate → plan → execute → collect` 原任务链完整 |
| 云端 GPU 算术 | NOT RUN | 工作负载报告真实设备、完成指定设备算术、保存结果及数值检查 |
| HIA 整数 reserve mask 有限验证 | CLOSED：126 个案例与 Python/实际 Rust 一致；HIA 两轮共 252 次真实调用，零 mismatch | 已有源码、固定 workload、真实原生回执、完整逐案例报告及目标文件 |
| HIA 完整原始产物本地回收 | PARTIAL：完整 object 与逐案例报告已回收；shared image 尾页与 raw measurement 尾部原 read job 未闭合 | 沿原 job 回收完整字节并核对 provider 的完整 artifact digest |
| 多模态训练后端 | 未由 Runtime 或 HIA 当前类型表提供 | 实际编码器、生成器、梯度、优化器、checkpoint 恢复与独立评测 |
| HIA 数值加速收益 | 未测量 | 相同语义、同预算、全生命周期成本比较；保留慢例和失败 |
| HIA 原生完整训练 | OPEN | 明确浮点/张量/设备/自动微分实现及端到端模型验证 |

本轮查验没有更改生产服务、账号配置、权限或 provider 配额，没有把 `ready`、文档声明、历史回执或生命周期完成标志当作新实验成功。以上阻塞不影响继续完成数学推导、局部最优性检查和本地数值反例；它们限制的是云端实证与原生训练的完成声明。
