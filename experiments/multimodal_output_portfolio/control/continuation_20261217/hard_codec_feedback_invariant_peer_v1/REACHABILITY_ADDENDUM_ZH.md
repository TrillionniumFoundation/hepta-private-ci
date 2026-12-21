# 可复核附录：共享 head 的有限可达性与不变路由边界

这是 T 在独立审阅 P1/P2/P3/P4 后的纸面补充，不改原理论、已执行科学或下一尚未冻结的菜单。所有矩阵均为定义，不表示已经对保存数据做 rank、nullspace、LP 或任何数值求解。实际 θF 仍未由本附录建立。

## A. first-refine 的 16×17 结构

来源：model 281650ab9c84f747bf87d44b771c5837e12ae51b 的 head/initial/advance；tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f 的 build_tree_text_memory。

固定已接收 anchor、八个 context、adapter，以及原 F32 innovation transform。对每个 c 与 s∈{−1,+1}，令 x_cs∈F32^16 是实际传给 head linear 的 private view，定义增广行 xbar_cs=(x_cs,1)。将这十六行组成 X∈Q^(16×17)。F32 有限词均为 dyadic 有理数，所以这是实际表示值上的有限有理矩阵。

这里的 private view 已包含实际 F32 的 h0+s·delta 和 tanh。TREE 的 model_head_argument_state_f32_hex 是 innovation 以前的 h0/h1，不能直接当 x_cs。没有已保存 private words 时，必须另声明获得这些词的真实计算及计费，不能用 math.tanh 代替 Torch 的实际词并声称字节一致。旧 anchor 的后继 trace 不能借此转移到新的 full93 proposal origin。

对某个 numeric 输出 sample 行，参数 r=(w,b)∈R^17。理想仿射值是 xbar r；此段只研究该理想仿射映射，不省略后面实际 F32 运算。

### 命题 A1：非零形式不变方向必存在

rank X≤16，故 dim ker X=17−rank X≥1。任取非零 v∈ker X，则对所有实数 t：

X(r+t v)=Xr。

因此所有十六个首次理想 preactivation 保持。这个命题不要求 X 满秩，不需要当前样本的经验 rank；若实际输入重复，零空间只会更大。

它比“实际 feedback 相同”更强且更窄：它企图保持首次整个 head 的理想值，因此未利用音频不同 sample 但 bin 和相同的更大不变族。不能把这两个族说成等价。

### 命题 A2：一个后续 view 能改变的充要条件

给任意固定增广行 y∈R^17，以下等价：

1. 存在 v∈ker X，使 yv≠0；
2. y 不在 X 的行空间中。

证明：有限维内积空间中 (ker X)^⊥=row(X)。若 y 属于 row(X)，则它消去所有 v∈ker X；反过来若所有此类内积都为零，y∈(ker X)^⊥，故属于 row(X)。这只是一条线性代数等价，不依赖任何求解运行。

若要保留更多 ideal views，把它们的增广行加入 X 即可。加入 initial 的八行后至多是 24×17，rank 可能达到 17，非零零空间不再必然存在。不能将“多保留八个输出”视为没有代价的限制。

所有需改变的 views 未必能独立控制：把后续行组成 Y，方向作用只落在 Y(ker X)。其维数不超过 dim ker X。逐个 y 不在 row(X) 也不保证任意指定多个输出变化向量共同可达。

### 不可越过的机器边界

实际参数需写为 F32，linear 采用实际 TF.linear，外层还有实际 tanh 与 hard codec。一般没有以下恒等式：

RN32(r+t v)−r = t v；
TF.linear(RN32(r+t v),x)−TF.linear(r,x) = xbar·t v。

实数零空间可非零而合法 F32 不变扰动只有零，box/总球也可能排除所有有用方向。共同缩放不自动消除零向量每个分量的有效位数障碍。

因此 A1/A2 只能用于预先选择一个有限候选子空间或排除其中无影响的行。必须另有实际 F32 first-feedback/first-payload 验收或 sound 运算包围，才能升级为机器不变性。

## B. 同原 θ0 球的精确实数几何

将一条或多条行方向嵌入整个 checkpoint，记方向 V，锚点偏移 d=θa−θ0，原半径为 R。暂只看写入前实数路径 θa+tV。

令 a=||V||²，b=〈d,V〉，s=R²−||d||²。对 V≠0，原球约束精确等价于

a t²+2bt−s≤0。                                      (B1)

若 anchor 在球内，s≥0，允许 t 的闭区间端点是
(−b−sqrt(b²+a s))/a 与 (−b+sqrt(b²+a s))/a。
实现可以直接用 (B1) 验证一个 represented t，无需依赖浮点根准确性。

若 s>0，存在足够小的非零实数 t 在球内；若 s=0 且 b=0，任何非零 t 都越界。若 s=0 且 b≠0，至少向 −sign(b) 一侧有小的可行 t。各参数 box [−4,4] 还给另外一组线性区间，可能进一步缩小甚至只留下 t=0。

这些是实数必要几何。实际 Uλ(D) 的逐词乘加/投影/RNE 会改变参数，因此真正候选仍需以原完整 F32 字重新计算 θcandidate−θ0 的精确平方和。不能把 (B1) 或“半径有空余”当作原实际范数门的替代。

## C. 固定媒体子集的一条真正不可行必要条件

假设固定一个 context/law/numeric modality m∈{1,2,3}，物理 law πp 已由严格反馈不变量保证不变。把该模态被评分的 payload 分成必须保持整数样本的集合 F 与允许变化的集合 G。记固定误差 Ep；对自由部分定义合法样本误差的下界 Lp≥0，例如最宽松地用 Lp=0。

任何满足该模式的 checkpoint 都有

Q = 1−(ΣF πp Ep+ΣG πp E'p)/B
  ≤ 1−(ΣF πp Ep+ΣG πp Lp)/B =: U_pattern。             (C1)

若 U_pattern<原 κ，则该固定模式无论使用哪个共享 head 参数、哪个 solver 或哪个步长，都不能通过这一行。因此整个 96 行同时可行的问题在该受限模式内无解。

证明只用 E'p≥Lp 及 πp≥0。它是放松后的上界：把其它样本当成可独立最优，只会扩大可达集合。U_pattern≥κ 不保证模式可行，更不保证共享神经参数可实现。

Lp 可取逐坐标合法整数集合上的最小 SSE。image/video 的 emitted 整数范围为 0…255；audio 的实际 emit 是 round(32767v)，v∈[−1,1]，故为 −32767…32767。固定目标格式允许的 −32768 并不属于这个 emitted 区间，该坐标最小 SSE 至少 1。使用宽松 0 仍是合法、较弱的上界。这里只给符号式，没有读取目标后计算新的行数值。

更细的版本可只固定 payload 中的一部分 sample：保留固定坐标的误差，其余坐标使用合法最小误差。重叠在多个物理叶中的同一 payload 必须先按原占用 πp 合并，不能重复计算或替换成叶均匀权重。

(C1) 是下一模式设计前值得用现有已接收整数资料核验的有限条件。它不需要新神经 forward；但若要实际执行该数据计算，仍须由 ROOT 固定完整输入与有限菜单。本附录没有调用它。

## D. 音频保持与目标事件之间的精确区别

每个 first-audio bin 中，条件 Σδz=0 只保证 feedback。平方误差改善还要求所有事件按固定残差合并：

ΔE = 2Σrj δzj+Σ(δzj)^2。

一对 +1/−1 事件化为 2(ri−rj)+2。对多对事件，若在同一个 sample 上相加，必须先形成总 δz 再取平方；不能把有重叠 sample 的各对收益独立相加而遗漏交叉项。

不重叠 pairs 可以相加各自 SSE 变化，但共享参数可达性仍然同时约束全部 context、innovation 和所有后续调用。一个样本的 17 个 row 参数也会影响最多 152 个 view；音频某一 bin 可改善不等于该模态所有 law/context 行改善。

image/video 若保持首次全部 emitted sample，则其原 feedback 运算输入顺序相同，故无需额外数值误差论证即可保持 feedback；这是比只保持整数和更强的条件。若要用更宽松的“只保留 F32 feedback word”，必须验完整原运算或一个已证明的包围。

## E. 严格走廊实现需要的端点约定

整数最近偶数 RNZ 的单整数 z 原像在实数 s 上为：

- z 偶数：闭区间 [z−1/2,z+1/2]；
- z 奇数：开区间 (z−1/2,z+1/2)。

再与真实量化器的合法 s 域相交。整数区间 a…b 的内边界合并，外边界仍分别由 a、b 的奇偶决定。image/video 还必须包含实际两次 RN64，不得直接用理想 s=127.5(v+1) 取代它。

若已经有 raw 输出区间 [L,U]（及开闭位），以及相对于理想 tanh 的可靠绝对误差 εtanh，可先收缩到 [L+εtanh,U−εtanh]。开端点须保持严格或另留严格正 margin；不能用闭不等式冒充已避开 tie。若收缩为空，充分走廊失败，应显式报告而非夹回一个值。

对严格落在 (−1,1) 的端点才可使用有限 atanh。±1 应作单侧无界的数学端点，或选择一个明确更保守的内点；不能直接调用有限值库函数 atanh(±1)。超出可用域或不满足机器误差前提时，走廊应返回未证明/不可用。

若实际 preactivation 与理想 affine 的误差另有 εlin，内部有限闭走廊的一种充分形式是

atanh(L+εtanh)+εlin ≤ xbar r ≤
atanh(U−εtanh)−εlin，                                (E1)

同时保留所有端点开闭条件。参数写入误差、库实现误差和 input-view 来源必须都被包含在声明的误差中；缺一个便不能将 (E1) 称为机器保证。

不依赖上述全域误差的另一条有效路线，是对预先固定的 D、三 λ 直接取得原模型/codec 的真实词并验所有条件。它给有限点事实，但不提前证明候选成功。本报告不改变两条路线的量词。

## F. 最小文字澄清与后继接线

作者最终 EVIDENCE_UPDATE 37d7480037150136fe47d5bbd7e6c7bba0e15167 已单独纳入下列第一、二项；旧 P1/P2 不需要覆盖：

1. fine64 的 2^64 明确是每节点 actor 的分母；最深物理叶可通分至 2^130。原 TV 公式不变。
2. atanh 走廊保留原量化原像的开闭端点、空收缩区间及 ±1 单侧无界端点。原条件结论不变。
3. 若后继使用多个音频 pair，事件先聚合成每 sample 总 δz 再计算 SSE。此项补足实现计账，未改变 P2 已证明的单 pair 公式。
4. 如果把 A1 的零空间用作候选族，明确它保持的是理想 first preactivation；真实 first feedback、公共 alias、96 门仍须逐点核对。
5. 如果 proposal origin 改为 full93，保持 retained-quarter 的原接受比较与原 θ0 半径。旧锚点后继 trace 不得无条件复用；只有已证明输入与算子相同的具体词可继承。
6. (C1) 可排除过窄的固定 payload 模式；不得把其失败扩大为原共享 θ 全局不可行，也不得把通过扩大为已能实现。

所有现有 actual acceptance、κ、θ0 半径、protected bytes、三 λ 完整报告及 ROOT 唯一执行权保持。
