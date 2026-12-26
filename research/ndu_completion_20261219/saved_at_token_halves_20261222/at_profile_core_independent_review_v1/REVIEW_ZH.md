# keep_at / omit_at 四核独立限定审阅

## 结论与准确范围

本次未发现四个新核心在预定正常路径、计费差量或奖励区间方向上的确定阻断。此结论是源码与符号审阅，不是实际模型运行通过。没有执行 Python、AST、import、模型、资格、exp/log、LP、H 或宿主操作；没有修改候选、旧结果或 Git ref。唯一会话计算是 JSON/字节核对、精确 patch 重构和审阅者另写的固定整数费用加法。

审阅的固定入口为 DELIVERY_INDEX 250272b8034c477b5e1f1092836dc4b10841b15c，SOURCE_MANIFEST 8e000d6d7f8711c05c2c21dec7228d2dabf13d64。四核共 785 行：at_profile_control.py 97、single_path_generate.py 171、at_profile_study.py 344、at_profile_reward.py 173。14 个交付 payload、其 manifest/index 与 14 个必要父源/依赖，共 30 对象 251550 B，首末均完整 fetch 并核 bytes/SHA 相等。全部身份见 READ_IDENTITIES.json。

新旧 generator 的 5 hunks 已无模糊正反重构：+22 / −6。父 a5ef311c7052799e3eab4f40e8d53ebe7cb82589（9288 B / f58ac7ba96e7087a3ab7213fd95d853690993900a8c963f3edd686f8c122cdbc）；新 02f28a6b70fc1592ab29cbd1d8d0f69ebfafa4f5（10239 B / 1e5f1a7f780dcd199e8b181937c74e1579726814bc5d9290d003ba60e5750df5）；patch 1b7c7637b72839a2c9cb13ad1c00d6c488798b4a。精确 hunk 位置和费用复算保存在 STATIC_CHECKS.json。

本报告不替代 runtime_hia 对最终 outer、请求、Epoch、输出和晚期收尾的审阅。作者已报告原 outer output 路径被预算对象覆盖的 F1，另有 metadata-only FIX01 f6e113bed42e2cc4e2ecdb1b1e3902314df8f27d、替代索引 2277c63817d0cc3d64e3a2b17c28593ef1873d33；据作者说明四核和全部 Python 不变。本轮没有重新审核该完整替代 outer，也不把旧 b723b95b 包记为已修后可执行。

## 1. 实际控制与默认路径

定位：at_profile_control.begin L20–38、choose L41–83、finish L91–97；single_path_generate.generate L15–33、L103–128、L149–171。

新参数仅在显式非 None 时生效。begin 在首次网络之前收取 predicates=8，要求 keep_at/omit_at、根表 (0,2^32,0)，并拒同时使用 TIContinuation。原 choose_root 再核严格整数计数、根票及总质量，因此实际选中原 mean600；没有通过传入其他模型名称改变根选择。

p0、a0、pt、实际 i/j、ctx_t 和最终原 image_refiner 的单行算子与顺序保留。at_control=None 仍走原 actor、原 node_choice、原成本断言。新 profile 的 STOP/I/IT 也保留原网络，只追加 profile 准入事件和明确记录。没有新增 full tree、训练、AD、随机票源或第二个模型 forward。

keep_at 真正执行原 at actor，并按原编译器导出、编译三项概率。这些结果保存为 paid network_observation，used_for_fixed_decision=false。实际决策节点另标固定 profile，probability_hex/compiler_work 为 None，不能把被替换的表冒作原编译器结果。

omit_at 在同一已得到的 ctx_t 处跳过整个 at actor 及其三项概率导出/编译。它没有从网络重算未知替代概率，也没有删除共享 alpha/beta——a0/ai 仍需要它们。实际 ctx_t 的诊断引用在外层另外收取 90 个 F64 导出，不冒充免费复制。

固定决策只依赖已观察 j 和原第四张 uint52 票：j<5 的 counts=(4500126212962605,0,3473414407891)，j>=5 的 counts=(2^52,0,0)。高桶必 Emit 仍消费第四票。没有 target、label、输入 ID 参与选路。旧 at_q52_control.decision_record 没有被调用；其历史“需要 at forward”的语义没有被改写为 omit 已满足。

## 2. 计费逐算子与失败前缀

定位：control REMOVED L15–17；generator actor L61–84、linear L36–44；旧 single_path_support.Ledger.call L56–74；study.call L82–124、拒例 L235–251。

相对 keep_at，omit 的 T/TI 恰少 17 个原事件：actor 的 15 个事件及三项概率 export/compile 两事件。差量逐项为：linear MAC 288，bias 3，softmax 3，sub 97，div 96，sort 10，gather 1，copy 107，predicates 3，float_export 99，scalar_flags 2，Q52 调用 1、ratio 预约 3、divide 预约 3。两个新模式相同地增加准入 predicates=8；到达 at 再增加 predicates=12/copy=3。

原 costs buffer 继续作为模型身份门，不伪装成新成本。新的 route_mac 明确给出 T=9280、TI=14208，STOP=6080、I=11296、IT=14496。每次完成仍核整套 attempted==returned，以及实际 MAC 和票数。288 的扣除只用于明确跳过 at 的 T/TI 叶。

审阅者从 21 个 tensor 的形状总元素数 14983、原 source 中每个 ledger 操作和固定路由次数另行做整数加法，全部 17 个总计、单次最大值与 STATIC_WORK_PLAN 相同；未运行作者 derive_static_work_plan.js，也未读取旧模型执行值来产生新结果。正常总 MAC=13392288；network float_export=205083、Q52=3981、ratio/divide 预约各 26811；完整向量见 STATIC_CHECKS。

单次最大事件 94<96、copy 803<1024、predicates 16065<20000，float_export 最大 218 正好原帽；没有放宽原网络帽。predicates、copy 等仍是该源码定义的具名算子/比较槽，不是整套 Python/CPU 指令、字节、时间或能耗的完整定价。

Ledger 在超帽算子执行前拒绝。两条预算拒例分别 cap=14495/14207，均停于 image_refiner.2，已付费 MAC 12448/12160 原样保留；未把应拒的 2048 MAC 加入已执行数。三个 profile/根/refiner 早拒收取 attempted predicates 24、returned 0，网络 MAC 0。失败 child 的完整 work 保存到 failed_work；正常 child 保存摘要及累计 attempted/returned。

## 3. 27 条先决与 1080 条完整正支持

定位：study.run L141–164（原输入）、inspect L166–233（逐字/工作向量）、L252–284（先决）、L285–328（完整 law）、L329–344（尾部和错误）。

固定输入仍是训练 P1078 第 0/1 行，ID 1059/205；INPUT_PLAN 的 1078 个训练 ID、512 个约束 ID 均唯一，并明确只运行这两个 context。八个原 NPZ 627983 B、两完整 mean law 2442445 B、原 REWARD_RESULT 4313955 B，合计 11 科学输入 7384383 B。这里仅核源码计划的 pins、形状/字段投影与来源关系，本审没有重新传输这 7.38 MB 原数据，也不声称重新认证其现场可读性。

run 在数值调用前通过 original_mean/source_scores 重新接合已认证原 law、320 叶、节点质量和得分记录，并把实际 128 个 public F64 字还原成 1024 B SHA，与原 score.binding.public_sha256 核对；末尾重复核同。原模型的 18 参数/3 buffer 首末仍须由 outer 的 prepare/identity_pass 闭合。

先决固定为 2 个预算拒绝、3 个零 forward 的 profile 拒绝、16 个票边界返回和 6 个原默认 STOP/I/IT 返回；合计 27 调用、22 返回、5 指定拒绝、258848 MAC。资格字典严格匹配后才进入完整枚举，旧 18/16/LP 等资格不会被调用来充数。

每 context/profile 枚举全部 320 槽：10 STOP、100 T、50 TI、10 I、100 IT 为正，共 270；高桶 50 个 TI 明确零质量、不执行也不伪造图像。141 个实际节点由调用观察重建，重复 prefix 的 counts/probability/compiler/provenance/network_observation 必须稳定。随后再次从实际节点为全部 320 槽重建 Q52 整数质量、核每槽与期望表相同并总和 2^208。零宽子树的处理由原 mass_for 的早返回决定，不将没有输出的叶算作已生成。

每个正叶逐字比较原 64-word 图像、五个结构字段、原未替换节点的概率字/编译表、所有仍执行的 96 维 actor 特征；keep 的 at 概率/编译也与原记录直接比较。两模式都核实际 ctx_t 与原 at feature 的前 90 字，之后直接逐叶比较 keep/omit 的质量与图像。新 law 完整工作为 1080 次返回、13133440 MAC；加先决总计 1107 调用、1102 返回、5 拒绝。

观察导出另计 126480 words：完整叶 69120、完整 ctx_t 54000、先决图像 1408、先决 ctx_t 1440、public 首末 512。mass 预约 2560 行/10000 因子，票表 1095 行/4254 前缀步，输入哈希 4096 B，均在源帽内。

check 的确定字差会保存首错与前 64 个差异标签；完整 law 阶段继续固定工作以保存不利结果。操作异常或预算拒绝则停止并保留已付前缀。completed 不能抹掉 first_error；最终 passed 要求无首错。reward 入口还要求 passed/completed/mismatch_count 全严格满足，因此部分图或 failed word 不会获得奖励复用许可。

## 4. 奖励、区间和相同 μ

定位：at_profile_reward.evaluate L32–67（准入/因子）、L69–150（逐叶折叠）、L151–173（比较/错误）；canonical_reward_math.Account/exponential L43–99；interval_math.exp L116–133；canonical_reward_compare.compare_contexts L67–168。

原评分定义是目标加权 pixel、correct·(1−pixel) 质量及固定 linear-MAC fee。费用精确取原 F64 字 5902958103587057/2^70，不把数学 reward 重新命名为原 Torch scorer 的逐位值。source_scores 和旧真实得分原件为 p/q/exp 的已认证来源；新函数再核旧 exp argument 的代数式。新目标/label 不被生成或替换。

只有实际新图像与对应原图像逐字相同，才复用原 pixel/quality。keep 的叶成本不变；omit 的正 T/TI 叶 cut=288：
r_new=r_old+288·fee，
a_new=a_old−1440·fee，
exp(a_new)=exp(a_old)·exp(−1440·fee)。
新因子只适用于这些叶，未作为输入公共因子乘整个 law。

因子由原 Account.exponential 单独付费一次；固定 48 项 Taylor、10 次平方、160-bit 向外区间和原 EXP_COUNTS 全核。其参数在原固定 exp 域内，严格正因子小于 1。恰 300 个 omit 正 T/TI 项做正区间乘法，下端 floor、上端 ceil；没有负系数导致方向交换的遗漏。四列合计 1280 槽、1080 正项；零槽不打分、不冒充新 exp 已执行。

原 Account 的本次成功工作是 6 blocks、21280 record units、1574912 integer-expression reservation；两份比较另有 57344 预约。8192-bit 中间数与 3584-bit 输出比例限制覆盖由原 binary64 目标/图像、2^208 质量和固定费用构成的这些表达式。代码中的这些帽仍会拒绝异常，而非把溢出舍弃为 0。

比较基准严格为 old_scores 中原 mean600，而非 initial_baseline。两个 profile 各与相同 ID/target/label/public/source identity 的 mean 对照。对于 n=2、epsilon=1/512，每个顶点用 [511·sum(d)+2d_i]/1024；moment、负 quality、pixel、normalized MAC 四门及 raw MAC 独立保存。原确切物理差先外包到 Q160 网格，不能把 support 下界冒作未取整精确值。

CE 仅通过同一个 μ 上的 moment ratio 包围和无需新 log 的不等式导出。没有把 inf J_new−inf J_old 代替 inf(J_new−J_old)，也没有分别挑不同顶点拼接。input-common 成本、整个 root 风险权重、未知 selector/加载/decoder 费均未被擅自抵消。

STUDY 真正保存并完整读回的 SHA、当前 generation source freeze 与旧输入/评分来源分开绑定。这一要求必须由最终 outer 实现；核心没有一个可绕过的自造文件 writer。新 reward 的异常、partial columns/计量、比较错误都交回原 outer 收尾，不能只凭内部结果宣布完整 H 成功。

## 5. 本次结论不覆盖什么

没有运行候选，因此 27 先决、1080 路径、一个新认证 exp、字级等价、输出大小、时限和当前 Epoch 均仍是待实际门核验的条件。没有把源码推导数字预填为新测量。已有旧 30 路径 8/30 等负面记录不改变。

new_exp_calls=0 在 study 中仅表示没有新增 reward-moment exp；真实网络仍有 softmax/sigmoid/tanh 操作并有独立计数。reward 新增因子为 1 次，既不是“无非线性成本”，也不是“完整物理成本已降 288”。

selector、票源条件均匀性、加载/驻留、decoder、完整物理费用和部署可行性继续为 null。新 profile 改了操作图、法则与 linear-fee reward，不继承旧九列目录的最优性，也不产生 P1078/C512、外域、一般递归 NDU 或全模态保证。

最终 dispatch 还必须使用修订后的真实 outer metadata、当前 AUTH、完整源码与输入首末、模型身份、数值 Epoch 和失败尾部。该部分由 Root/runtime 的独立范围闭合；本报告不增加或放宽这些门。
