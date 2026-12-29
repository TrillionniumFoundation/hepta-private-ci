# COPY 与固定 final100 视频预测的后处理混合门

状态：SOURCE_ONLY。没有新增 forward、训练、数值诊断、NDU 根、H 或普通 ref 写入。所有新预测、A/B 和 gamma 仍未知。本文和新源码不改原 selected_step=0、learned_path_qualified=false 与 COPY 选择。

## 1. 固定对象与二次式

在同一个 RGB 视频任务的同一组窗口/未来帧/通道/像素坐标上，令 a 为最后一张已观察帧重复四次，b 为原 final-step100 模型的完整、已 clamp 的自由 rollout，t 为监督真值。固定非负权重 w_j，总和为1，定义 <u,v>_w=sum w_j u_j v_j。

本诊断只采用 gamma in [0,1]，且 p_gamma=a+gamma(b-a) 是 rollout 结束后的输出混合。gamma 不进入原模型状态，不缩放原模型内部残差，不改变 HCSN 对已生成帧的反馈。否则 b 本身依赖 gamma，以下二次式就不再是该新模型的精确公式。由于 a,b in [0,1]，该凸混合也在像素域内，无需额外 clamp。

设 d=b-a，e=a-t，则
L(gamma)=||e+gamma d||_w^2=L0+2 B gamma+A gamma^2，
其中 L0=||e||_w^2，A=||d||_w^2>=0，B=<e,d>_w。
这是真实像素误差的恒等式，不是可由模型自行抬高的质量预测曲线。

A=0 时，d 在所有正权重坐标上为0，因此 B=0，L恒定。本实验所有像素权重均正，故 b=a。固定破同值规则选 gamma=0，以保留无需激活模型的 COPY 分支。

A>0 时，L'=2(B+A gamma)，L''=2A>0，约束最小点为
gamma*=clip(-B/A,0,1)。
等价分支为：B>=0选0；B<=-A选1；-A<B<0选-B/A。先比较端点，再只在内部作除法，可避免无意义的大比值。

若 L(1)>L0 而 B<0，则 A+2B>0 与 B<0 合起来给 -A/2<B<0。此时 gamma*在(0,1/2)，且 L0-L(gamma*)=B^2/A>0；任何0<gamma<-2B/A都有严格改进。因此完整残差预测较差，不排除沿该方向的小步混合更好。但 L(1)>L0 本身不能证明 B<0。

L0与L(1)只给出 A+2B，无法识别A或B。例如单坐标 t=1/2,a=3/5：b=7/10和b=3/10均有 L0=1/100、L(1)=4/100；前者A=B=1/100，最优gamma=0；后者A=9/100、B=-3/100，最优gamma=1/3，误差为0。这是解析反例，没有执行数值试验。

## 2. 原评分权重与 train-only 选择

原 video_metrics.metrics 先把float32预测和目标转换成float64，先对每个窗口的4未来帧、3通道、32x32位置平均平方误差，再等权平均窗口。每capture有17个重叠窗口，train四capture/68窗口，validation两capture/34窗口。因此本任务同时也等价于等权平均capture的MSE；不能改成按唯一物理帧去重，或按motion、horizon、capture选择重加权。

每臂只用train聚合A/B拟合一个共享gamma。两个train policy均先完整写盘，才解压validation.rgb8；validation只用该固定gamma评价。测试像素不解压、不建立tensor，也不加载旧test_outputs.pt。整个ZIP的SHA校验会读其压缩字节，manifest中也含test元数据；“test不加载”在这里准确指不读取/解压test.rgb8、不构建或评分test像素，不声称ZIP完全不含test字节。

已公开/已观察的validation不是新holdout。两个arm均预声明，不按validation挑选赢家或回调gamma。train最小化只保证该固定train经验MSE的最优性；没有验证集改善保证，也没有独立总体泛化结论。窗口重叠，不将68或34窗口当成独立样本数。

实际程序的统计归约和gamma为binary64。二次式和直接像素MSE的一致性门固定为绝对1e-12，负改善完整保留；这个门不构成精确机器最优性证书。gamma为0或1时直接返回对应端点tensor，保留原端点数值，内部gamma才执行混合算式。

## 3. gamma>0 的费用是完整激活费

获得任何正gamma的b都必须执行完整 context encoder、四个decoder和三次未来状态推进。原HCSN每窗口3342336 dense MAC，原MLP每窗口344848，gamma不会将这些费用乘小。gamma=0的部署COPY可以在模型激活前返回；公开输入验证、读取、输出/编码仍有费用。

本诊断为了估计A/B，即便最后gamma=0，也实际计算b，必须保留全部诊断计算账。诊断离线账与将来已冻结policy的在线激活账分开；两者都不能因最终COPY而删掉已经发生的工作。

统一效用中若 gamma=0 的完整费用为c0、正gamma的完整费用为c1，费用是分支常数，不是gamma*c1。真实硬件/时间到效用单位的换算当前未绑定，所以c0,c1、时钟与NDU参数均留null；不会编一个低费用宣布赢。

## 4. 逐capture三元组与单日期固定经验law

对每个预声明capture e，保存其17窗口平均三元组(L0_e,A_e,B_e)，定义
Y_e(gamma)=-L0_e-2B_e gamma-A_e gamma^2。
在gamma in[0,1]和原[0,1]像素域下，Y_e in[-1,0]，且每个分量对gamma凹。

固定正概率p、同一日期长度h>0、固定beta>=0，令
m=p·Y，v=Var_p(Y)，s=sqrt(1+v/h)，
F_h(Y)=m-h beta(s-1)。
若P=diag(p)-pp^T，则
D_Y F_h=p-beta P Y/s，
D^2_Y F_h=-beta P/s+beta(PY)(PY)^T/(h s^3)。
由 (u^T P Y)^2<= (u^T P u)(Y^T P Y) 得
u^T D^2_Y F_h u <= -beta(u^T P u)/s^3 <=0，
故F_h凹。

每个边际为p_e[1-beta(Y_e-m)/s]。在整个[-1,0]^n域，0<=beta<1是全域严格正边际的简单充分条件；beta=0也包括在内。只在某个候选点边际为正，不能推出沿整个gamma区间的凹合成；因此未来接入必须固定全域门。

由分量凹的Y(gamma)、坐标单调且凹的F_h，有 F_h(Y(gamma)) 对gamma凹。固定rho>lambda>=0，
H_h(V)=(1+h rho)V+h lambda logcosh(V)
满足H'>0和H''>=0，故其逆递增且凹。正gamma分支上
V_gamma=H_h^{-1}(F_h(Y(gamma))-c1)
也是凹的。0处费用切换到c0时存在激活跳跃，不能把正gamma分支的凹性推广为整个含COPY问题的全局凹性。

该经验law的atom是capture平均损失；它是本诊断明确声明的实验层目标。对capture平均后施加非线性风险，与对所有窗口逐个施加风险不是同一目标。它也不识别真实单请求、给定公开历史的非退化hidden law。若公开历史已经识别capture/窗口，不能把跨不同公开历史的这个总体law无声明地当成其条件law。

train的p固定为4个1/4，validation的p为2个1/2。两law各自明确保存；validation law只作描述性评价，不参与train gamma拟合。

## 5. MSE-optimal 不等于 NDU-optimal

正gamma固定费分支上，最大化NDU等价于最大化F_h(Y(gamma))，不是一般等价于最小化聚合MSE。其导数为
dF/dgamma=sum_e p_e[1-beta(Y_e-m)/s](-2B_e-2A_e gamma)。
这些风险边际随gamma变化。仅beta=0（或另有足以使风险项不改变最优点的已证明特例）时，聚合MSE的gamma*才直接适用该经验law的NDU目标。

本次执行菜单只拟合MSE gamma；没有新增NDU评价、求根、风险gamma优化或训练。ndu_interface只输出有固定law/多项式系数的输入契约，NDU_optimal_gamma为null。

同一个H、同一个h/rho/lambda/beta、同一law和费用位置下，
V_gamma>V_COPY 当且仅当
F_h(Y(gamma))-F_h(Y(0)) > c1-c0。
若c0,c1是单位时间费率，实际RHS费用为h*c，则右边必须是h(c1-c0)。不同动作若用不同clock或不同H，这个直接相消阈值不成立，应比较各自完整backup。

在费用单位缺失时，只能报告symbolic delta-cost阈值表达式，或未来预固定参数后输出阈值曲线。MSE改善不能直接称NDU净改善。固定输出/无新信息的等待也不能通过向0折现负效用制造“质量收益”；物理deadline、输入/encoder和输出成本须另有真实绑定。

## 6. 同模态Gram/simplex推广

对同一视频坐标上的固定预测b_1,...,b_k，令d_i=b_i-a；取w_i>=0且sum w_i<=1，余下权重给COPY，则
L(w)=L0+2B^T w+w^T G w，
B_i=<a-t,d_i>，G_ij=<d_i,d_j>。
G为半正定Gram矩阵，故无激活费时是凸二次规划；固定破同值规则仍须保留COPY。各capture各有其B_e/G_e，单调凹NDU风险在相同域/同law下可再合成凹质量目标。

只要w_i>0就要承担对应模型的完整激活成本。不同active set的费用不同，须分开比较，不把成本写成sum w_i c_i来伪造省算。若可真实共享encoder，只能按明确实现的共享调用重算成本，不能从数学混合自动扣除重复计算。

此推广不加入本轮执行菜单。尤其不能把文本token、图像像素、波形采样和视频像素直接拼接相加成同一个Gram目标；跨模态必须先固定任务效用、各自评价与成本单位，并尊重公开条件信息结构。

## 7. 依据与保持的原结果

原source blob 43371c72cff5b8c2c6a8f16429c1b281ca2589ee；原owner dd1a08d18e4d9ce4852777ea5551d622aa41d6d8。
原AGG正文164944 B / 9f017a520ac1b78857dc5560e4ce98c51ff8629062ded2bb5dbd8d7fbabd7236，由已发布wrapper blob 174d81f971bfc78fd5ab19b8f2909c18f1fa1367恢复。
原OUTER正文74233 B / 3436081678bb7f3431c13f915f033e3ccdc6879c58b1b1b1c2555ac7738e9f1e，wrapper blob 0c764af27b3a2a32104609bde48b05999a3617a6；完整身份亦见SOURCE_PROVENANCE.json。

已观察validation COPY MSE为0.0003829452809911789，final100 HCSN为0.0005939383753381954，final100 MLP为0.0005136159452894396。两臂原selected_step均为0，原learned_path_qualified=false；这些结果保持。原training-mean validation基线0.037471810373842035也保存在原AGG，未被新菜单删除。

源码显示final.pt在load_state_dict(best_state)前保存；reload_reference和test_outputs在选回best_state后生成。前者只有train8的selected预测，后者只有test8的selected预测，均不是final100全train/validation像素。因此不能由现有MSE或这些selected像素声称零forward可算A/B。

本理论的纯符号NDU合成/费用阈值经runtime_hia窄核未见确定缺口；其范围为固定[0,1]gamma、同law/clock/driver及全域边际门，没有执行数据分析。
