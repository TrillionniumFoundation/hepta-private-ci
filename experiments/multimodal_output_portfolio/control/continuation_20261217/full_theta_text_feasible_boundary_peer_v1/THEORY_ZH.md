# Full-θ Phase I 的文字等式边界：独立静态条件审

这是给共同可行性恢复设计的数学补充，不执行新实验，不修改任一冻结producer或接收器。原数据事实与纸面推导分开。

## 1. 已读原事实和仍待独立验收的范围

原ORIGINAL_TRAIN_FLOORS.json为1104B，SHA6d3b977e404b7a51a7e85435042e5eb61357cb4d7c24b111cc797961717a59ae；8个context的text阈值逐字都是["1","1"]。原codec质量定义见neural_media_codecs.py，Git1e6ede5207f0a41ab642e5d551460e025e1b5f97；原text-memory路径见neural_media_tree.py，Gitae8ae423f7811f6b896e9da2039fe07a426b9b0f。两份源码均已有完整静态阅读记录。本文另逐段复核build_tree_text_memory（364–455）、utf8_allowed/utf8_tokens（60–140）、decode/quality，以及neural_media_model.py的initial/head/soft_quality；最后一份原Git为281650ab9c84f747bf87d44b771c5837e12ae51b。

原保存assessments/baseline-train.json为1233746B，SHAdf1315513267fef0f1a3eb2651e134d4c16b6f5379c8dbd1576edf6df442f4b0；当前只读原记录显示 continuous_q、fine64_q 的all_original32_quality_floors_pass=false，而legacy_hamilton16=true。前两law各有16个非text坐标失败。这是原producer记录；独立有理receiver尚由ROOT运行/验收，本文不把读bool改称新的严格数值证明。

所以设计不能预设677d完整baseline是三law共同可行seed，也不能把从baseline出发的一段参数ray未经核验便称可行前缀。Phase I应明确允许从两目标共享的不可行起点恢复。

## 2. κ_text=1的精确含义

固定某context、某law。设完整73叶概率p_i>0，总和1，text质量q_i∈[0,1]。则

E[q]≥1 ⇔ E[q]=1 ⇔ Σ p_i(1−q_i)=0 ⇔ 对每一叶q_i=1。

最后等价用到每项非负且p_i严格正。若某些叶概率为0，只能推出所有正质量叶q_i=1，不能对零概率叶下结论。

原text分数是1−byte_edit_distance/max(1,输出字节数,目标字节数)。因此q_i=1恰好要求输出与原target的UTF-8字节序列相等；不能替换成“语义相同”或小数上接近1。在当前原五动作都合法、每个动作概率至少1/16、两次创新各1/2的菜单中，root STOP质量至少1/16、一次动作STOP至少1/512、两动作叶至少1/1024。所以三law的全部73叶都有正质量。

更强的离散间隙：原有效文字输出及有效target最多63字节。若某叶text不匹配，则有效输出的edit distance至少1，故1−q_i≥1/63；无效输出q_i=0也满足更强缺口。只要保持上述共同合法菜单，则一个坏叶已使E[q]≤1−1/(1024·63)=1−1/64512。若非法STOP导致菜单不支持或结构不完整，原完整门直接失败，不借这个间隙放行。

## 3. 为什么不能统一正内裕或套strict Slater

无论叶概率是否全正，q≤1已经保证E[q]≤1。因此文字约束E[q]≥κ_text=1永远不可能严格满足；单个law的32行中只要包含该行，就不存在全部严格为正的Slater点，三law联合96行也一样。将每一行统一收紧成E[q]≥κ+ε且ε>0，会使可行域直接为空。

这并不证明整体问题不可行。它说明文字边界应被当作exact preservation条件/可行集合的边界，而非可制造严格slack的不等式。若某个局部代理对其actual质量梯度为零，不能由常规constraint qualification假设自动推出修复方向存在。对文本以外的坐标设置内部裕量仍须分别论证，最终验收必须回到不变的原32κ；不能以代理裕量替代原实际门。

在精确实数softmax/crossentropy、有限logits及至少两个类别的前提下，soft text surrogate如1/(1+crossentropy)严格小于1，不能直接用作κ=1可行性门。实际F32实现可能因舍入或exp下溢把loss变成0、surrogate变成1；这种数值饱和同样不是actual字节质量证明，不能以返回1放行。它可为更新提供方向，但实际codec端点必须另核。统一质量barrier如log(E[q]−1)在所有可行文字点也无有限定义，不能未经重表述便使用。

## 4. 保留旧字节的逐prefix logit条件

考虑原utf8_tokens的确定性规则：每个位置仅在原UTF-8 prefix允许集合A_t中选最大logit，同分选最小token ID。假定已选择的prefix与旧目标一致，因此A_t也与旧prefix相同。旧token为w_t。

在候选的实际represented logits上，以下条件充分且必要地确保该位置仍选w_t：

- 对每个j∈A_t且j<w_t，L_t(w_t)>L_t(j)；
- 对每个j∈A_t且j>w_t，L_t(w_t)≥L_t(j)。

并须有w_t∈A_t及所有比较的logits有限。理由直接来自smallest-index argmax：较小ID不能同分，较大ID可以同分。按prefix逐位置归纳，直到EOS，就得到原字节完全保留。不是对所有257个token无差别比较，禁止token无需条件。

正常visited位置的EOS ID为256，因此它必须严格胜过所有允许的字节token。reserved position63只允许EOS，不读取该row；对应比较条件为空，不能错误要求第64个logit行有正裕量。只需原实际visited前缀；EOS后的行不影响输出。

若从参数步长推这些logit比较，应额外计入shared encoder-state c对参数的依赖、真实F32运算和舍入；不能仅比较数学实数线性化，也不能从两个端点推断整条ray不跨分段边界。无严格正间距的合法较大ID平局点，未必存在一个保持token的双侧开邻域。

## 5. 当前text-memory路由的三个view

每个context的c是同一树model.initial得到的持久状态；mode=text始终把c而非更新后的h作为head参数。固定innovation只有0、−1、+1，所以同一context共有三个实际text head输入view。每树76次总head中有19次text调用，它们重复这三个view；不是76个不同text head。

在固定纯函数head、同一c、相同实际数值后端下，证明这三个view生成同一target字节足以覆盖该context的全部text payload和73叶。必须按每个context各自的c核对，不能跨context合并。实际model.initial只由adapter权重/偏置、固定embedding和mask得到c；adapter更新会改变c。flow更新改变后续h和public grouping，但当前text-memory路由下flow并不直接改变c。full-θ保护不能只固定text head权重而假定adapter产生的text输入不动。

原实际包仅保存head SHA而没有完整head tensor；不能从这些承诺恢复logit间距。新Phase I若要用logit条件作可复核见证，需明确保存必要的实际visited-logit/比较证据，或者仅作候选构造启发并坚持原完整codec端点门。后一做法仍可有效，但不能宣称已证明整条参数修复路径可行。

## 6. 公平恢复的正确结论形式

两目标继续共享同一初值、固定候选菜单、相同实际恢复预算和原box/domain；原初值是否三law可行由独立证书决定。文字约束保留exact endpoint equality，其余约束用预声明相同规则提出修正。QP失败、无可行方向、预算用尽、候选更弱或最终仍违反某κ都必须保留为负结果，不能回填一个“恢复成功”的分数。

最终可声称的闭合范围应为某个明确全θ候选：原所有law与32κ、完整codec/结构、原domain和独立NDU包围均满足，并有完整checkpoint和正常来源。不存在strict Slater并不自动阻止这样的端点成功；也不允许把仅有soft surrogate改善写成硬约束成功。
