# FIT64 同一共享384任务头：prefix/full 联合构造候选 v1

状态：源码已冻结，未执行新 Gram 求解、缩放选择、head 调用、typed 导出或图/NDU。
该候选沿原头和原量化算术，不增加观测维数、运行时标签或阶段选择器。
此处的 retained 诊断只消费既存 FIT64 原件；不能作为新候选的实际结果。

## 1. 已发生的问题及其范围

原共享 K1024 头只拟合64个 full384 公开键；它的部署入口却对32个 prefix 键也使用同一组系数。
完整本地资格返回96个真实 packet 分数，原输入、原head算术和 strict score>0 判定均有保存。
full 每输出错误由旧10/11降到0/0；prefix 则由旧16/16升到32/28。
这不是已经查明的数据布局错误；是 full-only 监督没有约束 prefix 响应。

32个 prefix cell 全部 mass=4，16个 ones=1/zeros=3，16个 ones=3/zeros=1。
每个 cell 都有唯一多数标签，条件 signed mean 为±1/2。
当前新头在左8、右6个 cell 选错多数标签，每次把错误质量从1变成3：
额外错误为左16、右12，合计28；因此本批新60错=不可约32+可避免28。
逐side重新接合的不可约下界为16/16，而非仅从总32推断左右相等。
96个已保存分数都非零。旧 retained checker 曾用>=0，原科学始终用>0；
原checker及其11,897结果保持，Root另作严格阈值复核，本候选统一用>0。

现成原秩证据只证明左48、右48各自满行秩，及跨side full64满行秩；
这些均不蕴含跨side全部96行满秩。新96 Gram的正定性尚未知。

## 2. 固定的唯一拟合与参数类

使用原 PUBLIC_PACKET_RANK、PUBLIC_TASK_SUPERVISION 与原两个输入准入函数，
先按完整384词向量接合64 full和32 prefix；两集合必须不相交。
顺序固定为原full顺序64行，再原prefix顺序32行。
全部256个side-observation的标签计数只离线使用；head函数只收到384 Q24特征。

Q=2^24。bias固定0。对每行，mu=(ones-zeros)/mass。
预注册唯一基础尺度 M=32；full目标h=±32 ticks，prefix目标h=±16 ticks。
不对两组拟合不同head，不把level、side、world或audit ID加入head输入。
一个共享384权重，左右两份typed导出参数完全相同。

令整数矩阵X为96×384，G=XX^T。
只做一次原fraction-free Gram求解 Gv=h；正leading pivot共96、精确整除和全部96残差必须成立。
W*=X^T v，p_j=RNE(Q W*_j)，ties-to-even。若G奇异，第一次非正pivot即失败；
不做伪逆、选行、ridge、第二target或备用拟合。该失败只排除本次构造，不证明原head类无解。

原约束逐字保留：
sum p_j²<=2097120²；max|p_j|<=Q/8；
typed max|p_j|<=Q，sum|p_j|<=3Q；bias=0。
若基础p不通过，保存完整base结果及计数，停止，不进入scale或reader。

### 联合监督目标及其局限

若在同256个已暴露side-observation上取标签z∈{-1,+1}、响应尺度M，
条件平方损失分解为
  (1/256) sum_obs (xW-Mz)^2
  = sum_i (mass_i/256) (x_i W-M mu_i)^2
    + M^2 sum_i (mass_i/256)(1-mu_i^2).
第二项与参数无关；本批等于3M²/8，M32时为384 tick²。
满行秩时等式插值把第一项降为0；舍入后的实际头仍须另核，不冒称舍入loss为0。
这是固定任务解码子问题，不是全局NDU目标。原C若无法容纳这个等式解，本方案直接停存，
没有隐藏的prefix/full权重扫描，也不证明受约束近似解不存在。
新增prefix约束可能改变所需范数、允许倍率与full扰动间隔，因此必须完整报告两组margin。

## 3. 精确插值与量化结论

若96 Gram正定，Gv=h给XW*=h。由于W*位于X的行空间且正交于ker X，
对任何另一解W*+z，||W*+z||²=||W*||²+||z||²；
故这是本固定等式系统的唯一最小L2解，不是带C约束的全局分类最优解。

设S_i=sum|x_ij|。每系数RNE误差<=1/2个整数tick，
原单行head在query=key=0、value=local=p、bias0时恰为RNE(sum p_j x_ij/Q)。
原实现的四projection与每次head六次RNE仍全部执行；相同value/local的RNE误差不能重复相加。
原C保证投影与最终8Q clip均不触发。
因此
  |score_i-h_i| <= S_i/(2Q)+1/2 = (S_i+Q)/(2Q).
full最大S=267106971，prefix最大S=268231774，二者界均<9 ticks。
所以成功基础头 full严格signed margin>23 ticks、prefix>7 ticks；
整数margin分别至少24和8。strict score>0的全部96多数判定不会打平。

此时full错误质量为0/0，prefix为16/16，后者仍有32次不可约错误。
不能把prefix条件期望拟合成“每个隐藏世界都预测正确”。
每个原reader真实返回先保留pending row，再做独立dot/RNE和标签核验；失败返回不删除。

## 4. 预注册几何放大：仅一个方向、22个固定候选

为避免把M32的小分数误写成保留原15994-tick full margin，
基础p和基础96返回全部保存。随后只在K=2^0,...,2^21中检查原L2/L1/坐标几何帽，
选最大合法K，且保存所有22行检查、所选和下一失败行。
选择不读取head分数、标签错误率、risk或NDU，不重做Gram或目标。

基础p非零。2^21>2097120，故K=2^21必违反L2帽；
K=1已通过，因此这张有限表确实覆盖全部可能合法2次幂，不是任意截断。
选择后p'=Kp，只再做一次固定96-key原整数head pass，即总192 head调用。
即使K=1，第二pass也是预注册计数，不由观察成绩追加。
实际K未知，不硬填1024或任何具体成功值。

放大后相对理想K h的系数误差是K/2，而非新拟合的1/2：
  |score'_i-Kh_i| <= (K S_i+Q)/(2Q).
此式仍保证同96多数判定，并由代码完整比较base/selected的96输出bit。
master取p'/Q，均为精确F64；原exporter将来必须实际回到同p'。
此阶段仅生成F64原词，typed exports、Python/native资格均仍null。

## 5. 同一输入扰动口径及与旧头比较

统一考虑原384 Q24输入词每坐标整数扰动|delta x_j|<=D，且扰动后仍在原feature box。
令L=sum|p_j|、m为某level全部多数signed分数的最小值。
RNE前后各至多半tick，故新signed分数至少 m-1-LD/Q；
该式严格正即保证同多数符号。报告固定D=0,1,256和最大满足严格式的整数D。
同时保存每个level的精确min signed dot，可给更紧的
  2 min_signed_dot - 2 L D - Q > 0
界。base、selected、旧K1024均可用同一保守m-1口径比较，不能只比较裸score。

旧头full m=15994、L=25237504；旧prefix多数signed margin=-41260，不能给所有prefix正确的扰动保证。
新base/selected的L、两level margin和radius均待一次实际构造产生。
K同时放大信号与L，只改善舍入项占比；不能把K倍分数说成K倍输入扰动稳健性。
这些是已保存输入附近的解析盒界，不是噪声实验、分布鲁棒性或自然语言语义保证。

## 6. 为什么先选共享头，而不是“旧prefix+新full”

公开level可支持一个阶段分派程序；原控制中refined flags已公开。
但旧左右prefix头加新共享full头需要额外参数身份和分支，
不能冒称原单共享head，也不能把选择运算/时间免费添加到旧service profile。
本候选不新增该分派，所以每次推理仍原四个384投影、原head服务1资源/1时长/1/1024名义费用。
如果本唯一共享构造失败，应如实报告，再另审阶段分派；这里没有自动fallback。

## 7. 计算、内存与执行边界

唯一入口 runJointTaskConstructionOnce(files, helpers)，文件哈希全核后才加载纯函数。
helpers是已审UTF8/SHA256与毫秒时钟；原两个JSON输入及六JS源码恰八件。
一次V8调用；一次96 Gram；零optimizer update。
成功时：4656 Gram dots/1787904乘；875520 fraction-free更新/1751040乘；
875520整除及同数余数核；9216 Gram残差乘；36864右逆乘；384系数RNE。
22几何候选；192原head返回/294912投影乘/192 attention pairs；
另73728独立dot乘/192独立RNE。
原Gram每类计数帽10000000、已检查matrix/predivision上限8192bit均不改。
这些是逻辑算术计数，不是物理I/O。

原track在乘减结果后检8192bit；不谎称所有瞬时乘积也<=8192：
两个受帽matrix元素乘积最多16384bit，其差最多16385bit，然后立即受原8192门。
Gram初值受96×384、Q盒约束；其他residual/right-inverse/RNE临时量更小。
矩阵A最多9312个BigInt，G9216个；bigint payload有有限界，但不等同V8实际RSS计量。

入口每个Gram外层、每个readout、每个几何点检查120000ms合作式工作期限，
时钟倒退也失败。它不能打断单个BigInt原语，且不是OS硬CPU/RSS限制。
REQUEST明确采用原纯V8构造方式及有限操作帽；不伪造H进程资源收据。
正常/失败结果按同一schema保留；Root保存原结果，任何失败不第二次调用。

## 8. 后续实际资格接合，当前不执行

当前 Python task_rebuild_inputs.py还硬绑定旧candidate bytes/SHA、scaled-candidate.v1、
K=1024、旧training-result SHA和full margin15994。
因此新candidate不是可静默替换的drop-in文件。
未来须在新namespace显式绑定本次candidate/result SHA、actual K及两level margin；
原 english384_head_export、原head和其约束不改；不得放宽margin到一个任意常数。

原raw272、原64world、32 I0、联合law、clock、成本、所有旧结果保留。
新candidate须原两typed exports及96实际reader返回，逐原词匹配本次选定p和JS结果；
再重建head事件/terminal及同law完整graph/NDU。保留full改善和prefix变化两组分解。
不能因分类错误率改善就继承旧最优NDU或两个输出的联合误差相关性。
base与scale同96 bit并不允许把旧graph字节冒成新graph。

当前新增图/flow/oracle/encoder/model/H均0。
任何未来“0风险/更优”只能针对新的完整固定FIT64图及被明确列出的策略类，
不是新的foundation训练、跨任务泛化或生产采用。
