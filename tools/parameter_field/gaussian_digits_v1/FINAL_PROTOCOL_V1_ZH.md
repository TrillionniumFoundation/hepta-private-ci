# Digits Gaussian输入场最终协议 V1

本协议在train/validation标签选择和全部模型fit之前冻结。机器可读原件为DIGITS_PROTOCOL_FINAL_V1.json；原草稿保留，不再作为执行配置。此前仅完成标签盲split，1797图像无重复，train/validation/test=1000/300/497，test标签解析与性能评价均0。

## 数值与模型定义

固定private-ci@469485c3f54dca0588107ddccf00bd956819f2f1的gaussian_decoupling_field.py，SHA256 a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad。使用NumPy binary64/logsumexp数值profile；模型来自GaussianField，语义读出调用fit_readout。理论源的通用FBSDE结果与本分类实验的指标分别判定。

x/16，PCA32/full-SVD/whiten=false，只fit train；固定显式应用公式((x/16)-mean)@components.T。不合并train+validation重新拟合。

中心只取train row-id，按固定domain与源身份的SHA256排序，前64/128/256构成嵌套集合。d_med严格定义为最大256个train中心之间非零**欧氏距离**的中位数。

**采用variance倍率，而非草稿的标准差倍率。** 初始目标方差w0=a*d_med²，a∈{0.25,0.5,1,2}；horizon=1，ell2=w0/2，sigma=sqrt(w0/2)，nu=sigma²，故control lambda=1。masses=ones，初始readout=zeros(K,10)，t_eval=0。实际F64 width0=ell2+sigma²另记，所有RBF基线使用这个实际值以避免一ulp口径漂移。此更正在任何选型/评分前完成。

shared-field ridge λ∈{1e−8,1e−6,1e−4,1e−2}，总48候选。目标为half mean vector squared error + λ/2 readout范数平方，10维one-hot训练标签。V1逐候选调用一次现有fit_readout，不缓存/复用不同λ的SVD。

## 基线与选择

同PCA32下，linear-ridge的6个λ为1e−8/1e−6/1e−4/1e−2/1/100，截距不惩罚；RBF-SVC的C为0.1/1/10/100、gamma=1/(2*actual width0)，共16候选，probability=false、OVR/break_ties=true；未归一RBF-direct-ridge与共享场相同48网格。无KNN追加。共118逻辑fit：102个直接readout SVD、16个SVC fit，另1次PCA SVD；实际计数仍须逐次登记。

每方法以validation正确数最大选择。field/RBF并列取少中心、强正则、宽核；linear取强正则；SVC取小C、小gamma。所有分类由10个原score的argmax产生，严格tie取最小类index。最强baseline以validation正确数选，跨方法tie固定优先SVC、未归一RBF、linear。

每个已经选出的模型再用validation-only T∈{0.05,0.1,0.2,0.5,1,2,5}选择softmax NLL最小温度，tie取abs(log T)最小，再较大T。共28温度评分，不是28次参数fit。**Y是原semantic score；softmax/temperature是decoder，不声称概率向量仍解同一个BSDE。**

## 数据与test封存

dataset原字节SHA、split完整SHA和全部row-id已固定。train_validate加载器只解析1300个train/validation标签；test497行的标签不解析。各候选validation表、PCA、中心、最终field和baseline、温度、source/protocol/input SHA写完后，根代理先提交冻结，再调用evaluate_test。

evaluate_test必须传expected candidate-manifest SHA和protocol SHA，核对源/输入/所有工件后创建不可覆盖的TEST_STARTED标记。每run最多一次test评价。结果保留全部预测、错误、NLL/Brier、混淆矩阵和paired比较。失败不删行，不因test表现调参或换split。

主指标为test accuracy；次指标为冻结decoder的NLL/Brier。候选相对validation最强baseline的paired bootstrap预定5000次、PCG64 seed2027010107、percentile95%、linear quantile。区间是近似描述，2百分点非劣性门以lower bound>=−0.02计算；不自动声明普遍优越或稳定加速。

## 资源与成本

本地fallback，GPU/模型下载/云科学提交均0。目标环境Python3.12.16、NumPy2.3.5、SciPy1.17.0、sklearn1.8.0。BLAS/OMP单线程，导入前设置并运行时读回。建议wall240s、CPU180s、峰值1GiB；实际强制方式和观察值单列，不能把请求限额写成实测。

每fit与validation、校准、PCA、序列化、test预测/评分、bootstrap分别记录wall/process CPU。外层全程包含内层，不能相加。未知provider费用与物理网络字节留null。当前runner源尚在编写，只有最终源freeze完成后才允许train_validate；本协议不声称已运行任何模型。

另：原HeptaRuntime只读unknown job及owner stopped保持原身份，无重dispatch或配置变更。C4新12000 episode与真实研究store采用的既有成功不受本协议影响。
