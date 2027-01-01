# 直接 NDU 浮点训练核与独立参考：源码独审 V2

审阅者restart_ledger；候选/参考作者ROOT。结论：PASS_SOURCE_WITH_DIAGNOSTIC_SCOPE。R1与R2在以下精确版本中闭合，没有其余确认的源码必修改项。该结论不是候选、参考、资格或自然实验已经运行。

完整parent6：e0cc1737c16e1ea66cff92a2917289586aac7b23，56036B，SHA256 7f69246aea2f093d336daa8b01e0572268fc0f96f3a19b6d3cccad4dba729aae。六原件共908行已全文审阅：contract d05381bc；objective041c4757；optimizer1d47800；init68955d6e；方法76c39cb5；reference bd9ab82。原V1五件61d724e3与参考609fcffb保留。

## 1. 输入、目标与范围

prepare的模型/模态/上下文/标签/特征、DAG/边、Fraction、费用与完整轴检查均与方法描述一致。实际features和baseline质量被复制，特征除以max(1,norm)，基线先精确声明为新B再使用float64计算及log。签名绑定变换后的数组、任务、law、utility、全部节点和费用，但不证明输入来源真实性或真实law校准。

名义Prepared应来自prepare并按只读调用约定使用。Python frozen dataclass和ndarray只读flag不是对恶意进程内修改者的安全边界。当前资格必须使用已保存的原输入及prepare路径，不能伪造Prepared再称准入通过。

基础fee≤1/64、mu≤1/2、共同球半径1/4，在理想约束下保证根总fee≤1/32；leaf不收费，root显式Chance，所有零质量边也必须可达。代码是固定已付费完整bundle，不枚举另外付费支持，不退还失败或未采用工作。

原Fraction在计算时转成F64；浮点law的和、phi/gauge/球边界及softmax有舍入误差。代码没有把这些误差向外覆盖。源码的系数是理想归一模型的解析梯度公式在F64作用点的计算；它不是该浮点程序的严格实数导数包络。已有方法明确BINARY64_DIAGNOSTIC，本审阅不将其升级为证明。

## 2. Forward和reverse核对

logits轴kld,kcd→kcl、完整归一log-softmax与所有实际q行一致。JointLeaf使用同一配对情景的模态效用，非负eta和≤1。theta与model/label/feature轴对应正确；所有模型均计算，eta0不偷偷跳过声明调用。

Chance先取同点mean、中心平方variance，再用固定64步二分求h逆。非零rhs每步计inverse_steps，保留实际残差最大值；残差不是向外根包络。h'的tanh形式、系数
p_j[1-beta(U_j-mean)/sqrt(1+variance)]/h'(U_parent)
与所声明单位步公式相符。

反向按逆拓扑遍历，adjoints[child]+=父贡献，能累计共享节点的全部路径。true叶使用实际posterior，surrogate用冻结r；weight梯度eta*r/w，head梯度eta*r*(e_y-q)phi^T。根编辑费对全部Theta贡献-mu*Theta/h'(U_root)，未被误收在leaf或重复到每个中间节点。

current_anchor始终由当前真实q/w产生，即使本次求的是surrogate，也不拿surrogate leaf值反造posterior。外部Anchor只校验本problem与合法r；普通evaluate允许固定的合法下界锚。optimize的touching锚则确由实际current真实评价取得。

## 3. 模式与采用逻辑

single_head严格要求一个bundle；每个模态仍可有自己的head。joint_minorizer与fixed_mixture_minorizer均采用冻结posterior下界；固定w没有被误当成头问题的凹性证明。

头投影先消标签均值，再缩到略内缩的共同球；权重用epsilon-simplex投影。内缩和2e-14门都是浮点措施，不是精确可行性证明。

每个MM迭代先读surrogate_touch，再保留同点gradient和raw gap proxy；候选须通过leaf盒、Armijo、lower≤true诊断，并另读真实目标。观察到true下降即拒绝。只有保存proposal_accepted后才更新实际状态。固定w路径没有写入新的组合权重。

linear_gap_proxy使用gauge投影后的球支撑函数，以及可选epsilon-simplex支撑函数。对于受leaf域约束的surrogate，这只是放宽可行域的线性诊断；last_preupdate_gap_proxy名称保留旧作用点含义，没有拼成新点同点严格gap。exact_global_gap、校准、增量训练费及净收益均null，DENY_ALL保持。

预算用同一个Work，评价进入即计attempt；正常BudgetStop可保留最后已完成true点。没有initial true时，零预算异常传播，不能返回虚构初值。Deadline持续传播。64outer/12trial/512evaluation都是上限，不能据这些上限宣称全局最优或驻定。

## 4. R1：科学失败原链留存

旧optimizer c13f3932的evaluation_failure只给异常类型/消息，正常Domain拒绝后会失去该次原traceback；这是确认的V1留存缺口。

修订1d47800新增traceback导入及完整format_exception链字段。仅两处文本替换；全文重建与新blob逐字一致，数值算法、参数、预算、模式和返回行为未变。

record任何异常均标记ndu_retention_failure。DomainViolation分支见标记就重抛；BudgetStop正常停止分支同样重抛。若科学异常之后record又失败，原科学异常保持主对象，secondary原对象附于ndu_retention_secondary并注明，不能把留存故障当作普通拒绝或正常预算结果。资格必须实际覆盖这两种类别及组合首/次错。

这里仍要求外层record真正持久化原件；同步callback接口本身不证明落盘完成。任何“已采用/已返回”的前缀event仍受最后实际异常、退出和完整归档支配。

## 5. 独立Decimal参考与R2

参考不import候选、NumPy、candidate h/inverse/reverse。原float.hex先精确解释为Decimal，再从原features/mass独立构建数学phi/B，使用baseline*exp(logit)归一和forward Dual。它没有复用candidate处理后的logB或posterior作为oracle。

pairwise variance=Σ_{i>j}p_i p_j(y_i-y_j)^2，与候选中心平方实现不同；forward梯度自然累计共享DAG路径。280步二分求值，再除以独立h'求隐式导数，100位精度。锚由其原Theta/w重新计算并冻结梯度，不从候选r复制。

小参考明确限制≤4model、≤4modality、≤4context、≤4label、≤2feature、≤16node、≤64ambient参数。它不是候选全部高维输入的穷举验证，也不是向外舍入实现；numerical_crosscheck_only=true，outward_roundoff_proof=false正确。

旧609fcffb没有共同checkpoint且失败时局部counter不可见。修订bd9ab82增加fresh caller-owned partial_work与必需checkpoint，在入口、context、node、每个280步及返回前检查；原异常附同一partial字典并原样重抛。attempt/return、inverse迭代和已完成node值均保留。参考不声称保存每个Decimal临时变量。

R2共11组窄hunk，全文重建一致。Dual运算、phi/B、pairwise variance、280步、100位及输出数学均不变。末次checkpoint失败时reference_returns仍0；已完成数学不等于成功交付。

## 6. 必须保留的资格界限

后继采用13组、14个public调用的小资格矩阵，重点区分：单头强凹实例、双头同点/下界、固定混合头、共享DAG、纯根费、配对风险、真实Domain/预算及留存首/次错。资格由restart_ledger编写，需ROOT独立审阅；本报告不能作为自己资格实现的独审。

固定目标passing24个evaluation entries、21completed与硬帽79必须按实际核验。13次参考仅在全部candidate原件封存后进行，包含一次partial-work控制路径。与旧CE、M4/M9或自然运行的通过记录分别列账。

当前未做AST、import、fixture构造、forward、gradient、训练、参考、模型、科学provider或Git ref修改。ROOT的AST-only是作者元数据，不是本审阅执行或数值资格。

剩余真实工作包括资格源码独审、具体环境/期限/容量及durable recorder绑定、Runtime一次实际执行、完整原件交付和独立结果核对。理想头F64误差、高维有效梯度界、自然校准、decoder质量、真实费用和净效用仍未由本核闭合。
