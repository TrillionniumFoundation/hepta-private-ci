# 当前 1/64 NDU Core 的 managed HIA 实际接线补充

本件是新的执行路线补充，不改旧 PROOF_ZH.md、旧 1/32 Core、旧 failed127 或 UNKNOWN 记录。作者只做静态源码、JSON/哈希元数据和纸面推导，未运行 prepare、Core verifier、VM、编译器、原生函数或 H 工具。ROOT 独立审阅后负责唯一实际调度。

## 1. 可以使用当前 retained pipeline；无需猜安装目录

ROOT 已实际取得的 manifest（Git 066bd46ae5f32fb0cdca2e13d824b18d9f1a03f3）绑定 catalog 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8、installed backend 929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe 和 worker 7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642。三个当前 schema 由 ROOT 同一 discovery 的 hia_read 完整取得，再正常 Git create/fullfetch；本作者又逐字读取并核 SHA/Git。

当前 backend 是 direct-linux-x86_64.v1，target x86_64-unknown-linux-gnu，integer/bool scalar ABI，支持该 v1 Core，直接产生机器码，shared ELF 使用已识别的 GNU ld，不使用 LLVM 或外部 assembler。managed HIA 自己负责已安装工具的发现、准入、编译、执行及 retained receipts；既有科研 Python 只用于新的 stdlib 数据准备，不被说成 HIA 安装。

特定 independent_native_refinement 的一函数 unsigned acyclic、64 operations、16 blocks、6 ABI words 是独立 native proof 子集的限制，不是普通直接生成所有 Core 的总操作数限制。本 Core 为 1 函数、3 blocks、284 operations，3 个 u32 参数及 1 个 u32 返回，超过该 64-op proof 子集。因此只请求 core_admission 与 encoding_check，并在固定 18 例上观察原生功能；不申请或冒充 universal native refinement。普通编译及样本运行是否实际成功，仍须等待真实工具结果。

旧文 PROOF_ZH.md 第 6–8 节中所选直接 Python native API 路线、安装目录准入与单角色运行计划，本新合同以 managed retained 路线取代；第 7 节的证明子集边界仍保留。数学核与输入三元组不变；正常运行计数从单独 native 18 次改为两角色共 native 36 次，另 VM 36 次。未生成或执行旧 standalone runner，不需要安装未经核实的包。

## 2. 数值核、费用和域

令 Q=65536，输入整数 0<=p,a,b<=Q。概率 p/Q，两个值 a/Q、b/Q。精确

C = E[X] - Var(X)/4，
F(u)=9u/8+u^3/64。

新 export ndu_q16_cubic64 返回 k=floor(Q F^{-1}(C))。两层 quotient/remainder 保持 C 精确，末端是 Q16 向下取整；不把 native Q16 当成原叶 Q32 RNE 或原 Q80 包围。

与旧 cubic=1/32 的完整逆关系已冻结 CORE_RELATION.json：仅 module/export、64Q^2、72Q^2、remainder 通分 4096 和相应 SSA 名字改变，逆改后 JSON 值等于完整旧 Core。QF(k/Q)=(72Q^2 k+k^3)/(64Q^2)，末端根<Q，16 个位足够。已给完整纸面非负性、u64 上界及 floor 证明，未通过执行“证明”。

alpha 是当前 1/4，不是 1/8。此 unsigned 原型仅支持共同 [0,1] continuation 域；不接收负净收益，不隐式平移或 clip。原输入越界仍沿原 Core bounds trap，但本次 18 例均在合法域，不声称已观测非法输入的 native trap。

费用必须在叶净收益中一次处理。真实三 local records 的 values 已是 actual codec net payoff rounded to original Q32；本逆组件不再扣费，也不把组合的非线性风险压缩成一层二点风险。

## 3. 15 个固定二点例与 3 个真实逆组件例

FIXED_MENU.json 保留旧 14 个输入三元组，不复用任何旧 1/32 expected output；只增加当前 F(1/2)=289/512 的解析例（a=b=36992，k=32768）。完整 15 个新期望由独立 Fraction 有序网格搜索计算。

另三例来自已正常独立接收的历史 partial d082 checkpoint：ROOT42e44…、producer manifest2be886…、assessment597b3e…、receiver INPUT d990dd… 的完整绑定。它是 lambda_1_2、79/96 原质量门、thetaF=null；既不是当前最佳点，也不是可行恢复成功。选择固定 context0 的同一 literal root/child public class，三 law 分别 continuous_q、fine64_q、legacy_hamilton16，各保留完整18成员，不能按方便程度挑节点。

prepare_workload.py 完整读取 8 个依赖及自身/INPUT、核两个完整 pin pass。对三 local record 分别由全部18 raw weights/values独立算 normalizer、mean、variance、C，核原保存值。Q80 只检查原两端点的 F 值、夹持关系和网格宽度，不重播 80 次求根。以 m=RNE(Q C)，调用新的同一 export 参数 (0,m,m)，使风险项确为0，只验证 F^{-1}。这不是把原18叶分布换成一个二点模型。

若 u=F^{-1}(C)、u_m=F^{-1}(m/Q)，因 F'>=9/8，

|u_m-u| <= 4/(9Q)，
0 <= u_m-k/Q < 1/Q，
-13/(9Q) < k/Q-u <= 4/(9Q)。

因此 host RHS 量化后的输出不必是原 u 的下界；只有原精确二点 C 的 native floor 输出保留下界。报告同时保存与原 Q80 区间之差区间，端点误差只额外容纳原宽度<=2^-80。这是局部逆组件误差，不是完整递归树误差、神经误差或部署门。

prepare 的18个 reference 都用相同但独立于 Core quotient/remainder 的 Fraction 二分：固定16比较，18×16=288。它不 import HIA、不执行 VM、不编译、不调用 native，不调用模型/codec/梯度/优化器。期望值不预填，只有 ROOT 正常执行后产生新的 WORKLOAD.json。

## 4. 精确 managed 顺序和两个角色的计费

MANAGED_PROCESS.json 给出可替换节点明确的完整参数模板。ROOT 只将实际返回的 id/sha256/uri/context 与完整已验收文件文本填入模板。模板本身不是可直接调用的工具参数，不允许猜 reference。

1. 分别 retain 完整 Core、OBJECTIVE、COST_POLICY。每个 retained 原件均全文回读比对。
2. 在新的独占目录执行一次准备程序，完整接收五个正常输出；失败只保留原前缀。
3. retain 实际 WORKLOAD。四个 artifact 均准备好之后才创建 context。
4. context baseline_program=null，1 candidate，512MiB address-space预算，max_model_tokens=0，native aggregate 30000ms，total elapsed 600000ms。
5. import 同一 core-json，全文读 canonical candidate 和 diagnostics。只容许规范序列化，完整 JSON 值必须对应新 Core。
6. 对 core subject 请求 core_admission，完整读取 scoped proof 及 retained evidence/assumptions。
7. canonical lowering，output shared，绑定该 core receipt，产生一个原生 ELF及 object/build identity。
8. 对 exact native_artifact+build_receipt 请求 encoding_check。它会同实现重新生成并链接再逐字比较，故总计两次完整构建，不能称独立 ISA/语义证明。
9. 一次 evaluate：baseline_artifact 与 candidate_artifact 均引用这份同一 native artifact，保持两个角色的完整观测，不能省掉 baseline 计费。
10. 完整接收 measurements/evaluation/cost ledger 和原生终态。没有 adopt/slot/lease 调用。

当前已读 ordinary service 的正常路径分别运行两批 VM 与两批 native。18个合法标量例、warmup_iterations=0、repetitions=1，故 VM 36 次、native 36 次；4 个评估子进程。上下文 total wall 从创建时开始，不是“开始 evaluate 时重置”，也不是 CPU 总上限；native 30s是两角色共享合计上限。若更早失败、未知或预算耗尽，只记录实际前缀，不能补造完整计数。实际 compiler/linker 的命令与成本以完整报告为准。

## 5. 成功标准与成本口径

OBJECTIVE固定 artifact_bytes，allow_unchanged=true，min_improvement_ratio=0，require_net_benefit=false。完全同一 ELF 的两角色大小必须相同，正常功能 outcome 应为 unchanged；不以延迟差当优化。COST_POLICY三个外部成本为null，external_costs_complete=false，expected_invocations="0"。上下文中0个模型 token预算不把历史模型/研究成本改写为0。没有加速、净收益或部署声明。

不能只检查顶层 completed 或 report_complete。正常必须同时满足：

- 精确同一 candidate/Core/context/target/backend/build/object/native身份，完整 scope/assumptions/checker 未改；
- core_admission和encoding_check分别对正确subject取得真实proved；其未证明事项保留；
- planned_workload_complete和termination_confirmed为true；
- 18条顺序完全一致，每条都有baseline_vm、candidate_vm、baseline_native、candidate_native；
- 返回状态和值均等于新准备程序的 declared expected，0warmup/1rep，两个native批次都完成18例；
- outcome=unchanged，adopted=false，universal_equivalence_or_native_refinement_proved=false；
- 全部成本、失败、未知和实际worker/backend/catalog保留，不拿同一实现的重构代替独立语义证明。

prepare失败不等于native失败；native或VM不符也不回写参考值。若current managed实现不接受某请求，保留真实诊断，不靠缩小旧门、扩大profile、换key或改输入强行通过。

## 6. 已读源码与实际部署身份的关系

完整已读 hia_agent_runner.py（c9baec938d93ff7408229f31eb7288cfac1a036f）及明确范围的 service（d1ae04b73590ea5cc3eddbaf0d873cfea6528226）支持以上角色/预算/receipt调用链。它们来自固定 Hepta upstream a2bc7dd6d479ca667098b83bc4c9fcce87e92580，不冒充当前 installed backend/worker。实际 retained profiles、当前三个 JSON schema、实际工具接口说明以及后续返回的完整 receipts 才是本次部署的身份准入。源码阅读给出可检验的预期，实际不符必须停止并记为未闭合，而不是更改报告去迎合预期。

旧 retained proof-contract guide 8ea6b7640aa3cd68a15870190d61575c19d7954d 的完整SHA恰等当前 manifest guide SHA；旧 proof-contract JSON 9c13… 去掉恰一个保存LF后的1355字节SHA等当前manifest的 ac47613…，这只证明该内容身份关系，不新增执行证据。

## 7. 历史和后续边界

旧 x230 failed127（缺指定旧venv）与独立 UNKNOWN 记录分别保留；本合同不调用或重放它们，不宣称 effects_reverted、quiescence或旧实验成功。新 request namespace 为 hia-ndu-q16-cubic64-managed-v1。

遇 accepted/unknown 只沿原 request_key/job/receipt观察。不得用新key重跑同一计算；任何新的重试或新context要另列可审合同。任何成功仅闭合：当前数学profile1/64的有限18例、其中3例当前保存真实局部逆组件，与实际managed普通native路径相容。完整recursive NDU DAG、Q32细化、float64 adjoint、shared theta、HIA全域证明、负净收益和thetaF仍各有自己的未完成门。
