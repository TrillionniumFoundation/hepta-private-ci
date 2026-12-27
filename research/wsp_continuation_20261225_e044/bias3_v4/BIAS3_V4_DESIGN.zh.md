# v4设计：三偏置语义程序，零参数拟合

状态：设计与功能资格阶段；尚未生成新selection/test world，尚未冻结科学协议或执行新质量试验。此方案独立于已完成并拒绝的v3，不修改其任何源码、选择、结果或回滚证据。

## 固定程序与修改合同

直接操作原E6的三个continuation偏置b2[:3]：对每项执行保存的F64加法b′=fl(b−γ)。五个γ预先固定为{1/1024,1/256,1/64,1/16,1/4}，按该顺序编号；没有新梯度、Gram、teacher target或标签拟合，没有alpha缩放菜单。程序生成阶段只读learner checkpoint和γ清单，不读取world/收益标签。选择和测试仍使用行为评价，不能称为完全不使用数据。

仅3个已有参数允许改变，其他4321个网络词、所有table和非网络字段逐字保持。保留原w1/w2、belief、terminal scores、合法mask及first-argmax。复用已资格通过的checkpoint_edit.apply作为底层F64写回，再增加保护全部w2与b2[3]的独立合同；delta=0必须返回原gzip bytes。actual delta仍为Fraction(saved)−Fraction(before)。原R=708199901541993/1125899906842624不变；最大理想范数平方3(1/4)^2=3/16小于R²，但仍逐实际保存词检查。候选存程序recipe和actual bias词，full物化后与seal逐词匹配。

## 理想性质与F64资格

精确共同平移保持continuation内部first-argmax，只改变它与固定terminal的竞争；在同转移law的共同随机性下，候选可提前终止。F64的偏置保存及输出加法可能造成不同实际平移或平局变化，所以不直接将实数结论套给实际Actor。

每个已声明finite world的所有physical states都运行实际保存checkpoint的原Actor，核terminal/mask受保护、三个continuation score不增加，并核更弱而充分的条件：若candidate选择continuation，则candidate action必须等于baseline action。candidate选择terminal时不要求额外比较未执行的continuation排序。状态索引/hash、失败state、原/新score词和动作保留。任一state失败就拒绝该候选在该split的路径前缀资格，仍保留候选及其原始指标，不修改γ，不用baseline代替其失败输出。

该条件保证同一有限world及同一law中候选continuation轨迹是baseline前缀，inclusive调用次数逐路径不增加；费用非负时边费用也不增加。原图重绑到independent law后分别核精确PMF调用不等式。它只覆盖已枚举world，不是所有未来输入保证，亦不推出mean/CVaR改善。root的SEMANTIC_CONTINUATION_GATE_DERIVATION.zh.md已独立说明这一命题；literature代理同意其前提。

## 原有TRAIN上的功能资格

只重用已保存v1 FIRST_TRAIN_WORLD（711 physical/780 augmented）进行全部五γ的全状态原Actor资格；0新world、0参数拟合、0test读取。此资格只检测真实写回、保护4321词、mask/terminal、F64 score及prefix条件，不用结果选γ，也不改变五程序。保留失败程序作为负例，不启动新selection/test。增加preset synthetic near-tie例说明单纯score下降不足以证明prefix，不构造新模型质量候选。

## 预注册的后续独立质量试验

新16个selection和新64个test world，沿用原公开world分布；没有训练split。selection seed在科学源码冻结时生成，test seed在候选seal与完整原E6物化核验之后生成。selection只接触去除nominal的learner checkpoint；full原172,222B checkpoint及nominal只在seal后的materialize进入。

固定report_all为E6、zero_bias3、五个γ原臂、semantic_selected，共8臂。selection候选资格同时要求全16world全state prefix/score合同，以及原mean≥E6、pooled CVaR95≤E6、inclusive calls≤E6；在合格者按原J最大选择，不超过E6则fallback。主比较semantic_selected−E6；五个固定γ−E6为预声明探索比较。此研究没有同目标Adam臂，不得标记成替代所有传统训练的证明。

测试保留五程序全部结果、有限图资格与失败见证。封存selected只要测试任何law的mean/risk/calls门或任何test world的prefix资格失败，就仅把research staging副本恢复完整before gzip；immutable候选、原指标和失败门继续保留，不重选γ。实际J仍为mean−pooled CVaR95/4−calls/100，绝不把少调用当作收益改善。

配对统计固定4000次whole-world bootstrap，重新混合PMF后计算CVaR；primary和五探索比较共用权重，pointwise近似区间条件于冻结模型/选择。保留原mean/calls宽支持Hoeffding界，不通过有限图prefix资格冒充未来总体保证。

## 源码接口与执行安排

拟复用v3已审context.py、worlds.py、原task/deploy/law/graph定义和io_helpers，保留原predict执行与受保护represent缓存及每world三个未缓存资格。新增bias_program.py提供make/apply/verify三偏置程序；semantic_actor.py提供真实动作及逐state prefix资格；run.py提供programs→select/seal→materialize→evaluate/rollback四阶段；statistics沿用已审PMF配对方法，仅修改schema和预声明contrasts。

programs阶段只生成五个程序checkpoint/recipe和零编辑身份，不拟合参数。预计本地单CPU programs约1–2秒、select约8–12秒、full物化约3–5秒、test+统计约20–28秒；这些是由v3已记录Actor数量估算，不能冒称实测。每阶段继续使用真实CPU45/46、wall60、AS1GiB、单文件4MiB及双zip输入总8MiB边界。优先由root决定正式Colab/Kaggle可用入口，若沿用已证明锁定的有界本地fallback，仍须预注册后执行；无新selection/test在审查前开始。

完整方法源、功能资格、host准备脚本、packet schema和冻结hash待实现后交root与独立代理静审。资源超限或协议失败只报告未完成，不放宽预算或偷偷重试。
