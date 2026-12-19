# 原输入的语义结构基线：预先冻结协议

方法与源码先提交冻结，经协调后才读取数据执行。无需GPU，不训练、不改变旧gate、
不重选神经模型。本诊断检查原始合成观测是否含可恢复信息，防止把神经失败直接当作任务不可解。

## 固定数据与结构知识

仅用intervention replay1的原始IID/OOD输入和目标，各512请求，
IID seed910611，OOD seed910612，所有方法共享请求顺序。
result SHA256为7943a92e405e43d8d62f0c6489a36e09fda1b1c739cb7406ef544b4d8f894a8a；
manifest为b267b3186bff6b03ca01eda00784e3c6b864eb429f27e852c348885156764bde；
request_tables.npz为3061deb4d94baa68e91593e06c71e65b1e068fe7dcb03186ec49b94fbe3e958e。

解析字典有64个(a,b,c)组合，三个因素各取0..3。text为4个8类one-hot token，
audio/image/video按冻结公式构造。每模态独立sigma~Uniform(.03,.45)，
加逐坐标独立Gaussian噪声，再以15%概率把整个模态置零。
方法知道这个合成数据生成模型。

两种支持集同时固定，两个split使用同一先验：
support60排除a=b=3，各候选均匀，真OOD不在支持集内；
support64包含全部解析组合，各候选均匀。这是结构参照，不是学得OOD泛化。
不利用OOD split标签改成只有4个候选的先验。目标只用于评价；
策略函数只接收inputs、字典、支持集和固定积分规则。

## 方法

Text nearest-codeword：每候选读取其4个token索引处的输入并求和，取最大值。
codeword平方范数均为4，所以与Euclidean最近模板相同，
也与所声明单模态Gaussian尺度混合likelihood的MAP次序相同。
全零text时分数完全相同，固定选择支持集中最小ID，不用其它模态打破平局。

All-modality known-noise posterior：全零模态按missing atom处理，各候选likelihood均为.15。
其余模态计算RSS=||x-template||²，并使用
L=.85*(2*pi)^(-D/2)/(b-a) *
integral[a,b] sigma^(-D) exp(-RSS/(2*sigma²)) dsigma，
a=.03、b=.45。四模态log likelihood相加，再与固定均匀先验合并。

Gauss-Legendre阶数固定64、128、256，稳定logsumexp计算。
Q256预定为主结果；Q64/Q128仅数值收敛诊断，绝不按正确率选择阶数。
保留每阶各模态raw log likelihood、联合log likelihood、posterior、MAP及log evidence。
报告64→256、128→256的log likelihood差、posterior L1差、MAP变化和逐请求数组。
最高阶仍只是近似，不是误差上界证书。

RSS>0时，sigma积分等于
0.5*(RSS/2)^((1-D)/2) *
integral[RSS/(2b²),RSS/(2a²)] u^((D-3)/2) exp(-u) du。
这是换元恒等式；本实现只用固定求积，不把Gamma库当精确oracle。

观测已量化为float32。这里在这些数值处评价连续噪声密度，没有对float32量化cell积分。
因此known-noise指连续生成律，不是精确离散观测Bayes证书。
全0按missing处理是连续混合模型的规定，不把忽略量化cell概率包装成严格实数定理。

## 输出、评价与配对

每个MAP因素生成同一套四模态模板。text预激活固定log(.9*onehot+.1/8)，
其它模态输出该模板。smoothing不调参，因此全因素正确时text proxy loss仍不为0。
共享因素的agreement接近/等于1是构造事实，必须与joint correctness分开，
不能称为学得跨模态一致性。

4项主方法：text_support60、text_support64、posterior_support60、
posterior_support64，后两项固定Q256。每请求保存完整四输出、四loss、原U、
按64模板重解码的4因素、各模态correct、all4correct、all4agree和missingness。
原U=.55mean(exp(-loss))+.45prod(exp(-loss))。

预定配对：posterior60−text60、posterior64−text64、text64−text60、
posterior64−posterior60。保存逐请求效用、正确率、agreement差及四格配对计数。
另与旧intervention的12冻结模型各自training arm下的STOP质量配对，
不事后选最好路径，不执行新神经网络，不宣称硬件/计算预算公平竞争。

按missing模态数0..4及text是否missing作描述性分组，不在组内调方法。
复制到12个神经对照上的同一512请求不能算12倍独立样本。
support64使用特权解析字典；support60不能给真OOD因素非零概率。

## 计算账本、复核与边界

无torch.nn.Linear调用，因此neural Linear MAC=0；仍有字典搜索、RSS、求积、
exp/log、posterior归一化、输出复制和评价，绝不称免费控制器。

按实际missingness分支记源级数组element operations：
RSS逐坐标减/乘/归约、text索引与加和、求积乘/减/exp/log/比较、
posterior比较/exp/归约/除法等。这不是硬件指令计数。
leggauss含NumPy内部特征值/多项式稠密代数，单列库调用、阶数、存储及CPU/wall time，
不伪报0操作。语义、proxy评价及序列化另记时间和规模。

保存输入、字典、各阶积分规则、RSS、全部raw scores/posteriors/actions/outputs、
配对差、源码/协议/原数据SHA、process CPU time、wall time、OS peak RSS、
最大显式临时数组字节数及完整manifest。不得省略负结果。
source合作wall-time上限120秒，检查点位于模态、batch、阶数、评价阶段之间。

若结构基线高于旧神经joint correctness，只说明保留输入在已知字典和噪声结构下
有可用信息；不证明冻结encoder保留了它，不保证线性decoder可读出，
也不证明自然多模态任务可用同样64模板解决。
