# 独立 availability / request 双掩码接口：窄静态复核
候选包 e93c168f4557ec01f1fc0f6058ac2282da5150fe；tree cd472046eb84b70b31dc956e13eb642cf0cfffc2（388行），tests be27b009e295701a2de08c59b3c66a54096434a8（125行）。基线 a7a224d1490d709f61f760cd1213bbcb05403793。
结论：完整五替换、两个修改函数/新入口、125行测试与合同实读后，未见本接口范围静态阻断。没有运行Torch、候选、AST、H或更改ref；7棵测试树尚未执行。

## 调用及身份
1. 显式入口先拒两个None，再在任何model调用前核四维CPU/F32、二值与非空。NaN不满足二值门；dtype/shape/空集均提前拒绝。
2. initial只收available；原node/advance的mask仍是requested，菜单与结构completion也由requested控制。h保留可用输入的实际数值作用；“policy/flow用requested”仅指其显式mask参数，不意味着h不再携带输入信息。
3. 原四位置参数省略input_available时，available就是原mask；root仍两段、原76/9/73构造与数值调用路径保持。五替换正反全文恢复，不能把新显式schema当旧序列化身份。
4. 显式root为完整h0/available/requested三个原字分量，后续仍是动作与完整输出；隐藏innovation不进入键。同h0而availability不同不会混成同公共history。
5. 新tree_record存新schema/三原字root/availability/layout；payload仍hash-only，不能以record补造bytes或复用旧V1两段root exporter。后续lossless V2必须显式绑定新源与新布局。
6. 独立掩码可以表达video可用、text被请求；不能因此授予encoder来源或部署权。all-available/text-request与video-only/text-request是不同查询，新law须重新验收。

## 回归强度与范围
测试使用真实固定NeuralMedia及旧codec，无initializer随机数。old/default-new须全tree/shared_public/serialized record等值；显式all-one须数值等值但root身份不同。
固定词反例设置video→h12、h12→text首slot的x logit；旧耦合text输入屏蔽video，y基线胜出；新video可用路径保其数值贡献，预期x胜出。首位EOS禁用与下一槽EOS保证单字节负对照，不使用旧错误的blank假设。此为可执行测试设计，尚无实际Torch结果。
Trace还核initial收到video一次、policy收到requested九次、advance收到requested八次；真实合法菜单只text/STOP，非法三模态count为0。其余初始头仍生成并参与原四质量目标，没有偷改评分。
两个相同h0/不同available测试核完整身份不丢；八种坏mask要求模型调用次数为0。共7树、532head/decode、63policy、56advance，仅是测试规格，不能加入未授权单树预算或当实际成绩。

## 独立核对
19项纯文本/身份核封在附表：五唯一正反替换、完整pre/post blob、五候选原字SHA/bytes。新接口不修改旧训练九源、B门、count格式、chance/FAIL或旧实验原件。
旧mask下text质量为0的支持结论不移植到新mask。共同训练profile、producer调用、quality提升、NN表示能力与本轮运行资源仍须另给真实事实。
