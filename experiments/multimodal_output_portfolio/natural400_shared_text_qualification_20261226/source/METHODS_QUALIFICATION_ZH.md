# 共享文本头：固定八组首次纯资格

## 资格对象

被测 text_interpolation_candidate.py 严格复用 dc5b839bbdda7f946766dab3bef2f12dfe538c91 的11375B原字，SHA53a10d432392d342109d2820c22e453c193a6b32afc9a287dc2299968ddc5f2a。原证明、接口、来源和README也保留原字；其中“0 AST/运行”描述原包创建状态，新静态准备另有收据。

此次没有银行读取器，没有模型、codec、target、NPZ、joint RESULT或eval输入。八个上下文和真实16+1/ASCII94形状都是固定合成夹具。成功不等于实际八行feature满秩、真实头已改善或BLAS得到相同winner。

## 独立闭式参考

取H(r,k)=(-1)^popcount(r&k)，r,k=0..7。对r!=s，非零位翻转把列两两配对，因此Σ_k H(r,k)H(s,k)=0；同一行为8。固定行置换(3,0,7,2,5,1,6,4)，使用七个非恒定列乘epsilon，额外九个零feature，最后附偏置1。

Phi Phi^T=8 epsilon^2 I+(1-epsilon^2)J。每行标签互异，固定ASCII(33,126,48,65,90,97,123,64)。未缩放右逆在其第i个标签列的七权重为H(r_i,k)/(8epsilon)，偏置1/8；其他九feature和未用类别列为0。参考直接写这些式子，不作Gram消元、不调用candidate solver/Work/_affine。

固定epsilon为1、1/64、3/4；对应alpha为1、1/2、1。第二组的七权重达到±4且偏置为1/16，验证原盒下的共同缩放，而不是扩大参数盒。三组位置分别0、62、17，完整验证94物理行索引257*j+c、16权重+偏置，共1598词。

第三组精确权重±1/6不可由F64精确表示。参考使用预固定字0x1.5555555555555p-3和负号；bias1/8。对保存F64词作独立Fraction affine审计：winner=1-7*2^-57，其他七个使用类别为2^-57，未用类别0，margin=1-2^-54。这里不调用原头/BLAS，也不把词的实数affine审计当实际浮点执行证明。

## 八组范围

1. 已知满行秩、八个不同标签、完整布局，exact与rounded均对独立闭式参考。
2. epsilon1/64需alpha1/2，共同缩放触及原±4盒；完整参数和转换核对。
3. epsilon3/4，非二进有理参数及精确转换误差公式。
4. 八行都是bias-only，rank1，标签全33。构造返回NOT_FULL_ROW_RANK_FOR_THIS_CONSTRUCTION；仍有bias33=1的分类见证，所以不能误报标签不可实现。
5. 消费者接手工合法精确见证alpha2^-1074、非零参数±2^-1077。转换后margin全0，28个负零/1570个正零逐词验证；必须不采用。此见证不冒充exact_plan的实际输出。
6. 真实完成65536次add(0,0)，保留所有65536个原返回，下一尝试在算术前拒绝；另真实算出2^65536（65537bits）再因结果位长拒绝。前者不是seed伪造的计数，后者不是运算前拒绝。
7. 完整gram原返回已保存后，retainer主动抛固定RetainerFault。候选不得继续逆矩阵；既有两阶段/2176 named工作保留。它检验callback错误传播，不声称注入OS写失败。
8. 一项完整有界但被篡改的插值见证须在重算全部affine后拒绝；布尔ASCII标签须在named算术前拒绝。公开status字符串不能替代验证。

## 原件、计数与异常

固定16个公开请求：exact6、rounded5、reference3、work2；正常返回11，预期异常5。candidate实际stage返回76，分组8，加资格/phase原返回，合计119个唯一序号原件。原阶段名可重复，但不能覆盖；stage输入/返回、完整异常/traceback及65536值前缀全部保留。

named Work最大完成407014、尝试407015：三个一般exact各≤34599，singular2416、注入gram2176；四个完整rounded各≤51880、伪造consumer25568；quota65536和bit1。部分消元跳过零系数可使实际更少，必须报告实际计数。参考、夹具、比较、转换及大整数内部不进这个计数，不可称其免费或将计数叫全部FLOPs。

新增typed recorder用canonical hexadecimal保留整数/有理数，覆盖故意产生的65537bit返回，避免十进制转换限制和F64近似。记录器限160次尝试、每件8MiB、总32MiB。完成返回先write-all/fsync/全字节读回，随后再检查协作期限；没有声称OS一定成功或可在期限内归档。实际存储失败保留可用prefix并拒绝成功。普通理论不完整primitive trace，本资格也只完整保留公开调用及阶段；quota探针另外完整保留其全部65536返回。

## 实际执行与成功门

执行需要root先发布完整source/executor并逐字核验。normal h固定ROG、现已记录的/usr/bin/python3.14 -I -S -B、nice15、一CPU/线程、稳定唯一key。子工作25秒、CPU20/22、AS256MiB、Popen等待30秒；外deadline45秒、CPU35/40、AS512MiB；normal h60秒。归档大小门与FSIZE分开，均写入PLAN。

在import被测模块之前核全source/executor清单、真实发布回执、实际Python hash/环境及限制。返回后逐个typed原件decode/encode回读、清单和ZIP EOF CRC/SHA核对；外层首先要求真正child exit0和未超时，再核全部119事件与配对、预期异常类型、八组和真实资源。正常h终态及durable日志由root独立读取后才算完整成功。

任何首次错误不自动重跑、不调矩阵/阈值/资源；所有失败仍归档。当前只是新源与静态准备，旧LP18、conditional14、head25/39或其他资格都不会调用。
