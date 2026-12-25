# Q147 共同编译产物上的固定 Adam 对照

## 1. 状态与比较目标

这是源码准备，尚无训练结果。只有共同任务 wsp601614-q147-same939b-common-20261220-v1 正常收集的完整科学成功结果、八件共享原字及官方资源回执，才能冻结训练输入。控制器退出或文件存在不等于科学完成。原 UNKNOWN 由原身份对账，不由本方案改写或重投。

训练 key 保留 wsp601614-q147-same939b-adam-20261220-v1。旧完整编译加训练方案从未执行；本稿只替换数据入口。原 train_same_rows_adam.py 全部 4718 B、SHA35f37237e4fca867cad376d14d60b6a672bcb9301aed3fb28e0b0a3e14cfdc11 保持不变。初始化是原 R3 Q147，不能用939b权重、蒸馏标签或训练后结果调参；Fresh6不读取。

历史直接 LP 最小化 L-infinity 改动；拟议 native proposer 最小化 L2 改动；Adam 优化固定比较 logistic 损失。三者共享原问题参数域、比较身份和末点验收条件，算法目标不同，不能称同目标函数复现。

## 2. 完整共同输入

八件为两个H49原字文件、新域group IDs、13165行身份、数值RHS、686固定参数字、原R3模型和精确合同ZIP。统一使用 HIA shared_rows.py 的 source 模式，以整数/字节操作恢复矩阵并核完整dense SHA；不调用common compiler，不选择witness，不重求区间、RN reserve或固定Belief点积。

矩阵方向是 A q >= rhs，旧8865活动行接新4300行。旧规范正零与新保留符号零规则不变。全部条件为旧19959比较、新10322比较、16404固定B trust和一个完整196维半径门，共46686条。移出矩阵的17116常量行仍完整绑定与复核。

| 精确有理数半开范围 | 数量 | 保存内容 |
| --- | ---: | --- |
| [0,13165) | 13165 | 活动比较原始RHS，无新增数值收紧 |
| [13165,24259) | 11094 | 旧零Q比较原始RHS |
| [24259,30281) | 6022 | 新固定分差及first-legal开闭方向 |
| [30281,38483) | 8202 | 固定B的d，各检查1-d和1+d |

全部38483项无损解码。旧常量检查 rhs+2^-36<=0，新常量依原身份检查严格正或非负；全部16404个trust式检查非负。活动与常量身份不交且完整覆盖两域。这些是保存标量的精确复核，计入成本，不是新的H/Belief点积或端点推导。

最终协议逐件绑定八文件到实际common RESULT.retained_outputs的整件SHA，并保留实际RESULT、原aec32c协议全文、官方before/after和收集终态。loader先对两份全文核原字SHA，再要求common真完成、原输入不变、编译一次、训练/候选/Actor均零。实际八件SHA未到前只保存不可运行模板。

## 3. 训练与参数域

只修改三个49维Q头，固定B49、第一层及其余字段。686原字依次是R3 Q147、147下界、147上界、B49、parent196。R3必须已位于保存有向内盒；失败直接拒绝，不用初始投影替换起点。

损失为 mean(softplus(rhs-A@q))，梯度为 -A.T@sigmoid(rhs-A@q)/13165。这不是完整Actor交叉熵或NDU梯度。固定1000次full-batch Adam：学习率.01、beta1=.9、beta2=.999、epsilon=1e-8位于平方根外，两个初始矩为零，无weight decay、随机、采样或调参。每步逐坐标投影到同一保存内盒。仅取第1000步，不选best iterate，不按中间成功率改变停止条件。硬预算先耗尽即记录失败，不生成挑选的早期模型。

## 4. 唯一末点与后验

第1000步后只冻结一次Q147候选。先精确核连续坐标在原有理内盒，再用原整数RN-even helper把147个F64字舍入F32；逐坐标独立相邻网格验证、精确F64提升、原存储误差界和外盒检查。实际NumPy数组147字必须等于整数提升字。完整模型保存并重读后，196头字必须等于候选Q147拼原B49；所有非Q字段规范序列化逐字相同。失败候选保留，不覆盖重试。

exact_shared_final.py在存储后候选上检查全部13165活动比较。每个必要(origin,group,action)的H49·Q49用Fraction精确求值并缓存；至多26330个形式、1290170个精确乘积。这是每行最多两Q动作导出的静态上界，实际数另报。H为保存原字，没有body、Actor argmax或Belief sigmoid。活动比较的原正margin已在RHS中，不再次放松tie。常量first-legal严格方向由原元数据保留。

固定常量及trust继承以完整非Q字段和B49原字验证为前提。完整parent196平方距离以Fraction重求并要求<=16。报告两域原身份失败行和最小精确slack，不挑容易子集。通过本后验仍不代表实际Actor、全域浮点、NDU/root、独立泛化或部署资格；后续真实质量门须绑定同一冻结候选另行准入。

## 5. 资源与成本

正式private-input限制最多16件、单件4MiB、合计8MiB。计划八数据件+源码包+协议两件；必须用common实际account和全部实际字节核准，不能用估计冒充完成输入账。入口<=262144B，不绕限制。当前实际共享字节未到，因此没有实际执行命令。

沿原科学child：单CPU affinity、nice15、CPU45/46秒、wall60秒、AS1GiB、单文件4MiB、nofile64、core0；内部whole-process CPU40秒、wall55秒到达即失败。保存实际Python/NumPy/BLAS文件SHA、线程数和FE_TONEAREST前后。native seccomp和Python audit禁止新进程、线程、网络、SDK及SciPy/solver；不声称硬aggregate cgroup隔离。

完成时固定计数：一次shared decode、38483有理数、33520个保存常量/trust谓词；1001次Aq、1000次转置梯度和Adam更新、147000坐标盒投影；147次RN32、147提升字核对、196存储重读字核对、13165活动精确比较、196项半径求和。零solver、common重编译、Actor/body/Belief sigmoid/DP和新标签。失败前真实计数保留。

总CPU包含解码、标量门、训练、冻结、精确后验和失败部分。阶段时间只统计已完成阶段，不能将其和当失败任务总成本。官方after补足worker保存RESULT后的关闭成本。历史直接法冷启动、资格验证和复用现成候选成本分列；历史LP与新Adam硬时限并非预先相同，不由这一次1000步成败泛称训练或直接法普遍优劣。

## 6. 准备记录和剩余门

首次worker生成多余逗号造成AST静态SyntaxError；原稿保存在source_draft_syntax_failure。仅移除逗号后全部八源码AST/compile-only通过，记录DRAFT_SOURCE_STATUS.json。此前没有import、shared解码、训练或后验执行。

待共同任务实际完成后，冻结八件hash、上游完整RESULT/官方终态、同源decoder expected、完整输入账及唯一venue/entry/资源协议；根审阅后才允许一次训练。输出必须固定OUTPUTS.zip和监督器终态，失败分支尽量完整保留，不因某个可选候选文件缺失伪装为成功收集。没有任何训练、LP、Actor或DP的新准入。
