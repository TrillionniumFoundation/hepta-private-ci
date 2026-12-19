# Hepta/HIA 当前主线：原生数值、循环与多模态接入复核
## 1. 固定身份和阅读边界
本次正常 Git main 观察固定为 `a4a87186313f4fbc180702b8977ea5827d979536`，仓库为 `TrillionniumFoundation/Hepta`。此后所有源码读取都使用这个完整提交，不追随浮动 main。
此前仅收到历史缩写“a2f95”；未建立其完整提交或审计文稿身份，因此本稿不宣称完成从该旧基线到当前的全差分。正常 API 对该短标识未返回提交，这也不证明相关历史不存在。
新增完整阅读为 14 件、255,182 字节、4,812 行，其中六个实际执行/编译/服务模块全部全文读取；另两件只读明确列出的范围。完整路径、Git blob、SHA256、字节及范围见配套账本。
本轮只读取源码、正常 CI API 和原文本日志，完成纯字节身份与文本差分核对；没有 import、AST、编译、测试、模型调用、H 调用或 ref 修改。源码读取不等于当前所有实现都已通过工程验收。
## 2. 结论
HIA 现在已是具有整数运算、显式控制流、所有权与借用检查、字节存储、调用以及直接机器码后端的实际实现。把它概括为“只有几个标量算子、不能循环”已不符合当前源码。
同样不能把这些能力描述为全模态神经训练语言已完成。已读 primitive catalog、公开验证器、VM、x86-64 后端和 build API 的类型/算子闭集仍没有原生浮点算术、张量算子、自动微分或 GPU/NPU 后端。宿主侧使用 Torch 的服务不改变这一点。
当前全 Core/native 与 formal 两个工作流均失败，但失败点不同，且此前确有大量命名阶段已实际通过；必须逐阶段保留这些结果。一个独立 selected-proof 工作流成功，也不能替代两个整体失败门。
## 3. 数值类型与执行语义
`hepta/hia_opcodes.py` 的 WIDTHS 是 i/u8、16、32、64 加 isize/usize；SCALARS 再加 bool/unit。资源是 buffer、chain、readbuf、mutbuf。常量只允许准确的内建整数/布尔/空值，公开 verifier 的 _type 只接受这个闭集。
整数加减乘具有 checked 与 wrap 两种语义；除余、位移、比较、cast 和布尔运算都有明确分派。v9 增加四个 u64 大小端 load/store，仍是整数读取或写入，不是 binary64 加减乘除。
公开 Core 输入拒绝浮点 JSON 数值。日志、请求或 native JSON wire 可以携带 finite binary64 的规范表示，和 Core 支持一个浮点算术类型是两回事。源文件中名字恰叫 f64 的普通函数也不是浮点类型声明。
`hia_program_runtime.py` 当前完整 blob 为 `fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4`，与此前 TT 对照使用的完整参考 blob 相同；这只建立该文件字节相同，不是对整个旧仓基线的恢复。
VM 对每次 invocation 建立新 Machine，保留独立 steps、heap、call-depth 和 allocation failure 语义；程序 trap、预算停止与普通返回有不同报告。它的 live/peak bytes 是所建 owner payload 账，不是整个 Python 进程 RSS。
原生后端也有明确整数溢出、除零与完整范围检查，但原生执行不自动继承 VM 的步数、堆和调用限额。原生生成回执实际写明这一依赖，不能把 VM 有 fuel 当成任意机器码执行已被相同限额约束。
## 4. 循环、调用和内存确实存在
验证器接受非 entry 的循环头和 CFG 回边；每条边显式传递 block 参数，并检查前驱的 loan origins/permissions 一致。它不把存在循环等同于终止已证明。
VM 的 invoke 通过 while 循环在 jump/branch 后同时搬运所有边参数；直接 x86 后端的 edge 先暂存所有来源，再写目标槽并生成跳转，因此回边参数置换不是顺序覆盖赋值。
原生后端完整处理 ret/jump/branch/trap、内部调用、buffer 以及 chain；chain 销毁也是迭代循环。公开 scalar 入口与显式 foreign-buffer ABI 的条件不同，不能从内部 owner 描述符推导任意外部指针准入。
官方 native-scalar-leaf 文档的“单块、无调用、至多 64 运算”仅属于该独立有限资格 profile，不能外推为整个 HIA 没有循环。反之，较宽 backend 支持调用也不自动扩展一个已证明 leaf 的证明范围。
## 5. 编译和安装路径的真实范围
`hia_core_api.py` 正常暴露 native、selfhost、Linux AArch64、macOS/Android 有限 ARM scalar object，以及 complete-pipeline-source-object 等显式选项。
默认 native 路径是 Python 承担编排的直接 x86 指令与 ELF 生成器；显式 selfhost 路径选择已固定的 HIA compiler。二者都是真实实现，不能将默认路线说成自动已全自举，也不能说 HIA 没有原生编译入口。
complete-pipeline 路径明确记录 object 未执行、MCP producer 不可用、installed worker 未资格化；其他 API 也保留目标、格式、输入域和宿主限制。没有一个已读 build profile 宣告 tensor/GPU 目标。
当前最新提交的 v95 Store 文档介绍从完整历史 HIA 源重建原布局，保留原 Store pins。当前 CI 的命名 v95 阶段已通过；本轮未全文读取该 474,960 字节历史编译器，不将这项文档/步骤证据改称整个编译器源码已审计。
`docs/CURRENT.md` 对旧精确提交的完整成功记录仍有价值，但其历史成功不能覆盖当前 a4a 的失败阶段，亦不能授权更新设备上已安装服务。
## 6. Torch 入口和全模态目标的差距
全文读取的 `tools/provider_adapter/local_model_service.py` 是真实 CPU causal-model inference 服务：只从本地已固定资产加载，禁 remote code，要求 decoder-only、greedy single sequence，并保留 request/response 与实际 token IDs。
它实际调用 Transformers/Torch、使用 return_tensors、在 inference_mode 中 generate；这证明宿主张量计算入口存在，不证明 HIA 自己拥有张量 IR 或 GPU lowering。
该入口只接受 role/content 文本 messages，明确要求 decoder-only，不是四模态 encoder 训练入口，也不是 output-portfolio 的联合生成策略。
该服务失败时保留 inference_started=true、usage=null；不会把未知成本填零。它的 wall stopping 是 generate 内协作判断，不是完整进程强制资源上界。模型启动成本也被明确排除在单个任务预算外。
把当前四模态实验接回生产，仍需明确 encoder 输出的形状/掩码/量化/模型身份、实际 decoder 的输出契约、动作与 STOP/费用的联合转移，以及 owner 的训练/发布/使用权限。这个接口合同不能由一个服务 SHA 或普通函数名代替。
## 7. 当前 CI 原始观察
三项工作流由同一完整 head 的正常 push 查询取得，随后读取具体 jobs；两个失败任务的完整 decoded 原日志已保全。这里没有下载这三个工作流的全部 artifact ZIP，因此不宣称逐成员 CRC/报告复算已完成。
| 工作流 / run | 实际 job / 结论 | 可直接成立的范围 |
| --- | --- | --- |
| Core-only 50360826305 | source 155362134778 success；native 155362134105 failure | source 阶段完整成功；native 第 93 步失败，后续 94–113 skipped |
| formal/final bytes 50360826038 | 155362133012 failure | 第 5–16 步 success；第 17 步失败，18–23 skipped |
| selected-proof 50360826041 | 155362132741 success | 该独立 named translation/model bridge 工作流成功，不替代整体门 |
native 第 93 步运行三个 WorkerArtifactNativeTests，两个在 subprocess timeout=60 处抛 TimeoutExpired，另一个 durability-boundaries 用例成功；原日志总结 3 tests、2 errors。它没有证明任意 payload 语义错误，也没有给出必须扩大预算的依据。
此前 native 已通过 current-cold、v95 Store、递归/布尔后继、v9、scalar leaf、borrowed CFG、whole primitive declarations/CFG 和 exact-byte artifact publication 等命名步骤。本稿仅以 API/原日志所记录步骤为证，不把该部分成功变成最后一步之前所有产物的独立再验收。
formal 第 17 步实际运行 31 tests，在 `test_actual_smt_result_fits_the_issued_verify_output_schema` 导入 jsonschema 时发生唯一 ModuleNotFoundError。前面 CFG loop-back、returned loan、v9 word-memory 等阶段已 success。该错误是依赖安装顺序问题，不是发现一个数值等价性反例。
完整 formal workflow 把 jsonschema==4.26.0 的安装放到更后的第 20 步；第 17 步先 import，失败后第 20 步 skipped。Core 工作流已使用相同精确版本，因果链由实际原 stderr、失败测试片段和完整 YAML 共同支持。
## 8. 可安全评审的最小修复
随包只提供一个未执行的两处文本差分：把现有 jsonschema==4.26.0 移入最初 pinned verification prerequisites，与原 z3-solver 同时安装；删除后面重复的同版本安装。
目标仓库为 Hepta，前像 `.github/workflows/hia-formal.yml` blob `40837cb3fd8837285e4ea28b41ffd6511166e4a0`，候选 blob `00faf4a057ee895949a7517a27c8d70bec8aa306`。两处正反替换已逐字恢复前像；没有改测试、阈值、超时、源码 pins 或权限。
候选只关闭已定位的“首次 import 前没有依赖”静态缺口。没有执行 YAML/测试，也没有触发工作流，因此它不构成新的 formal PASS。应用前仍应核目标仓当前前像，避免覆盖并行更新。
两个 native worker timeout 暂无足够证据给生产逻辑修复。本轮保留原失败与完整 trace 路径，后续应读实际 worker trace/receipt，在同一目标和原预算下区分阻塞、成本或回归；不由本稿凭空增预算或换 profile。
## 9. 对 NDU 路线的影响
HIA 现阶段可承接明确域的确定性离散控制、整数或明确 fixed-point 内核、状态/预算判断和带精确来源的执行接口；已有循环、调用和字节操作使这条接入路线具有真实实现基础。
一般递归 NDU、浮点神经梯度和四模态大模型训练仍需各自的数值语义与后端。最小可验证增量应先声明标量/固定点域、误差和溢出语义，再绑定同一输入 law 与实际 native/VM 结果；不能把已有有限 TT 一致性扩写成一般连续控制最优性。
使用宿主 Torch 做 encoder/decoder 和训练，同时把确定性控制核交给 HIA，是一个可以逐项验收的实现设计。它仍保留宿主计算依赖；没有理由因此把已实有的 HIA 编译链说成无用，也没有依据把宿主 tensor 调用算成原生张量编译完成。
后续未全文覆盖的 private-ci 生产模块会单独续记，不与本次 14 件 Hepta 阅读相加后宣称整个跨仓每行已审完。
