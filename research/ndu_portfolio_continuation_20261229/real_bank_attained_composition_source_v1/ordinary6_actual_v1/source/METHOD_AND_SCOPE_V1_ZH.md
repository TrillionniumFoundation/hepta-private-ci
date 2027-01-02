# 真实银行、一次完整图与取得路径的源码合同

SOURCE_ONLY；作者 AST/import/fixture/模型/候选/参考/测试/owner/provider/ref 均为0。
原 bank161/shared241/envelope275/renderer152 全部不改；PARENT_PATH_MAP为每个历史路径给出逐字保存件，重复字节可共享一份保存件而不改旧对象。

## 1. 实际范围

solve_attained 支持原 SharedTableSession 或本包 BankTableSession。原记录型对象不因此变成真实银行。
acquire_optimized_bank_family 自己调用新 real_is_output_bank_optimized_v2.acquire_bank；read_optimized_bank_family 自己调用同版closed-bank reader。
公共入口不能接收调用方伪造的 SealedBank/Prepared 标志来跳过实际producer。
prepare_bank_table 只接本包BankFamily，复用原N32、33次原horizon1、fee_words及P256。
compose_bank_arithmetic 连一次获取/一次表/一次完整图/取得路径/两个原renderer，全程同一Work和deadline。
正常状态为 ARITHMETIC_COMPLETE_LIVE_ADMISSION_REFUSED；源码接通真实获取与条件算术，未接通未来H36生命周期。

## 2. 来源

BankBinding保存真实银行generation/原目标/参数编辑/完整输出、费用clock、声明算术状态及closed owner frontier。
两组模型来自同一冻结checkpoint和原预声明decoder bias编辑；不重训、不依质量选版本。
同一JointOwner的四事务、5bindings、12票、38事件、8真实adapter调用保留，无第二owner、镜像扣款或余额重置。
每个组件全部784/4096 F32字、目标和padding保留；两模态不是已证共同情景，same_context_multimodal=False、physical_joint_law=None。
成员SHA来自真实component原文，不伪造旧quality ticket/native identity。
paid=True只表明输出已获取，不证明未来FULL_PHYSICAL_COST/owner额度/完整货币费。
银行TERMINAL/epoch0/revision4与声明slot/progress分开，不把close当READY。

## 3. A：精确原输入读帽

八项原名字/长度/SHA合1,446,115字节，来源是已保存原manifest身份，不表示当前存在。
原O_NOFOLLOW、regular-file、fd首尾版本、精确长度/SHA、manifest/配置/tree_digest均保留。
cap改为精确长度，原宽帽仍是额外上界；任何未知名字/长度/SHA拒绝。
删除的是未用大cap的预留，非原字节/校验；四次模型load、八真实adapter不减少。

## 4. B：首尾完整源，中间两新增源

16 own全须已加载，总≤131072、单件≤65536；首尾完整读own和实际已加载的68条原PINS。
首遍保存fd版本、模块/__file__、函数对象/__code__、类和方法身份、namespace键。
中间只许原hcsn_types新增natural_text_frozen_hcsn及config/model三名字，两条新增源码PINS完整读。
其它文件/模块/函数身份和字段集合必须一致；末遍核连续性后仍完整读。
门为每模块512 globals、每类256 fields、全快照8192 symbol rows、sys.modules8192。
这些检查不检测任意globals值、defaults、可变闭包或外部native内存写入。
成立依赖隔离单线程、Runtime绑定的真实执行源以及已审无干扰调用链，不是安全沙箱或安装证明。
额外lazy imports/模块替换/版本变化真实拒绝；当前环境是否通过未知，磁盘SHA也不自动认证已加载字节码。

## 5. C：无forward的两次边界

edit前后及initialize/readout后四次完整参数哈希保留；初始目标转换、两个forward后的tree_digest保留。
仅setup/close后改为连续性：固定原两条路径不forward或编辑参数。
核精确原model类、对象/模块/参数/storage identity、shape/offset/_version、target identity/version及调用计数。
拒绝hooks/buffers/training/grad、多Python线程、Torch计算/interop线程数不为1。
五次model_witness、两次source continuity、两次比较独立收费。
版本计数不是内容认证，须同时依前一次完整哈希、固定无写入路径与对象/源连续性；不接受caller布尔替代。

## 6. D：已验证文档的内部直传

legacy bank_source仍有两次bank/receipt解析/canonical验证。
新producer的closed_view/check_bank/make_receipt完成真实原校验后，保存文档及对应不可变bytes对象。
wrapper只接自己立即调用返回，核同Work/binding/returned/provisional/无primary、三raw恒等及完整receipt留存。
只免紧邻重复JSON解析，不免原解析、owner事务、bindings/tickets/outbox/close核对。
三bank/edit/receipt原件仍完整写入Journal并计费，再核component/words/全部Gram/全图和renderer参数。
Python私有令牌是源级防误接，不是攻击者不可伪造的能力。

## 7. 完整图与取得路径lower

固定原成功确定图、w无关fee/clock/合法动作；2478状态、7844service、2415TAIL、所有未选边完整保存。
w仅改变四类终值，各类选Q=2^127网格最优点，第一完整envelope及原误差/upper校正不变。
取得政策在终端类别m*的w*下，其整条真实路径终值、费用、clock、合法边与envelope相同。
逐槽核原ndu_legal_actions/资源/fee/child policy_version/真实WAIT；约分Fraction须准确换回k/Q。
完整终值floor一次，另一次原rational核P256终值；无新inverse/query/第二固定w图。
故envelope.tick_value.lo为同w*与该完整政策lower；第一图upper覆盖原连续权重和全部合法政策。
path_interval=None，明确未单独数值重算路径，不伪装原PointEvidence。
不声称新lower不劣于旧第二图优化lower；旧结果保留。

## 8. Renderer

真实BankFamily的renderer_arguments保留全部原字/顺序/Q127分母/SHA；旧recorded family拒绝。
compose用同Work调用原renderer两次，保留完整返回及末checkpoint前缀。
原integer最近偶数统一误差为2^251/2^276。令C^n的P256上端为c_n，固定质量raw扰动κ=.6δI+.4δS。
所选实际字误差仅用于所选lower；全域upper用统一误差，不能以所选误差代表别的w。
lower扣ceil(c_n*(3eI+2eS)/(5*2^276))，upper加ceil(c_n*2^251/2^276)。
交付tick政策在所选lower再扣ceil(c_n/T)，T=10^10；raw路线不扣此项。
沿已审renderer V2 d2af5cf18cd45f7032e60b8d91b9f3baa9d02981，只适合同条件图/targets/fee。
获取前缀不在此NDU目标，真实owner全链目标/货币费/policy gap仍None。

## 9. 预算、准入、失败

同Work100M/原300秒绝对deadline，不new Work、退款或重试。
完整成功预留上界在任何owner效果前检查，但不重复take总额，实际stage仍逐次收费。
intent的owner_action_count_at_intent_creation=0只指获取前前缀，后续四批/12票另保留。
旧硬帽仅给每阶段S≤2359296；619077两阶段总帽来自新整链剩余预算，不是已观测的实物上界。
原encode采用torch.save，未从源码保证实际两S和满足619077；必须在两次同readonly事务按全部blob length核。
超帽保留实际收费/commit状态并失败，禁止换Work/new run试错重放。
局部返回先留存再末check，首错/tb保留；诊断分配失败有lost标记，cap失败不裁原字。
require_live_owner_admission存missing后拒绝，无未来owner/restore/ack/delivery调用。
源码完成不等于private inputs存在、运行条件通过、自然校准或端到端owner目标成立。
