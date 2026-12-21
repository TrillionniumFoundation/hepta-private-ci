# HIA 当前原生路径与旧 NDU 算子的最小恢复方案

## 结论与执行边界

已从固定 Git 源码找回可用的原生生成入口，以及本项目已经构造并完成有理参考验证的 Q16 NDU Core。旧 Python 路径缺失只能说明该次具体入口失败，不能推出 HIA 当前不可用。下一步应由 ROOT 读取当前安装身份，绑定已有解释器、源码与链接器，再对原来的 14 个有效输入做一次有界原生功能验证。无需重建 Core、重算已经正常完成的参考解，或安装一个未经核对的新版本。

本交付仅含源码、静态数学与普通身份元数据审阅；没有 H、解释器、编译器、原生程序、模型、求解器或接收器执行，没有 Git ref 变动。SOURCE_READSET.json 逐件区分全文语义阅读、局部阅读与只做完整字节/结构读取。ROOT_READONLY_AND_FIXED_FUNCTIONAL_PLAN.json 是待绑定运行资产的准备合同，ready_for_dispatch=false；其中 null 是阻断条件，不能视为允许任意值。

固定源码快照如下：

| 仓库 | 固定提交 | 本次用途 |
|---|---|---|
| TrillionniumFoundation/Hepta | a2bc7dd6d479ca667098b83bc4c9fcce87e92580 | 包安装、CLI、Core 验证和原生代码生成入口 |
| TrillionniumFoundation/hepta-runtime | 7c9ed8d93ea3e5b976375315abef3526135ece5b | 当前发行说明、worker 安装契约、两个已有 HIA 示例的实际语义 |
| hepta-private-ci 研究分支 | 630e548d412ea6965b2c67aa48e7845902d44b95 | 旧 Q16 Core、已经完成的参考结果及两类历史运行记录 |

这些是源码身份，不是远端实际安装身份。两仓库正常返回的 GitHub Releases 列表均为空；这不能推断没有 Actions 构建产物或没有已安装二进制。

## 1. 当前安装方式与准确命令入口

Hepta 的 pyproject.toml 声明 hia-core 0.3.0、Python >=3.11、基本依赖为空，并将 hia 命令指向 hepta.cli:hia_main。setup.py 将明确列出的资源装入 hepta/_data；这不等于同时安装本地原生编译器或各个 Rust 桥接可执行文件。相关源分别是 ca913dcef0c60ef1b3d27447e25f732e4dcd517f 与 b80f608b66c9e72f268e78ebfcfab9b149fe2de1。

已全文读取 CLI 183883fc021a06fb03b346419b91fe1ebfd1ac6c 与 __main__ f07508daac712edeb9f837dabf5fd580015407da。准确模块入口是：

```text
<已核实际 Python> -B -E -s -m hepta verify <原 Core.json>
<已核实际 Python> -B -E -s -m hepta build <原 Core.json> --backend native --kind object --output <独占新 object 路径>
```

这里展示的是绑定后 argv 的结构，没有调用。hepta.cli 本身没有模块 main 调用，不能将 python -m hepta.cli 当作已工作的 CLI。这个 CLI 的 build 是 object 输出；共享库路线应使用下述已经核对的 Python API。

Hepta 的 release describe/check 工具描述当前发行边界，并未证明任何机器已经安装完成。当前文档保留 Python 构建依赖与 whole_native_delivery=false。Runtime 的发行说明是手动 workflow_dispatch 构建与限期保存的源码绑定工件，不是 GitHub Releases、npm/crates/Homebrew 发布或自动主机部署。Runtime 的 hia-worker.example.json 中 /opt/hepta-venv/bin/python3 与 /opt/hepta-source 都只是模板。

Runtime 的当前 worker 契约支持用实际安装解释器和实际工作目录读取：

```text
<已核实际 Python> -B -E -s -m hepta.hia_agent_worker --installation-manifest
```

仍需完整绑定实际 worker、backend、catalog 和其原生 helper 清单，不能把仓库 HEAD 代替这些身份。对应依据是 .agents/release.md 的 e1904aa7fa5e63da8e927ae12d488b8682acd09a，以及 HIA_AGENT_NATIVE_MCP.md 的 78d809a3ad728750c0d9ccc14551edef82a2bd1d；后者本轮只审阅了清单与安装相关段落，未声称全文语义审阅。

## 2. 四类已有资产不能按名称互换

| 资产 | 已核数学/操作含义 | 对本项目可以支持什么 | 不能据此推出什么 |
|---|---|---|---|
| Hepta Rust NDU 桥接 | 分别绑定 ranking、recursive、finite 等明确源提交与工具链；native-value 示例为固定 Q32 即时值加折扣终值及候选资格/排序 | 复用既有桥接合同和固定 profile 的实现模式 | 所有 profile 都等同本项目当前隐式 cubic CE、全共享参数梯度或多模态编码器 |
| Runtime paired_ndu_gate | 六个 u64 输入的有限统计判定；整数不等式决定 invalid/reject/pass | 对一组已给差值做特定统计门检验 | 求解递归 CE、方差惩罚、HJB 或最优输出组合 |
| Runtime Bellman port | 固定动作和有限后继的分支期望累加、严格大于才换最优、固定先遇 tie；零概率分支跳过 | 检验有限状态动作循环及 ABI | 含方差的递归风险映射或当前 cubic NDU |
| 本项目 Q16 Core | 二点分布、alpha=1/4、F(U)=9U/8+U^3/32，返回 floor(65536 U) | 最接近当前研究的已存在整数算子，适合先验证原生有限功能等价 | 当前 1/64 cubic 参数、任意 73 叶递归树、所有参数域原生 lowering 证明或完整训练闭环 |

paired gate 的源码是 a1c3188904333be2de8320595cae500802434a70；它检查 n、positive、negative、minimum_gain、bound、bits，核心接受式为 S>0 且 2S²>n(2B)²m。其 README、构建脚本和历史验证文档保存了旧调用数量与旧动态库 hash，均不当作本轮新运行。

Bellman 参考源是 7cf126f97d0cdc38a605b3ea894846b3842600c4。具体分支式是 p*((child+reward)-fee)，概率和容差为 1e-12，不做概率归一；最多 4096 状态、固定 6 类动作与受限分支数量。它绑定的特定 Hepta 编译提交是 d3e2c90173cf733e42b299d0c4274df4b593a12f，不能静默视为当前 a2bc7dd 的产物。现有 public SDK/完整 handler qualification 的限制仍保留。

## 3. 已恢复的 Q16 原件、参数与参考终态

最小复用闭包包括：

| 原件 | Git blob | 字节 |
|---|---|---:|
| 原 Core | 3ee019b1a4d479e3f4d698a9a676e68832e712f9 | 100655 |
| 相同 JSON 值的紧凑 Core | d938cd1e2a7d97d0142fd97674b9d67655329b61 | 34700 |
| 原构造器 | eb335e4e11bc2eee497e1e6ea087edcbee09d4c0 | 13484 |
| 原 EXPECTED_WORKLOAD | cbde69ced1113ef1b377d1e938eca5909f3895ff | 3175 |
| 原正常参考 RESULT | 9eab14f024b84b4ab0f34110ec4317a2e5eb5687 | 368 |
| 原正常参考证书 | 2aef6e751c9540e4c6e1b41b4b8138ec1d4dba8b | 7720 |
| 原 GUARD_WORKLOAD | 4e1b98808b2a887437285e0ace70003f20323af0 | 628 |
| 原参考/接收预算 | d52bcdff3dc5f8e86994dfcfb29fc7271fbd2503 | 2612 |

Q=65536，三个输入 p,a,b 都是 [0,Q] 的 u32。X 以 p/Q 的概率取 a/Q，否则取 b/Q；先求 F(U)=E[X]-Var(X)/4，再输出 floor(Q U)。此处 F 的 cubic 系数是 1/32；原 WORK_BUDGET 明确 original_eta_one_over_64=false。本次不修改它以迎合当前全模型的另一 profile。

原构造器已全文静态读取。完整 Core 本轮仅做完整传输、hash 与 JSON 结构核对，不声称逐行重新推导全部操作。其真实形状是 1 函数、3 基本块、284 操作、290 SSA 值，入口先做输入范围检查，主体展开 16 个二分位。原算法利用商和余数处理高次比较，避免直接用 Q^4 表达同一受限整数域内的比较。

旧记录中的 64 操作限制属于特定全域 refinement 证明 profile，不是当前原生编译器的一般 64-op 上限。当前普通原生生成有自己的文本、工件和栈限制。不能用证明 profile 不覆盖此 Core 推出编译本身不可能；反过来，编译或 14 个功能输入通过也不能冒充全域 lowering 证明。

已经存在正常参考终态：旧原始 chunk 67aa10、exit0，保存 14 个有效用例、224 次比较与 309 次多项式求值，native_calls=0。本方案不重跑该参考，也不生成新的期望答案。三个普通边界拒绝用例如执行，必须在独立进程中全部按固定菜单收回；否则明确 NOT_OBSERVED，不把未执行写成通过。

原 Core 的 100655 字节超过旧 inline 65536 字符帽，曾生成 34700 字节的紧凑表示。本轮仅做 JSON 值相等的元数据核对。紧凑文件末 LF 的 hash 与去掉 LF 后 inline payload 的 hash 不同，不能拿其中一个替换另一个的身份。

## 4. 两次旧运行历史必须分开

第一条由 ROOT 提供：x230 / 1a1be0a1440-138b0-7f5，exit127，缺少 /home/qian/hepta-hia-release-321daf28-6d5c/venv/bin/python。这说明该具体路径不存在，未指认当前配置的新解释器。

第二条从完整原始记录 c77732a73f82f79a0d132aca8205a3e15e9a1de3 恢复：x230 / 1a2948b4485-d253-393，request digest 为 7e8b55728d2eeb33107baa2462b43d9a0800103587f566144eff22f299f67654。当时状态为 UNKNOWN、retry_action=observe_original；原目录读取失败及 inventory bound 原文仍保留。当时记录还写 native_executed=false，但这不是今天权威状态或 quiescence 的证明。

因此本方案禁止用新 key 重放这个旧 artifact 请求。ROOT 应先用原身份核权威状态，或绑定已经正常获得的处置/退役原件。没有该原件时，不能把 UNKNOWN 改写为未执行、已经停止或可以重放；另一条 failed127 也不能替它消除不确定性。

## 5. 当前可用的直接原生入口及其限制

本轮部分读取并完整固定了 hepta/hia_program.py 的 fb3444ab00281af7770c5a101ee1091e2a44d983 与 hepta/hia_program_native.py 的 21d8e71df98315ed5a9e33170db78ba23dbb6eed；准确阅读范围在 SOURCE_READSET.json。可审的最小 API 路线是：

1. verify_program(original_Core_bytes) 进行原始 Core admission。
2. emit_program_machine(verified, target='x86_64-linux', machine_plan=None) 生成当前实现的机器码映像。
3. compile_program_machine(image, program=verified, output=exclusive_new_so_path, kind='shared', linker=observed_pinned_linker, command_log=full_command_log, timeout_seconds=frozen_remaining_build_deadline) 生成共享库。
4. 在有独立内核资源约束的进程中，按 uint32_t(uint32_t,uint32_t,uint32_t) 调用 ndu_q16_exact 的 14 个原输入，保存实际返回字与完整终态。

第 3 步会重新核原 Core、输出身份、真实 linker 文件与版本，以及原生生成实现身份；必须保存完整 build receipt。不要用默认超时不可显式传入的 build_program_machine convenience wrapper 替代受限 build 合同。该 API 的返回状态明确区分 native_emitted_not_executed，不能用生成成功填入执行合格。

这条直接路线要求 Linux x86_64/amd64、小端、64 位 pointer/long/size_t，实际 linker 需匹配被核实现。环境选择的原生 helper 清单也是实现身份的一部分；既不能把源码 Git hash 当作它们，也不能为赶进度默默切换或关闭它们。当前 selfhost-build 文档的独立路线只接 Core v8/v9，不能将本项目 v1 Core 改标签后套进去。

API 本身不是外部执行隔离器；实际 native call 的总 CPU、wall、内存、输出与服务终态必须由 ROOT 在当前载体上另行固定。原参考/接收器 10/12 CPU、20 wall、128 MiB 的旧预算保留原义，不能说它已经约束过新的编译和 native 执行。

## 6. ROOT 最小只读核对与一次功能菜单

优先复用 ROOT 已有的当前正常 HIA manifest/profile 原件。如尚缺完整当前记录，读 hia_describe 的 manifest 与其真实返回的 artifact refs；后续 hia_read 只能使用服务签发的完整 ref、catalog 与 cursor，不能推测 URI，也不能拿旧 retained refs 当新的执行授权。

如仍不知可用入口，计划列出三个 5 秒/4096 字节上限的正常 command -v 查询：hia、python3、ld。找到实际路径后只读核 interpreter/linker 的 regular-file SHA、版本和 source checkout 的 revision/已有改动；安装清单命令也必须使用那个实际解释器和实际工作目录。不做全机搜索、环境秘密转储、安装或远端分支修改。

绑定完成后的菜单固定为一份原 Core、一次新 native build、14 个有效原生调用，warmup=0、repetitions=1、参考解重算=0。可选三个边界拒绝输入必须全做或全标未观察；它们是普通功能边界，不进行攻击或绕过复现。如果服务自身同时计算 baseline 与 candidate，28 次不能记成 14 次，必须另行冻结明确计数。

验收分别报告 Core admission、14 个有限原生输入等价、原始构建与运行身份、可选 guard 状态，以及尚未获得的全域原生 lowering 证明。只有真实终态和返回字全部收回后，才可以把有限 native 门列为通过。当前计划明确保留待绑定状态，不提供伪装成可直接 dispatch 的占位命令。

## 7. HIA 对原研究目标的作用

HIA 可以先承载范围明确、固定输入输出与离散算术可审的算子，使递归 CE、量化规则、边界拒绝与实际机器输出有稳定的实现身份。这个角色对后续组合完整加权 CE、公共历史递归、伴随梯度和资源受限执行有帮助。

目前已经找到的统计 gate、Bellman port、Rust 桥接以及这个二点 Q16 Core，都不足以自动完成 encoder→共享参数→全部 96 个真实质量门→全局 NDU 的训练和推理闭环。当前最小可交付目标是恢复并核定原生算子功能，而不是把异质示例的成功记录相加为全模型成功。本报告既不重放旧作业，也不扩张任何旧有限实验的数学范围。
