# saved secant 后分析：独立源码与数学限定审阅

结论：在下面明确范围内未见新的确定源码阻断，无需修改冻结源。本审未运行分析函数、teacher、fit、rollout、模型、H或宿主命令；没有普通ref写入。不把源码审阅称为实际分析成功、性能或新质量接受。

## 1. 对象与身份

完整读取 INDEX c5808656015a746356fed87b389ee3b28d55a4aa、pure a2093d6181cfac5bd6f7f5423991cce17e458df9（41684 B、731行）、runner 019df2ab0b8255209685cf72c01be1909e0fa0f6（35729 B、707行）。附属材料化 INDEX306bcb2aa72291d3cf6fdbca15026702ae47f86f及 e7525b64b4bae03936d4dabe0de162f0e987fd81（25249 B、594行）亦全文核读。17个Git对象共254314 B，逐个完整核SHA。末读指缓存重新核全字节，不称第二遍Git网络读取或宿主读取。

入口相对8a0358df父件的9hunk、+207/−232正反全字节重构相同。材料化5hunk、+52/−55由新源反构父件，完整25360 B/SHA3b4b4537c2b964791e8cab6d0c02deade33239d62aeb6adec0ff417a853f34ad匹配公开父pin，再正构相同；未另行从Git取该父件。21个入口helper、27个材料化helper函数体同（仅排除顶层函数之间空白分隔）；完整patch仍不规范化任何字节。

材料化范围为其源码/INDEX/diff及主freeze/map/AUTH接合，未另读246668 B CONFIG或316604 B完整REQUEST嵌入全文，不能扩称二者全字节准入。本审作者也是被引用secant证明的作者；运行实现由runtime作者提交，此处独立核实现，不把自有证明称为他人独立审证。

## 2. 原保存状态与同一联合核

外层负责七逻辑records完整pin、重复键及finite JSON准入。六宿主科学件2713760 B，第七是原H完整stdout1954 B。320行×800个Q24、1280 Q32读出、896合法目标、64根原子保持；Q*未缩放、target=Q*/64只核一次、qhat=实际Q32/4294967296。unique-max否则Abstain选择不变。

保存history/group保留，LR/RL不合并。每层分割同一64原子，子组多重数由保存成员重计并核交集与原kernel；逐节点不换最坏μ。240group/208条件边是原结构绑定，不是本审重新运行分析所得。parent两P字与组相接，Phi(v)=v+a v(v+4)逐child先算再条件期望，未换成Phi(Ev)，未称连续半群。

## 3. 三运输及三非负松弛

D=V*−Vπ，r=V*−Q*(π)，D=r+ΣpκDchild，κ=1+a(V*child+Vπchild+4)>0。代码核保存的一步backup与等式，没有重新求teacher或rollout。
相对共同付费LR baseline的G可有符号，使用不同κ_gain=1+a(Vπchild+Vβchild+4)，G=ell+Σpκ_gain Gchild。两路风险仅乘普通p。全部入边前向累加，DAG汇合不漏；不同深度概率总和可>1，效用敏感度不叫概率。

δ=maxlegal|Qhat−Q*|，α=maxlegal Qhat−Qhat(π)，s=max e_a−min e_a，e_a=Qhat_a−Q*_a，则r≤s+α≤2δ+α。局部粗松弛分为2δ−s及s+α−r；另用
E−D=(2δ+α−r)+Σp[L(Echild−Dchild)+(L−κ)Dchild]
核Lipschitz第三项及根精确和。三项在相同选择边、相同粗L权重上传输，没有拼合两个独立sup。所有有符号gain保留，不只累计改善。原root gain/risk/coarse/lower逐字段匹配；原负lower未升级为正证据，无新adoption门。

## 4. 有限alias范围

桶键是全部800实际Q24加legal mask，再核同桶scores/action一致。每动作Q*范围的一半，是该有限同输入目录任意单值Q预测器的uniform误差下界。min_a max_group(V*−Q*_a)只是桶内必须共用动作时的局部诊断，不构造新policy或全局regret下界。
它不能单独区分线性容量、优化、encoder/history压缩、量化或数值误差；无碰撞不能证明充分状态。共同付费baseline与cheap零critic/零P基线分开，cheap质量仍未知。

## 5. 外层与失败

原H1a2b4dae320-d253-36acf/digest e6cafaa90e561d0ea3317d7688188439290d86e133ff05c246a4b6a025143ab1固定；H0、持久终态、双EOF、整stdout/stderr、summary/MF接合。MF/RESULT两次全hash，六实际消费科学件两次全读；未重新全读原40输出，其余成员保全依赖Root先前接受，不冒fresh全量核收。

182原runtime+已接受10项Fraction扩展和三sidecar保持；新source policy roots准确替换。Fraction/纯模块在epoch.before前加载，新模块/maps首末全核；拒NumPy/ORT/tokenizers/Torch已导入。旧观察不替代新epoch。
一次analyze_saved尝试/返回分账，teacher/fit/actor/encoder/head/P/CALTEST/UJI全0。失败尾部只核visited科学输入，不补执行。完整SECANT_ANALYSIS先持久，RESULT摘要投影；正常五输出与H stdout分开。O_EXCL、fsync、目录fsync、fullread、lateclose首错保留。早写RESULT内部complete不够：必须最终H0+成功summary+MF全件且无cleanup。

H120/work90/final110、MemoryMax512MiB、主读128MiB/写32MiB，epoch独立2GiB请求读。原输入双遍2×(2713760+1644108+594228)=9904192 B。显式wrapper/word/edge计数和8192bit约分后门、16385bit约分前预约上界保留；Fraction内部gcd/整数指令数null，不冒测量。协作clock不能当硬抢占，H才是外部边界。complete在末端summary/clock成功后才真；未记录的在途操作不冒持久prefix。

## 6. 材料化

16source202561 B+AUTH=17文件两遍读；receipt后18件。全部pin/freeze/四Root字段和7个compile-only先于任何mkdir/openwrite；不执行编译对象/import，不写pyc。固定nofollow dirfd/flatname/O_EXCL600/目录0700/fsync/fullread，run_v1必须不存在。
仅approved/source_publication/source_freeze/expires_at_ms可填；旧Fraction扩展不可改。实际AUTH按canonical写，science必须用该真实SHA。正常write上界202561+16384+65536=284481 B。保留旧root普通成员metadata，不删失败前缀、无覆盖/重试。receipt自身/最后close失败会使最终H/stdout失败；不能只看早写receipt内部标志。

## 7. 结论范围

98条metadata/pin/静态计量关联、48个helper体及两份精确diff已核。它们是字符串/JSON/source检查，不是科学资格。未调用任何候选/算子，也未全读物化CONFIG/REQUEST或在本审重新读取全部原科学结果。新的H、正lower、性能、物理费用、生产采用与总体/失败law结论仍待实际，报告不预填。
