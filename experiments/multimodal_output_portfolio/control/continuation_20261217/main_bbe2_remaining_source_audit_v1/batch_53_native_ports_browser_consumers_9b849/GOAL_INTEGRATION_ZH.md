# B53：现有数值端口与产品消费者的具体衔接

## 1. 本轮能确认的结果

固定源为 `9b849ab60cb26677831b3fcac409317093e9585e`，tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本轮新增50文件全文审阅，源字节409815、12283行；没有运行项目、测试、native、encoder、HIA或科学实验。前一批四输出研究链结论来自已冻结 B52 `GOAL_INTEGRATION_ZH.md`（Git ed34e3c55eae1e34c777b93257698f6de4ce7a47）；它不是本轮的新执行结果。

本轮找到的 `NativeInferencePort` 是具体数值调用实现：它接收 Q24 特征，调用冻结原生程序的 prepare/resume，读取恢复后的 child logits 并选动作。这比类型接口提供了更具体的消费者证据。端口自己的冻结记录同时写明 `fresh_encoder_forwards=0`、`production_authority_claimed=false`，因此该事实只能支持其声明的有限数值合同。

浏览器 host、UI client、native shell 都有 owner/receipt 或 projection 代码，但这几个模块没有读取当前 Python 四输出模型的权重、递归 NDU 或训练梯度。把其中一个数值输出变成现实动作，仍须经过原有 FinalUse、generation、request identity 和 backend 终态观察，不能由较高NDU分数直接取得效果权限。

## 2. 分层消费者映射

| 层 | 实际源码及行为 | 已有接线 | 具体剩余连接 |
|---|---|---|---|
| 四模态输入与初始状态 | B52已读的 neural_media_model.py Git281650ab9c84f747bf87d44b771c5837e12ae51b；读取bank中的4×768预编码特征与mask，经四个768→4 adapter形成16维初始memory。 | adapter数值forward及参数训练路径存在。 | bank读取不重跑基础文字/音频/图像/视频encoder；要声称端到端，需要各原输入→真实encoder tensor→adapter的固定dtype/shape/preprocess与梯度消费者。 |
| 研究 forward/output | B52的 neural_media_tree.py Gitae8ae423f7811f6b896e9da2039fe07a426b9b0f。每个物理叶已有完整四输出，最多两次refine，joint=sum(q)/8+min(q)/2，终端费用一次扣除，Q32 ties-to-even。 | 动态动作控制哪一路refine/STOP，最终叶是联合四输出；不能再称只有互斥单模态输出。 | 显式资源状态/预算转移、跨模态语义一致性测量、训练与实际codec质量之间的固定合同仍须具体实现/验收。 |
| 递归NDU | B52的 actual_ndu_assessment.py Git496220f29ebef58f818ae9a0331ce38c8f664295及 recursive_ndu_adjoint.py Git12d44ff17840810bf24348e1d89343cb5563cf9f：条件law、组质量与递归均值−方差/4，h(u)=9u/8+u³/64。 | 研究Python递归区间及伴随源码存在；公共信息组内归一和组质量均是必要输入。 | 原Q24 cell logit route不自动实现这套conditional law、Q32收费或递归inverse；需要数值profile绑定与独立同输入校验。 |
| 本轮Q24 Circuit端口 | qualification/cell_circuit_route_20261208/native_inference_port.py Git82aa055350159cb1c10447820a062db26400fcb4，24–41、59–104、106–187行。 | frozen profile+binary identity；每request唯一目录；prepare/resume两次原进程；恢复exact decision；selected_edge/child head digest/cell id/action width匹配；native U与严格唯一最大child logit选择动作。 | 它消费features_q24，不消费原始媒体；需要当前模型参数布局→Q24 router/child head转换和可验误差范围。端口本身不训练、不给原owner/publish/effect authority。 |
| population版本消费 | scripts/test_hepta_cell_population.py Git1e5648cf1dcdd24caf5ab119bdb4526cb2635585，21–36、58–125、167–210行。 | 源码存在调用已编译CLI的install/open/evaluate/session与跨进程冷恢复回归；7 heads、旧request固定完整旧版本、新request取新版本。 | fixture是1维手工Q24权重及mem/pred bias变化，未给当前827123参数模型安装/恢复证据。未传BINARY时显式skip；本轮没有运行该测试。 |
| Browser实际host/driver | runtime-host.js Git02af3824c63158480b820edef84cc728b8acdecf，293–451、455–575；worker-driver.js Gitb2b6a7e8dcfe635232a35b3b1e56009fbeeb8689，449–522。 | FinalUse fence内持久化dispatch意图；原操作id去重；写pipe边界返回unknown；单独reconcile；未决动作阻止close。 | 真实CLI host class与service plain-object验证不兼容（F53-01）；stop Err后的session清理owner与host状态不一致（F53-02）。这些普通功能问题先闭合，不能绕过授权或unknown。 |
| UI/native OS消费者 | control-ui/runtime-client.js Gitcc32da1c570a96677ce13f99530801e005fcc1ec；native/shell-runtime.js Git3ea3076124be1eede2c3a0c64297692cd6ed3acd。 | 注入transport/backend/platform/updater，coherent view/revision、permission、ack与observed status。 | 异步端口调用后才登记operation，本地in-flight/unknown责任存在缺口（F53-03）；没有当前模型→typed proposal的接线；backend语义去重与现实效果唯一性不能由本地缺口反推。 |
| UI shadow与native outcome | agentd_bridge.js Git282ec069de032697fdb68e5e73488a77525f8712；native.js Git7dbb7bd0fa56eeeae01bd5480955ef4c65e7b17c。 | authority-free bounded projection/proposal；native outcome缺可信receipt verifier时主动拒绝terminal claim。 | structural同步modulePort尚不等于异步Agentd socket产品adapter；不能为“接通”新增未经验证的terminal authority。 |

## 3. 原worker未决观察的准确归属

B52的Servo worker局部operation/callback观察缺口需要放回真实host链判断。host在dispatch前写durable intent并保留operations责任；driver错误或timeout不删除该操作，也不把重试解释为新提交。原id再次调用返回已有receipt，close拒绝仍有unknown的profile。runtime.test.js 199–232、341–366、416–440行针对这些合同有受控fixture，但本轮未执行。

因此本批把“host丢失全部责任”的可能过宽解释明确排除。仍然没有真实terminal观察的操作继续unknown；新host/新worker的存在不能凭空恢复原child已经做过什么。journal的checksum只是完整性标记，terminal状态迁移还受固定identity与单调规则约束。

stop是另一条局部生命周期缺口：driver的finally即使Err也null client/child并清profile，而host只在stopped=true后删profile。应保留同一child的stopping/cleanup责任及实际exit观察，不能拿SIGTERM请求充当已停止。修复不应放行未决browser effect，也不能扩大sandbox/网络/权限。

## 4. 如何把研究模型接入现有产品数值路径

最小可审实现宜按以下顺序安排，每一步对应真实消费者与验收数据：

1. 固定模型adapter manifest：原始媒体预处理版本、encoder身份与是否训练、4×768输入、16维memory、mask、参数顺序/dtype、codec规则、Action/STOP与费用单位。旧bank模型合同可保留作基线，基础encoder联合训练必须另列真实执行证据。
2. 选择实际runtime numeric port的边界。若先导出Q24 child/router head，应明确哪些Python层可以表示、哪些不能，给量化误差与严格拒绝条件；不能把当前非线性memory更新、所有decoder和recursive utility都塞进“action logits”字段后声称等价。
3. 在runtime侧增加纯数值结果→typed proposal转换；请求/语义/模型版本绑定后交原owner准入。public tool controller仍单独拥有执行责任。数值模型不得直接写权限或宣称动作完成。
4. 为同一参数版本建立install→旧请求固定→forward→cold resume的普通回归，再对同一真实媒体固定菜单比较Python与native输出、递归law、费用与NDU。既有population fixture展示了可复用的版本责任模式，但需要当前模型的真实数据与布局。
5. 训练只采纳实际完整验收的候选。ROOT目前报告R2三点均被原filter拒绝，不能预填新thetaF或以过程exit0替代科学采纳。当前native构建仍running的观察也不等于tests pass。

这五项不要求改变既有 FinalUse、lease、owner 或 UNKNOWN 合同。费用需一次清楚归属：若terminal quality已扣费，stage reward不得再扣同一成本。连续时间HJB、有限步非线性conditional risk、Q24 reference路由是不同已声明数值对象，比较前先统一单位和profile。

## 5. HIA在这一边界上的用途

本轮没有调用HIA或重审新的live后端，不能以语言存在预告完整多模态模型可运行。HIA可承载已明确的整数动作/预算/停止/跳跃算子与数值合同，前提是固定backend的lowering、dtype、算子与梯度都已有原身份支持。Q24/整数路由模块可以成为窄实现候选；F32/F64 tensor、softmax/tanh、decoder、recursive inverse与shared-parameter adjoint各需相应算子和独立验证。

项目已有研究forward与真实有限native数值端口，两者之间最小缺口是精确模型/数据/数值profile适配和实际owner消费者接线。B53的普通JS生命周期修复只闭合其本地功能，不会自动完成该模型适配。

## 6. 证据和未完成范围

新50源完整身份、逐段阅读与语义说明见 SOURCE_IDENTITY_MANIFEST.json / COMPLETE_READ_LEDGER.json / SOURCE_READ_NOTES.json；一次r030截断保留零信用，r097同区间完整替代。源字节未改，无项目测试/H/ref调用。B52继承研究事实的完整Git针见 CROSS_CONTEXT_PINMAP.json。

作者固定候选并集2643，DD25 snapshot显式同blob候选2643；ROOT正式仍固定1793/DD25snapshot1795。当前main7e606没有自动转移。全仓12636路径尚余9993个未纳入作者全文并集，原classifier待核52路径单列，不用类别猜测补进度。
