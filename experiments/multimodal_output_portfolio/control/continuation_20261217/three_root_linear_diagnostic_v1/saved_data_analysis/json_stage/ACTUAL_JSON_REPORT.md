# 三视图单次线性诊断：五份实际 JSON 的独立核对
结论：已保存的生成F64点诊断在cast之前已有270/369个负margin，cast及实际F32未改变本轮任何组在原gamma=1/256下的通过/失败分类，也未改变最坏rival。不能将主要失败归为cast后来才产生；精确实点积及几何归因仍等原始Z/参数。
## 1. 原件与范围
- 固定prepared包39aba789249c26e47653709344cf09df62c2314b；诊断源d2db303fbf2bdc110d13a2f47b3bf86eaf6720da原字未改。
- ROOT报告正常job1a28e159559-774e-86d3 succeeded0；本报告未独取H终态原文，不把RESULT.complete单独当H认证。
- RESULT：9fa2e4ed87b379502d815369f813d50a82c400bd，21,249B。
- geometry：3482ce68cbbbf7b0db554df0902b387e7d78eb19，24,520B。
- reconstruction：55b2c4960c992642f85e846722f366b7d6aae81c，1,244B。
- probes：5ba62661c49ae0fde6208a84faec2900b15e6f95，15,030B。
- precision：1aab36ae90dc8adc36f3788b4877e7f787817685，60,286B。
以上122,329B全部Git原字/独算SHA/Git核同；其余28个文件尚未由本审查接收。RESULT的33文件/7,134,994B是已核清单与ROOT报告，不冒称本端全收。
## 2. 3399项纯数据核
校验32个completed_files名字/固定shape大小/总量及result自身、30输入/15,119,783B、已收4侧JSON与RESULT身份、历史原proposal前后24行、trial SHA/整数范数/固定计数，以及369组顺序/target/rival/24view/52个SVD记录。
训练target从369组恢复成原ASCII bytes，逐packet SHA等于原proposal根记录；同一packet的三个view原字相同，未读eval。
原JSON整数margin按2^-149精确整数比较，F64诊断标量按其IEEE word精确分类；后者仍是浮点点积及浮点差的已记录点值，不是精确实线性值。
## 3. 接受阈值与cast前后
|阶段|负margin|零margin|正且通过gamma=1/256|达到generation=1/128|
|---|---:|---:|---:|---:|
|generated F64点|270|0|99|83|
|cast parameters后的F64点|270|0|99|79|
|实际F32 logits|270|0|99|84|
369组的原gamma分类只有270个fail/fail/fail与99个pass/pass/pass；generated→cast和cast→actual的最坏rival改变数都为0。
较严格1/128边界确有浮点分类改变：283组全fail、78组全pass，另8组跨stage不同。因此不能泛称“所有数值影响都为零”。
最坏组固定为slot7/view10，即训练P08_25的−1 innovation，目标byte116(t)、rival105(i)：
- generated F64点 −0.00958371555081565；
- cast F64点 −0.009583719239322955；
- actual F32 −0.009583719074726105。
最靠近0的负generated点也为−0.003693148462825757（slot19/view14），不是只有微小roundoff量级的负值。
source报告的最大parameter-cast效应为1.0555296081626864e−8，最大cast-F64到actual-F32效应为1.478895805817615e−8；两者是固定点诊断中的最大绝对差。
对270个负组，保存的负margin绝对值都大于两倍其已报告effect之和。这是对原标量的精确比较，不能替代对原参数/Z点积的严格误差包络。
## 4. 实际字节与一次重建
三个阶段的全部24输出均为UTF8/ASCII bytes 6f70656e20667269646765（open fridge），都在导出的25槽内EOS完成。
每stage恰view21/22/23三项匹配，即最后训练packet P22_105；其余21项不匹配。原initial和soft 0/24匹配。
原64扫只重建一次。全部历史F32头/输出/margin行、combined-text SHA0dcb7b73ee3863b4b365ab05c7b223110c0689965affc03309802a49880d4c6f及原精确编辑平方和都匹配。
17,723次halfspace更新、35,446次box调用、64次ball检查/0次ball rescale；生成编辑范数点值约2.0915747080623173。box调用数不能证明有多少坐标真实触边。
这次重建CPU点值约3.114859037/墙钟3.126731871；全诊断RESULT为CPU16.309166/墙钟18.620312285/RSS350,253,056B（出版前观测）。正常外层与完整日志以ROOT实际原件为准。
历史F64生成词未保存；新F64即便舍入匹配也只属于此次重建，不能冒称找回唯一旧F64轨迹。
## 5. 已保存的数值几何
soft完整24×17的SVD点结果：numerical rank17，smax≈4.91308061694，smin≈5.31869633252e−6，condition≈923737.75636。
initial对应rank17、condition≈923978.21283。所有活跃子矩阵均达到min(rows,17)的source数值rank；最差soft condition约3,453,359.88802，发生slot11的18×17子矩阵。
这些值显示明显方向尺度差异，支持后续检查正规化/块约束的几何问题；不证明精确rank、ineq不可行、R8不可行或bias主导。
原始Z/参数未在本端收齐，尚不能计算精确Gram、bias能量、目标差方向、顺序法向耦合、原空间必要半径下界或G/C/A严格分解。
## 6. 下一分析已经冻结
方法原件f7262f303c2d7edc98b9c566310447c6fc50c56a先明确：保存F32/F64词转dyadic整数；精确G/C/A与F64点积差分；同槽单约束/两锚必要半径取max，再按独立25槽求和。
对顺序干扰只报告法向耦合与已保存终态关联；没有每步rival/clip/deficit轨迹，不重跑算法补造因果。没有F32统一误差界时，实线性不可行界不外推为实际TF.linear不可行。
原门/R8/盒/4臂4轮不改，不提新方法先验成功。分析过程0候选、模型、AST、SVD、H、ref操作。
