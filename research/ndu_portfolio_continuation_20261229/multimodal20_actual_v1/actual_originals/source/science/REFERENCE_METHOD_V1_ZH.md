# 独立参考、有限解析关系与误差范围

状态：SOURCE_ONLY；没有Decimal/根/fixture/候选实际求值。本稿是参考作者说明，待独立审阅。

## 1. 同一精确目标

所有输入概率、w、η、费用来自封存typed Fraction，不从candidate浮点摘要反推。
三个非平凡偏好常数由固定原字解释：
rho=5764607523034235/288230376151711744，
lambda=5764607523034235/1152921504606846976，
beta=3602879701896397/36028797018963968。
这些是二进制64字的精确值，不是把十进制0.02、0.005、0.1当相同实数。
Delta=1。h(u)=(1+rho)u+lambda logcosh(u)；rho>lambda>=0、beta*9<1。
每个叶Y=sum_m eta_m log(sum_i w_i q_i^m(y_m))，同一w作用于全部已声明模态。

参考读取原case的完整paired索引和条件概率；不会按模态重建乘积law。
所有权重/概率归一和合法性已经由候选前准入及保存输入关系门检查；参考不是通用非法输入解析器。
固定参考最多2模型、4模态、3节点、1内部节点、每内部最多2孩子；P08标签轴256完整保留，但数值只取该情景目标类。
η=0仅跳过其log与乘法；仍输出该模态的skipped_numeric trace并保留完整输入。

## 2. 不同的方差与敏感性表达式

对归一p与子值y，参考用：
mu=sum_i p_i y_i，
V=(1/2)sum_(i,j) p_i p_j (y_i-y_j)^2。
展开平方，sum p=1给V=sum p_i y_i^2-mu^2，故与原moment定义相同。
对固定p、某模型坐标的子导数z：
dmu=sum_i p_i z_i，
dV=sum_(i,j) p_i p_j (y_i-y_j)(z_i-z_j)。
这是上式逐项微分；不复制候选的二阶矩减均值平方或坐标系数代码。
内部target=mu-beta(sqrt(1+V)-1)-fee，
du=(dmu-beta*dV/(2sqrt(1+V)))/(1+rho+lambda*tanh(u))。
叶导数为sum_m eta_m q_i^m/Q_m。费用与law固定，因此没有隐藏的fee或probability导数。
完整节点值与全部模型梯度都返回，最终root与最后节点逐字交叉一致。

## 3. 独立隐式根

参考只用stdlib Decimal，precision110、FloatOperation trap=True。
每个root固定280次二分，不借candidate的区间、Newton步、停止条件或P256整数。
初盒[-9,0]。参考先检查-9(1+rho-lambda)<=target<=0；
由logcosh9<9可知h(-9)<-9(1+rho-lambda)，因此这个较强条件足以保证实数根在盒内。
该门只用于本组固定参考；不声称覆盖全部父核心允许的target。
每步按h(mid)<target选择半盒，返回最终中点；实数理想二分宽度9/2^280。
实际Decimal log/exp/sqrt舍入未证明向外，因此1e-65仅为交叉实现比较容差。
这不替代候选P256的有向运算/ROOT_BITS160数学保证。
每轮先checkpoint；调用次数、已完成节点与部分work通过异常附件保留，异常本身保持原对象/traceback。

## 4. 固定解析锚

P01：Q=1/2、Y=log(1/2)，梯度(3/2,1/2)。
P02：x=w0，乘积(1/4+x/2)(3/4-x/2)=1/4-(x-1/2)^2/4。
Y是其半log，故唯一内点最优x=1/2；Y=log(1/2)，梯度(1,1)。
P03：两个模态相同，Y=log(1/4+x/2)；x=1最优，值log(3/4)、全梯度(1,1/3)。
P04：每个模态每模型预测相同，任何闭面权重的值log(1/2)、全梯度(1,1)。
P07：η=(1,0)，数值退化为P01，但保留第二模态完整输入与轴。
P08：四η各1/4、每目标类q=1/4096；Y=log(1/4096)>-9、唯一梯度1。

令a=(log(3/4)+log(1/4))/2，ell=log3。
P05反向情景两个叶均a，所以V=0。
P06同向情景两个叶为log(3/4)、log(1/4)，均值仍a、V=ell^2/4。
beta>0且h严格递增，故P05根>P06根；资格要求两个保存向外区间严格分离。
两例所有模态预测、η及条件边缘相同，只有paired outcome索引变化；不把该构造解释成自然数据。
模型0导数在全部叶均1，两根导数都1/h'(u)。
模型1：P05每叶为(1/3+3)/2=5/3；
P06均值导数5/3，dV=ell*(1/3-3)/2=-4ell/3，
所以根导数[5/3+2beta*ell/(3sqrt(1+ell^2/4))]/h'(u)。
这是有风险的非平移方向，避免只验证退化平移方向。

P09三个支持的delivered叶都log(3/4)，两单支持fee0、双支持fee1/64。
h严格递增给两个单支持相等且严格优于双支持；比较完整目录及所选first-tie mask1。
解析checker使用已经保存的独立参考根，不再解root。
P10无完成点，L/gap/selected必须保持null，U=0。

解析checker恰34个保存关系，另外4次log、1次sqrt、4次exp用于上述闭式及两根斜率。
这些9个transcendental是独立checker工作，既不叫candidate work，也不计成新增root或参考点。
全函数仍用Decimal110；它不把解析公式的浮点近似冒充外向数值证明。

## 5. 已保存区间的严格有理关系

点梯度是每个坐标区间[glo,ghi]。对顶点方向d=e_i-w，
sup_g d·g=sum_j max(d_j*glo_j,d_j*ghi_j)。
独立checker按这个一般符号式重算max_i，不复制候选对i/j分支的专用实现。
同点value上端加该线性项得tangent upper，再与0取min；lower取同点value下端。
gradient_center与infinity半径也由完整坐标重新计算。
每个支持面L=max历史点L、U=min(0,所有历史点U)，全目录U=max_support U。
所选点必须是实际已完成记录中最大lower且保持既有稳定tie，不用另一个点或支持的梯度。
因此给定父数学前提，所报告gap是同任务完整已声明目录的保守界；P10没有lower时不能生成gap。
两个优化成功病例的解析最优与这些已保存点关系相符；没有宣称共享神经权重训练或自然law已标定。

## 6. 确切固定工作账

逐点参考合计11次：leaf_nodes13、declared leaf_terms29、positive logs28、mixture products52。
内部5节点：mean terms7、ordered variance pairs11；2模型对应directional mean terms14、variance pairs22。
root attempts=roots=5、h evaluations=5*280=1400。
这些计数由输入结构和loops独立推导并逐调用验证，不沿用candidate Work作为oracle计数。
逐点比较18节点值和35节点梯度坐标，共53项诊断；另有34解析/跨案例关系。
参考模块不清零/调用候选库；参考结束后candidate全部7个原始计数必须保持原值。
