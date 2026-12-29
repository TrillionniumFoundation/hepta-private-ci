# 全 ASCII 单字节族的精确评分复用

本文件对应 `source/ascii94_exact_quality.py`，只完成了源码和解析证明。没有调用该函数、旧 decoder、quality、模型或目标读取器。是否采用全94后继实验由根在原B结果保全后另立协议；本包没有可启动的科学请求，也不改原B。

## 1. 与真实旧评分的对应

已全文读取的 `neural_media_codecs.quality(0,decoded,target)` 对**字节序列**使用单位插入、删除、替换代价的 Levenshtein 距离，返回

\[
Q_T(a,b)=1-\frac{d(a,b)}{\max(1,|a|,|b|)}.
\]

这不是字符级距离，也不是逐位置准确率。旧 `memory_codec` 由损坏的输入确定 missing 字节位置和观测长度，目标只在后置 `reward_corruption_check` 中核对；不能从目标重新选择位置或支持。

新函数要求已有94个真实 decoder 完整返回，依ASCII33..126顺序排列。每个返回必须 valid、UTF8、长度≤63，并且只有给定位置的字节不同。函数不产生 payload、不授权目标、不伪造94个旧 `quality` 的调用。它的一个实际返回是新的精确算术结果，必须由新caller完整保全。

## 2. 距离分解定理

写 `a(c)=L·c·R`，目标为b，长度m。定义

\[
P_j=d(L,b[:j]),\qquad S_j=d(R,b[j:]),\quad 0\le j\le m.
\]

则每个支持字符c有

\[
d(a(c),b)=\min\left\{\min_{0\le j\le m}(P_j+1+S_j),\ 
\min_{0\le j<m}(P_j+\mathbf1_{c\ne b_j}+S_{j+1})\right\}.\tag{1}
\]

第二项为空时按+∞解释。证明在标准编辑距离网格上看消耗被选字节c的唯一一步。它或在目标坐标j删除c，或从j到j+1匹配/替换；这一步前后的最优子路径恰为P和S。消耗c之前或之后的任意插入已经包含在相应子路径中。任何最短路径都有其中一种分解；任意两个最优子路径与中间一步拼起来又是合法路径，故上下界相等。没有忽略插入/删除或假定正确对齐在同一位置。

P由L与b的一张完整正向DP表取得。S由reverse(R)与reverse(b)的完整DP表最后一行反序取得。新源码保存两张完整表、两个边界、每个删除/对角基值、全部94个距离及Fraction质量。没有仅保存最小值而隐藏路径计算。

## 3. 更强的零信号诊断

令

\[
D=\min_j(P_j+1+S_j),\qquad M_j=P_j+S_{j+1}.
\]

支持有94类、目标至多63字节，必有一个支持字符没有出现在目标中。任何这样的字符距离相同：`d_absent=min(D,1+min_j M_j)`；m=0时为D。把一个非匹配变为匹配只会降低距离，因此所有支持字符的距离均≤此值。

完整94表不恒定，当且仅当

\[
\min_{j:b_j\in\{33,\ldots,126\}}M_j<d_{absent}.\tag{2}
\]

若相应集合为空，条件为false。充分性由选该b_j取得更小距离；必要性由(1)知比d_absent更低只能来自一个匹配的对角项。源码同时从完整94表和(2)判定并要求两者一致。这个目标相关判别只在生成封存后作诊断，**不用于选支持、删字符或改变候选**。

所以全94覆盖仍可能无信号，例如最短编辑路径总是删除该选中字节，所有字符的质量便相同。全覆盖不能保证一个特定位置对任务有用，也不能保证共享参数的跨节点梯度不抵消。

## 4. I/A/V复用与joint值

同一实际node的强制字符族不改变三个数字head、packet、target。旧源码的三个数字quality仅依各自mode输入与target，因此可引用同一个实际完整硬返回的三个Fraction值。新 `joint_table` 用原式

\[
Q_J=\tfrac18(Q_T+Q_I+Q_A+Q_V)+\tfrac12\min(Q_T,Q_I,Q_A,Q_V)
\]

逐项构造94个新返回，并要求ASCII33的四分量和joint与原完整 `media.exact_reward` 实际返回相等。它没有声称其它93项重新调用了旧完整评分器。原返回、共同数字payload、已释放目标、节点和generation seal的身份仍是外层必须核对的真实来源。

若将已曝光的两个endpoint全部重新生成，94个实际文本payload都必须存在；只缓存评分，不缓存另一owner的真实生成输出。未训练词/原state/数字输出同字门仍必须检查。失配须失败，不因缓存定理而放宽。

## 5. 有界计算与记录规模

每node `n=|a|≤63,m≤63`。两张DP总内格为`(n−1)m≤3906`，总保存表格元素`(n+1)(m+1)≤4096`；全部94候选对角项检查`94m≤5922`。距离/表格元素≤63，拼接候选≤126。输入包含94个完整decoder返回，共至多5922个输出字节及63目标字节。文本Fraction分母≤63。

三个真实数字quality在原codec中分母分别不超过3072×255²、16000×65535²和12288×255²，均小于2^46。新源码用更宽但有限的64-bit分子/分母门；联合Fraction分母在64+64+64+6+3=201位以内。该门不接任意无界Fraction。

这些是函数的确定结构上界，不是实测CPU/RSS或整个N2保全上界。给完整新outer之前仍须计算实际typed记录、完整payload、源/输入、archive、读回、CPU与墙时上限。旧B的16384 entry门不能直接搬过来。

精确缓存版本双endpoint的codec调用账为：36次原完整compose/36次原完整exact_reward；另外3348个文本serialize/decode/visible生成路径；原完整reward内144次score-decode/visible和144次mode-quality；36次新text-cache、36次新joint-table。这样有3492次serialize、3492次生成decode/visible，评分decode/visible降为144，原mode-quality为144，新的完整94表另36个结果。输入装载原有8个public decode以及GC/native/反向调用必须另计，不能消失。新评分的输入94decoder返回来自已封真实生成，必要的完整存档再解码属于另一个只读消费者阶段，不与生产者原调用混算。

当前函数层固定采用上述精确缓存，不能在执行时改成另外93次完整评分路线。后一方案会有3492次mode-quality和3492次score-decode/visible，属于另一实现与调用账，若采用必须另立版本。当前源码/证明没有替根准入科学资源profile，也未启动下一实验。

## 6. 最短真实接线差分

1. 新support记录固定33..126与原输入首missing槽；其身份在目标体读取前保全。新emit先原compose ASCII33，再按完整decoded前后缀构造另外93个文本值，逐一实际serialize/decode/visible；它们的数字部分引用该node原三payload。不得创建假的旧compose回执。
2. 两行18node的1692文本payload和54数字payload、1692逻辑四模态映射全批封存/typed读回。只有新generation gate通过，才复用三个旧exposed export；原72/144/192/128门都不能冒用。
3. 每node原完整reward一次，给上述两个纯函数真实完整输入与原返回；完整保全请求/返回。terminal的94值送原归一CE，equal-payoff走精确恒等式，其他分支保留原raw/zero返回，不盲clip。
4. 原GC五列reverse接94个logit-bars，沿同一生成图至共同94bias；共同偏好函数、law、fee、state/time仍按原位置。新的目标和支持必须有自己的definition/source身份。
5. 是否进行唯一1/16候选及新资源normal，待根在原B完整保全后决定。旧B无信号不得通过原key重跑或原地改2为94；新实验不称未曝光holdout或全局首跑。
