# Variance-F / affine-H finite-history reference — SOURCE_ONLY

本包提供五个可读Python模块、完整数学说明和固定20资格菜单。没有导入、AST或实际运行；Root源审后才可以封物理owner并执行一次。它不重放任何原actual，也不调用原模型、provider或既有H evaluator。

## 模块

- variance_history_types.py：精确Fraction、不可变数据结构、工作位宽/操作数门、向外isqrt与概率盒LP。
- variance_history_admission.py：全历史/预算闭包和每个动作的全domain净payoff盒，beta D门；拒绝只检查incumbent的替代语义。
- variance_history_kernel.py：原F_delta参数化、affine H(v)=s*v子类、基准区间、strict switch、非affine gain传播、setup净界。
- variance_history_cases.py：10正常+10精确拒绝；人工输入全固定。
- qualify_variance_history20.py：保留完整caller-owned input/journal/失败前缀；独立直接中央矩和100-bit整数二分参考，不重用候选sqrt/LP/variance helper。

唯一未来资格入口是run_fixed(fresh_report)。没有隐含main、子进程、网络、Torch或目标文件读取；文件/进程保全由未来owner单独实现。当前contract只有建议资源与冻结要求，不是已启动请求。

## 目标和费用

F严格保持mu-beta*delta*(sqrt(1+v/delta)-1)。本H是显式专门子类；原R381的a*v+b*logcosh(v)及原机器Profile准入并未实现。source_originals中保留原scalar/consumer和单位接合供核对，不由旧PASS继承新资格。

每个联合事件必须解析真实cost/discount/child信息。概率盒与参数Band可以包围相关不确定性，但不能代替缺失的联合law。所有历史action的whole-domain payoff都经过共同beta D<=1门；多个策略和它们的连接段因域闭包而同时受控。

同一模型内共同setup作为精确单原子affine变换处理；未解析随机setup不适用。新增候选费用可让已证gross gain变负，函数明确报告而不退款或静默fallback。真实actor/selector/观察/验证费用若未计入，则actual generator仍不准入。

## 固定菜单

P01的H=2u反例返回15/256，禁止误用p*gamma或只除H的1/16。P02 beta D=1保留保守0。P05同时变化p与gamma，child gain非零，预声明29/2048，并保留8角点的两策略直接参考。P06在同事件内扣(1/4,0)成本，概率盒重叠只fallback。P07共同setup给净15/512；P08新增1/16费给净lower=-1/512且净upper<0。P09 delta=4防止参数族偷换；P10单列WAIT的时钟收益，不称输出改善。

静态预计20 entered/10 returned/10拒绝，8 candidate isqrt、58 backup、28 gain记录；独立28中央矩和18二分root。以上是待检验的固定预声明，非actual成绩。

## 证据与发布

FILES.json列包内其余成员原字pin。SOURCE_FREEZE.json列本次五runtime及合同/证明/固定菜单；source-map保留旧完整证明和实际R381原件身份。旧affine实际、canonical输出桥、旧25/26收集缺口及全48负结果均未改。普通Git refs由Root独占，本包只create blob并完整回读。

需要外部来源时输出仍为DECLARED_FROZEN_FULL_OBSERVABLE_HISTORY_ONLY；score、信息、联合kernel、机器浮点或新参数桥未知时，不得把条件数值lower用于真实生成接受。
