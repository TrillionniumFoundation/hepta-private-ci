# 两份已接受自然输出头的固定组合与完整验收

状态：独立源码候选；尚未运行本组合。旧 text、image、C 及其原任务和结果保持原字。两个旧任务通过不等于新组合通过。

## 1. 三份原身份与唯一候选

共同原 C owner 为 d42403d389888aef91de0b668c1c473d72422103c9963d544191d2fa3b0010f9。文本 incumbent 为 d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3；图像 donor 为 e0de44a72f7032e781ade21b159bf2dc4ae6d847f5f14af76e59e45b21351a4f。它们是独立成功原件。

在全部17参数块、825327个F64词上检查：

- C→text只允许文本位置1的ASCII33:127共94行，每行16权重及一个bias，共1598槽。
- C→image只允许图像坐标792、795、891，每行17词，共51槽。
- 两者encoder、QVI body、输入actuator、actor、其余头和共同kernel与C相同。
- 从text起，只复制image原件的上述51词；经原head/core构造器重新核seal。新image全参数块等于donor，其他块逐词等于text。

不由整数码求atanh，不重拟合bias，不执行optimizer，不从摘要重建参数。51是授权槽数；实际改变词数由完整位比较返回，不预填。

## 2. 条件下组合不低于image

第i行原C质量为c=(c_T,c_I,c_A,c_V)，text质量为t=(t_T,c_I,c_A,c_V)，image质量为v=(c_T,v_I,c_A,c_V)。硬联合分数为

q(z)=(z_T+z_I+z_A+z_V)/8+min(z_T,z_I,z_A,z_V)/2。

q对每个坐标单调不减。如果实际t_T≥c_T，且组合硬字节确实由text提供文本、image提供图像、共同C提供音视频，则组合质量w=(t_T,v_I,c_A,c_V)满足q(w)≥q(v)。相同观测的完整static15 operation/setup/copy费用相同，因此每行净奖励r_combined≥r_image。固定均匀八行经验律的

CE(r)=−log((1/8)Σexp(−4r_i))/4

也单调不减，故实数经验CE_combined≥CE_image。代码用新实际硬输出逐行验证前提及准确Fraction见证，不用两个F64显示值证明该结论。

这不证明combined≥text。image旧CE改善允许某些行退化，min项也使模态效果耦合；两个分别超过C的候选组合仍可能低于text。旧image原件确有逐行退化，所以新全八行验收不能省略。对text不设逐行Pareto要求，但必须过全经验CE门。

## 3. 完整生成先于新目标

只用已暴露train8，索引8…15。恢复原参数、观测和C/B，然后核新Bank完整observations。唯一组合只依赖保存的参数原字，不依赖新目标。

第一批重新运行text actual static8及四模态emit_all，第二批运行combined actual static8及emit_all。两批全部返回已保存，且bank.target_reads=0后，才解码旧text/image RESULT评分语义、展开其已有emission/score，并读取一次32个train目标payload。旧C参考硬分数来自明确的成功原件；不宣称其为新盲评信息。

不伪封装旧Tree，不免费省掉生成。旧接受身份/B/显示收益是固定已知开发信息。完整旧文件哈希可覆盖不解码的eval字节；不读取eval语义或据此选择。

## 4. 实际头与硬codec接受

两批N8都用真实16维readout、全头和原composer，保存64份payload。输入、初态、readout、actor、kernel保持。原static forward仍实际调用actor并记账；tariff15不表示actor实际工作不存在。

新text必须重现原accepted text所有硬payload、quality、target、fee。CE/NDU字相等独立报告；固定重现容差1e-12；原static CE/NDU一致性容差2e-12。

新combined必须满足：

1. 文本/音频/视频硬字节等于新text；
2. 图像硬字节等于原image donor的完整实测字节；
3. 三图像坐标外的硬整数和所有未编辑参数不变；
4. 全8 target/observation/full-fee身份相同，joint/min和fee subtraction保持精确Fraction；
5. 上节combined≥image的实际前提及逐行见证成立。

这些是身份/接线不变量，失败使程序失败。正常无改善按下一节保留text。

## 5. 三个不同的CE门

原B始终是C的返回F64词。先对实际返回词对应的精确有理数检查

CE_word(candidate)−CE_word(new_text)>δ，CE_word(candidate)≥B_word，

δ=1/10^12。它只比较本机词，不是全IEEE图或总体误差界。

再用两批实际hard Fraction净奖励、原C八个hard Fraction净奖励、B_word精确Fraction，调用原128-bit dyadic/32项Taylor区间模块。old/new/history各8项，再加B和4δ，共26个exp外包。令L_old/L_C为经验矩下界，U_new为候选矩上界，E_delta为exp(4δ)上界，L_B为exp(−4B_word)下界，要求

U_new E_delta≤L_old，U_new≤L_C，U_new≤L_B。

第一式保证实数经验CE改善至少δ；另两式分别保护原C实数经验CE与原F64 B阈值，两者不混淆。无新log/exp F64或LP/QP。原模块的输入域、512-bit division门及callback失败合同不变。区间重叠表示未认证，正常保留text，不宣称数学上更差。

结构、F64、完整实数门全部通过才输出combined候选。随后还要求原件读回、source/env连续、child/outer完整归档与normal exit0/streams。任何执行或保全失败均不得采用候选，fatal fallback是本次之前已接受的text；C/B从不替换。

## 6. 有限范围与实际费用

一个固定参数组合；无新拟合、VJP、训练、位置/码搜索、C0 backup、QVI step、新eval。两批static8共16行、64payload、192decode；实际返回和完整原件开销独立记账。240是16条static15路径tariff总和，不是时间或全部I/O费用。

只支持固定公开train8上的单组合接受/拒绝，不证明全头/共享NN最优、动态优势、样本外泛化或总体校准。动态整树/在线prefix另属独立profile。
