# 固定 Emit 输出、只训练真实 Hepta 后续动力学

本片是一个独立、事先固定的合成因果实验。源码冻结前不生成新 context，不导入科学模块，不运行 forward、梯度、训练或评价。它复用已有完整 weighted-root 目标和真实400坐标 QVI，新增的是冻结边界、78坐标优化、独立静态入口、完整候选选择和失败记录。没有新神经算子、一般连续极限证明或自然媒体效果主张。

## 1. 为什么把 Emit 精确固定

如果对某个固定生成器，每个 context 的每条 refinement 路径净 terminal CE 都不高于自身 Emit，则在这些路径上重新分配概率不能提高该 context 的外部 CE。指数矩是各路径指数矩的非负加权平均，而风险厌恶 CE 对指数矩严格递减。这个命题允许目标知情的逐样本路由作上界，却不把它当作可部署策略。固定生成器的路径支配诊断因而支持先改变后续生成动力学。

设九块原参数为 θ，限定可训练向量为 v=(body[0:68],driver_raw)，共78实数。encoder_w、encoder_b、adapter、body[68:76]、head_w、head_b、actor_w、actor_b 全部保持原始 F64 字。条件目标 map、真实采样的可见创新 kernel 和外部偏好网络参数也固定。

原初态只依赖 encoder、adapter 和 body[68:76]，不依赖自由78坐标。于是对固定输入，实数计算图上有
\[
s_0(v)=s_0(v_0),\qquad o_0(v)=o_0(v_0).
\]
实现逐候选检查同一运行环境中初态400坐标、编码5维和根42个 logits 的 dtype、shape、F64字完全相同。违规修改冻结块在 forward 前拒绝。完整参数身份随任意自由参数改变而改变；driver-only 改变可不改变 body76 子身份。该子身份是域前缀明确的 Python 数组字摘要，不冒充原生 HCSNQ001 编码身份。

## 2. 固定参数不等于停止状态导数

后续真实 QVI 状态随 v 变化。固定 actor、创新 kernel 和偏好网络仍读取新状态，因此输出可变，输入导数不能删除。完整根导数保留 terminal联合评分、actor score与输入链、创新概率与偏好系数的状态链、20条16tick边的全部400坐标 child→parent carry、原初态沉积与 held input/encoder 链，最后才把参数 cotangent 限定到78坐标。

实现直接调用已发布 weighted_control_adjoint.gradients，再抽取78坐标。冻结参数的 cotangent 可以非零，只是不更新它；不能因此删去中间 state cotangent。400是存储宽度，不是400独立自由度；原质量约束、参数盒、边界、CFL和非负检查均不放宽，没有 clip-state 或修补失败轨迹。

## 3. 条件未知目标和两类目标

每个 observed 输入绑定原声明的有限联合目标律 β_x(label,image)。支持复制全部32可见像素，缺失部分来自原固定模板。这是声明的合成条件律，不由该实例真实标签构造，也不声称学到了现实 posterior。终端先联合积分 β_x 与真实 categorical token，图像使用连续 sigmoid 缺失像素；没有新 PNG、音频或视频 codec。

每个 context 有21个可能终止节点。非末层先按带1/16 floor的原三动作 actor 采样；选 A/B 后才调用该动作的可见创新 kernel，再取±创新，用原 bounded driver 推进16tick。kernel 是本 profile 真正采样的随机化，不是未知环境的拟合预测。参数固定而状态输入可变。

训练主目标沿用 weighted implicit 非熵递归、节点动作 CE_eta4 和根 context CE_eta4。外部约束另用实际21路径物理 law 的平坦 root CE：
\[
G(v)=-\tfrac14\log\mathbb E_x\sum_rP_v(r\mid x)
            \exp[-4(T_v(x,r)-\lambda w_r)].
\]
T 已且仅已对 β 与 terminal token 积分。递归 training credit 不充当物理 reach probability；平均 conditional CE 不替代 global root 聚合。

## 4. 费用、静态入口和必要收益

price=0.0005，动态 cap40 不变。初始化1单位；每次被选 refine 为 controller1+kernel1+16tick=18；终止为 controller1+两个输出2=3。动态实际路径为4、22、40单位，末层也保留实际 controller 调用。费用在原 weighted driver 规定时点扣除，不从 CE 外减平均费用。

独立实际执行的 Emit3 入口只做初始化1+融合双输出2，不调用 actor、innovation kernel 或 tick。不能先计算完整树再把它标成3单位。资格比较它与真正 sampled runtime 首步 Emit4 的输出，确认F64字相同和实际调用差异。同一 terminal law下，CE平移性给 Emit3 比 Emit4 恰高 price；这是实数关系，不是完整IEEE证书。

相对于 Emit4，一/二次 refinement 的毛 terminal CE 必须多0.009/0.018才可覆盖额外费用；相对于 Emit3 对应0.0095/0.0185。递归偏好可能要求更多：若当前 refine 两个 child 都立即 Emit、terminal值均为t，且 h(y)=(1+ρ)y+c y³，则忽略共同根初始化后的 refine值为 h^{-1}(t-3λ)-18λ。超过根 Emit 的 T0-3λ 需要
\[
t>3\lambda+h(T_0+15\lambda).
\]
这里只用原正单调 h，不推广到任意随机 continuation。NDU最优排序不自动满足外部净CE非劣，所以部署候选另设外部门槛。

## 5. 事先固定优化和选择

四个独立PCG64流的seed分别20261225030、20261225031、20261225032、20261225033，资格/fit/selection/evaluation样本数2/16/32/64。输入32可见像素=.2+.6 Uniform，缺失坐标严格0。旧digits、517确认样本和自然媒体不进入本片。

fit最多32次完整梯度迭代，不归一化梯度。令g=∇J，依次尝试 α=100·2^{-k}, k=0,…,11，只投影78坐标到[-16,16]。接受需要
\[
J(v+d)\ge J(v)+10^{-4}g^Td,\qquad G(v+d)\ge G(v).
\]
这是固定上升加外部进度过滤，不是一般受约束KKT证明。初始动态policy可能仍不如Emit3。非零乘积/平方下溢或非有限值明确失败；零可表示步与12次搜索耗尽保留原原因，不称全局驻点。成功、拒绝、数值/CFL异常和全部调用前缀均保留；不按结果调步长、费用、floor、目标律或head。

checkpoint为8/16/24/32次接受更新。缺失项记缺失；提前终点仅在完整参数身份不同于已有候选时加入。序号0=Emit3，1=anchor，2–5=四个checkpoint，6=不重复提前终点。

训练封存后才生成selection。动态候选外部CE必须≥Emit3+1e-10，再在始终包含Emit3的可行集合中按最高递归NDU、固定序号选择。margin不是置信区间或浮点证书。selection封存后才生成evaluation；完整报告所有候选和锁定选择，不重选、不续训。selection非劣不意味着evaluation或人口非劣。

## 6. 生成改变与路径law改变分别报告

令 A_v(x,r)=exp[-4(T_v(x,r)-λw_r)]。有限代数给
\[
Z_v-Z_0=\mathbb E_x\sum_rP_0(A_v-A_0)
       +\mathbb E_x\sum_r(P_v-P_0)A_v.
\]
第一项固定anchor路径权重，只度量同路径输出变化；第二项是路径概率变化的贡献。两项在指数矩空间相加，不是可相加的CE增益。该诊断不增加目标知情部署策略。

每个proposal保存78参数字和固定anchor身份、21路径law、J/G/质量及调用。anchor、预定checkpoint、提前终点和全部后续候选保存完整400状态、policy、outputs及terminal/递归值。同一次评估另存checkpoint不是新计算，操作总表用assessment_id区分实际调用。完整树每context有320个forward tick，离线搜索和反向成本不能按一条40-unit轨迹收费。

## 7. 固定头的理想化限制与数值边界

原head_w的理想实数公式为 .4 sin(.37(42i+j))，由和角恒等式是两个外积之和，理想可变logits子空间秩至多2。原encoder线性矩阵的 sin(.17(5i+j)) 也有同类低秩来源。只改动力学不能自动消除固定头的表征限制。

该命题仅针对理想符号式。已保存F64数组不必精确秩2，也没有执行新SVD；不能据此排除1e-10量级的实际微增益。本轮不替换head或encoder。负结果只约束这个生成器和成本合同，不代表一般Hepta框架不可能。

搜索中显式非零乘积守卫只覆盖代码检查的位置，不是完整IEEE梯度误差或区间单调证书。32迭代不等于找到全局最优；上升失败也不证明不存在可行生成改善。条件律是声明对象，有限独立流不是已校准现实分布。

## 8. 来源和资格范围

复用完整根源码与VJP：
[weighted_root_control，c857bd006a0382c6ea1e16f495ad7d8a2733c91a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c857bd006a0382c6ea1e16f495ad7d8a2733c91a/experiments/multimodal_output_portfolio/weighted_root_control_20261225)。

真实状态与偏好连接：
[weighted_hcsn_integration，同一不可变提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c857bd006a0382c6ea1e16f495ad7d8a2733c91a/experiments/multimodal_output_portfolio/weighted_hcsn_integration_20261225)。

已逐SHA恢复13根执行文件和64依赖，并保留原baseline NPZ完整字节；没有重跑上游资格。新增资格仅覆盖四条许可方向、原设计步长2e-5/7e-6、actor-state/kernel-state遗漏负对照、冻结块前置拒绝、实际Emit3入口和搜索接线。静态审读或AST通过不等于数值资格已通过；唯一首次结果单独保存和发布。

入口为 bootstrap.py 的 qualification/train/selection/evaluation 四个显式模式，每阶段create-only输出。后阶段必须核对前阶段完整manifest和匹配source/anchor；不自动读取未来流。原件由outer无条件保存stdout、stderr、超时/异常、完整源码及文件manifest。首次小资格outer120秒；训练是否能在单个600秒资源合同内完成，必须依据首次资格测时和预定最大调用数在启动训练前决定。若不足，先补齐/冻结真正分段状态接口，不能运行后删步数；本版不声称提供已资格的真实训练续跑器。
