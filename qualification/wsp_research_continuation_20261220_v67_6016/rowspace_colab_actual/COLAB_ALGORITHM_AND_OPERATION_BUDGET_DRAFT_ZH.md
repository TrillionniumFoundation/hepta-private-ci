# 正常Colab：精确训练span投影的小合同与算法预算

SOURCE_ONLY；0新target import、rank/消元/投影/候选/forward。先交根审数学与操作上限，再冻结源码和唯一请求。根负责正常private staging/plan/execute/collect；旧UNKNOWN与已完成任务不重投。

## 1. 固定问题及输入隔离

固定原训练H1、D的19个incoming/bias，求Zv=Zu的唯一最小L2代表。算法段只接旧H和D19字，不接test标签或旧测试质量。输入包括：
- 成功unused运行的H1、A/D train logits、D NPZ/flat、原19 F32字、target/train labels/row IDs与producer原件；
- 原三臂A、B(warm Adam200)、C(random Adam200)完整NPZ/flat，保留其原资格失败，不再训练；
- 原TRAIN_Z32×10、TEST_Z2172×10及labels/row IDs/preprocessor；
- 原author_net、已资格整数rational→F32 helper及完整来源pins。

可打包为正常source/data两件ZIP，逐成员绑定且解压总量有界。正常限制：source≤2MiB，private≤16files、每件≤4MiB、总≤8MiB；artifact为规范相对路径且名称≤512UTF8B。不得在代码中inline私有数据。根提供的协议观察副本以其最终核回原SHA为准。

## 2. 有限整数域

逐原F64字解码H为dyadic，不使用浮点乘除。H数值非负，±0数值合并但原字保留。拟冻结：
- H的每个约分分母为2^l，0≤l≤256；
- 0≤H_ij<2^32；
- D19字等于保存F32整数lift，且|u_j|<1/64；
- 失败就停止，禁止临时扩界或改成浮点rank。

L为H最大分母指数，A=2^L[H,1]为32×19整数矩阵，|A_ij|<2^288。19个F32有理数用共同分母2^U写为W/2^U，U≤149且|W_j|<2^143。缩放不改变rank、行空间和同preactivation约束。

每个整数乘、差、除、求和之后检查绝对值bitlength≤32768；非整除或超限是失败，不截断。大整数输出sign+hex，不修改CPython decimal digit限制。

## 3. 精确rank和确定性基

依列0..18，在剩余行中选原训练索引最小的非零pivot，记录row ID和swap。使用fraction-free Bareiss：
new_ij=(p·old_ij−old_ik·old_kj)/previous_pivot，
初previous_pivot=1；每次divmod余数必须0。全零pivot列跳过，不使用数值容差。B取原整数A中选出的独立行。

≤19个pivot，≤608次pivot元素检查；最多
Σ(k=0..18)(31−k)(18−k)=4332
个矩阵元素更新，每项≤2乘、1减、1精确除。保存最终阶梯矩阵、pivot/row序列、真实计数、最大位宽和失败位置。

bias恒1使r≥1。若r=19，报告FULL_COLUMN_RANK_REPRESENTATIVE_IS_D并停止，0RN32/新E/测试；不能称泛化已最优。

## 4. Gram方程与唯一代表

r<19时：
1. 计算G=B Bᵀ上三角并对称复制，每个dot19项。
2. b=B W。
3. 用fraction-free Gauss-Jordan解整数增广[G|b]；固定k=0..r−1，G正定无需浮点pivot。对i≠k,j≠k更新
   (p·a_ij−a_ik·a_kj)/previous_pivot。
   必须缓存本阶段pivot行/列，完成所有更新后置零非pivot列项，禁止读到已覆盖中间值。
4. 每次pivot>0、整除。最后对角为det(G)>0，最后一列n满足G n=det(G)b。
5. V=Bᵀn，则v*=V/(det(G)2^U)。

最多r²(r−1)≤6498个Gauss-Jordan元素更新。完整保存r、B、G、b、n、det、V及共同分母，不调用inverse/pinv。

新增结果验证：
- Gn=det(G)b，≤361乘/累加；
- A(V−det(G)W)=0，完整32行，≤608乘/累加；
- Σ(det(G)W)²=ΣV²+Σ(det(G)W−V)²；
- 实数宽盒检验；若V=det(G)W，报告ALREADY_MINIMUM_L2_REPRESENTATIVE_IS_D并停止。

投影是1个固定有理参数假设，即使未写NPZ也不得记成0。保持Zu不会修复D已有的索引5负LP reserve；该旧结果不重算/改写。

## 5. 保守位宽证明

A元素<2^288。≤19阶minor由Hadamard界小于2^(19·(288+3))=2^5529。

G元素<19·2^576<2^581；b元素<19·2^(288+143)<2^436。G及其b替列minor小于2^(19·(581+3))=2^11096。

fraction-free更新的两乘积及差暂存≤22193bit。V的各项求和≤11389bit，共同分母≤11245bit。完整kernel验证与平方范数检查暂存也在32768bit内。

此证明依赖第2节输入门、固定维数和正确fraction-free算法，不覆盖任意F64或任意大问题。实现仍逐步检查位宽/整除；CPU/wall失败不能临时扩预算重跑。

## 6. 明确算子上限

这些是高层整数算子调用界，不是机器指令数、实际CPU或加速承诺。

| 阶段 | 上界 |
|---|---:|
| rank Bareiss | 4332元素更新，每项2乘/1减/1整除 |
| Gram上三角 | 3610乘及对应累加 |
| b=B W | 361乘及对应累加 |
| Gram Gauss-Jordan | 6498元素更新，每项2乘/1减/1整除 |
| V=Bᵀn | 361乘及对应累加 |
| Gn验证 | 361乘及对应累加 |
| 32行kernel验证 | 608乘及对应累加 |
| 范数恒等式 | 57平方及有限求和 |

fraction-free精确除最多10830次。另19坐标的gcd/有理规范化与19次直接rational→RN32的内部操作另计，不能隐去。r小或早停只减少实际工作，不更改合同。

正常private profile保持CPU45/46、wall60、AS1GiB。拟内部精确整数阶段CPU≤12秒，完整worker CPU≤40秒/wall≤55秒，每pivot与阶段检查，留终态/归档余量；这些是待根审子门，不是已运行性能。

## 7. 唯一存储E

有理v*直接调用已资格整数rational→RN32，不先转F64，避免双舍入；19值只一次。整数lift到F64后仅替换D的19 incoming字。D的另外349字、原A的347非编辑字均保持。E完整NPZ/368字只保存重读一次。

若19个存储字等于D，报告STORAGE_COLLAPSED_TO_D，不重复E测试、不补邻点或再投影。其余情况只有一个E。

## 8. 同环境实际训练门

A/D/E各做一次train32，共96行。A同次H1可保存作后端差异，但不得用它替换冻结旧H并重算投影。

供根选定后冻结的保守门建议：
- A/D/E参数/形状/来源完整，所有logits有限；
- 冻结target21在D、E均正确，原A正确训练行在D/E保持；
- E的全部32实际预测与本次D相同；另完整保存logit字与预测差异；
- 只有上述门通过才测试，失败后不改为较弱gate。

最后一项比“正确行不回退”更强，是当前建议，不是已执行准入。旧H与新cloud H可能不同，理想Zu保持从不替代该实际检查。

## 9. 五个固定末点的完整测试

门通过后按A→B→C→D→E顺序，各完整2172 test。B/C使用原保存Adam200参数，0Torch训练/import。保存五臂完整logits、预测、指标、row IDs，以及相对A/D的全部gain/regression。

总上限8 forward、10956行=3×32+5×2172。历史ROG/本地结果只并列报告；选择规则与停止条件不读测试，不能由任何一臂结果换E或重新求解。测试是development，旧三臂资格失败不追认。

## 10. 保存与未完成项

拟science≤8MiB、单文件≤4MiB，原始字节有上限而非依赖压缩率。整数证明对象可有界分页；写失败/fsync异常poison、保留前缀，不续写重试。最终正常artifact清单/槽数及provider attestation计入collect合同，随实现冻结。

尚待有界消元实现及独立源码审、已资格rational-F32原字恢复、A/B/C/D及输入/producer全pins、当前正常Colab runtime/NumPy来源绑定、最终封套/请求。没有真实rank、投影、E或五臂结果，未假定下一点改善。

