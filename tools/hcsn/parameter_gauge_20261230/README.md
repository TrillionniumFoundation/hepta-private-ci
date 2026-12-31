# 固定金融期限的八维参数接口

此目录移除已经证明的一个金融时间单位冗余方向。它复用冻结的 [parameter_flow](../parameter_flow_20261230/README.md) 两层、多步损失及完整金融核，不修改原实现，不重做金融解析导数。新增 Python 实现与检查合计 240 行。

## 坐标、单位与适用范围

原参数顺序为
\[
\theta=(r,\delta,\sigma,\alpha,\mathrm{tax},\ell,m,C,P).
\]
其中 \(m\) 是固定的新发债期限，\(C\) 是总票息，\(P\) 是总本金。对正比例 \(s\)，同一金融时间单位变换为
\[
T_s\theta=(sr,s\delta,\sqrt{s}\sigma,\alpha,\mathrm{tax},
s\ell,m/s,sC,P).
\]
沿已有同一边界分支，在固定资产坐标 \(V\) 上，
\[
(b_*,E,F,G)(T_s\theta,V)=(b_*,E,F,G)(\theta,V).
\]
单单位新发债的价值密度则是 \(d(T_s\theta,V)=s\,d(\theta,V)\)。单债票息 \(c=C/m\) 相应变为 \(s^2c\)；按债龄积分的总债务 \(D=\int_0^m d(\tau)\,d\tau\) 在同时变换积分变量后保持不变。不能把核的第五个输出 debt 直接当作同单位不变量。

这里将同一 Call/F/G 特征族的等价类选一个代表。若任务涉及真实物理日期、固定单位的合同期限、未换单位的 debt 读出或另行计价成本，必须保留或转换这些外部标尺。此接口不允许在原物理单位里任意修改实际合同期限而宣称全部经济含义不变。原 ParameterFlow 的神经时间与金融时间分开，因此原神经步长 dt 保持不变。

固定正的 \(m_{\rm ref}\)，定义时间单位不变坐标
\[
\eta=(rm,\delta m,\sigma\sqrt m,\alpha,\mathrm{tax},\ell m,Cm,P).
\]
其中 \(Cm,P\) 仍有货币量纲，不能将八个分量全部称为无量纲。规范参数由下表恢复：

| 坐标 | 原核参数 |
|---|---|
| \(\eta_0\) | \(r=\eta_0/m_{\rm ref}\) |
| \(\eta_1\) | \(\delta=\eta_1/m_{\rm ref}\) |
| \(\eta_2\) | \(\sigma=\eta_2/\sqrt{m_{\rm ref}}\) |
| \(\eta_3,\eta_4\) | \(\alpha=\eta_3,\ \mathrm{tax}=\eta_4\) |
| \(\eta_5\) | \(\ell=\eta_5/m_{\rm ref}\) |
| 固定配置 | \(m=m_{\rm ref}\) |
| \(\eta_6,\eta_7\) | \(C=\eta_6/m_{\rm ref},\ P=\eta_7\) |

对任意原参数，规范化因子就是 \(s=m/m_{\rm ref}\)。每个正时间单位轨道与 \(m=m_{\rm ref}\) 截面唯一相交，但这个交点不一定落在原受控参数盒内，因此本接口并不覆盖盒内所有原点。

原参数到八坐标的 Jacobian 在去掉 maturity 列后是可逆对角矩阵，故其秩为八。其核正好包含并等于已证时间单位方向
\[
(r,\delta,\sigma/2,0,0,\ell,-m,C,0).
\]
这只消去一个明确的参数表示冗余。它没有证明剩余八个坐标能从任何给定输入、输出、数据量或损失中识别，也没有证明优化条件数或训练速度一定改善。

## 完整损失的 pullback

设原完整反向传播返回规范代表上的九维梯度 \(g_\theta\)。固定 \(m_{\rm ref}\) 的八维梯度为
\[
\nabla_\eta L=
\left(
\frac{g_r}{m_{\rm ref}},\frac{g_\delta}{m_{\rm ref}},
\frac{g_\sigma}{\sqrt{m_{\rm ref}}},
g_\alpha,g_{\rm tax},\frac{g_\ell}{m_{\rm ref}},
\frac{g_C}{m_{\rm ref}},g_P
\right).
\]
这里的原梯度来自全部层、全部步、内生边界、资产反馈和状态携带；没有冻结 \(b_*\)，也没有丢弃跨层或跨步链式项。规范期限是固定配置，所以映射 Jacobian 的 maturity 行为零。

若从八坐标梯度恢复原九参数梯度，原 maturity 列也必须包含
\[
\frac{\partial L}{\partial m}
=r\,g_{\eta_0}+\delta\,g_{\eta_1}
+\frac{\sigma}{2\sqrt m}g_{\eta_2}
+\ell\,g_{\eta_5}+C\,g_{\eta_6}.
\]
验证程序另用这一完整编码 Jacobian 恢复原九维梯度，与原参数上的完整 loss 梯度比较，避免误把“固定规范期限”解释为“原期限导数为零”。

## 准入与使用

FixedMaturity.from_theta 同时检查原端和规范端；to_theta 检查规范端。两端均通过旧核参数盒及 ParameterFlow 既有的严格停止充分余量
\[
P-\alpha b_*>0,\qquad C-(r+\ell)\alpha b_*>0
\]
的数值准入，不做裁剪、不扩域。坐标在浮点转换前显式拒绝复数；期限参考值必须是有限实数数值标量，并处于旧 maturity 区间内。复数、字符串和布尔期限统一以 ValueError 拒绝。预检复用旧实现的 continuation 探针；真正的多步 forward 继续对每一步实际资产坐标、状态与通道执行原准入，探针不替代实际路径检查。

~~~python
from gauge import GaugeFlow

adapter = GaugeFlow(m_ref=0.8)
eta = adapter.chart.from_theta(raw_theta)  # raw_theta: [2,9]
canonical = adapter.chart.to_theta(eta)
result = adapter.loss(eta, inputs, target, gradient=True)
gradient_8 = result["gradient"]            # [2,8]
gradient_9 = result["canonical_theta_gradient"]
~~~

已有 flow 实例可通过 GaugeFlow(m_ref, flow=existing_flow) 传入，以保持相同的固定资产参考、初态、神经步长和耦合。金融参考尺度不能随着当前可训练边界重新绑定。

## 小规模验证

从仓库根目录运行：

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B tools/hcsn/parameter_gauge_20261230/verify.py
~~~

需要已有 NumPy/SciPy、原金融 kernel.py 和冻结 parameter_flow/model.py。没有 PyTorch、GPU 或外部数据依赖；运行结束原子写入本目录 results.json。

验证复用原八步输入与两层参数扰动，原金融期限分别为 0.98 和 1.03，统一选择 \(m_{\rm ref}=0.8\)。检查包括完整预测/状态等价、边界与 E/F/G 不变、debt 单位变换、每层八坐标的两种步长中央差分、原九维梯度恢复、规范化幂等，以及原端/规范端越域、停止不准入、非有限输入、实际 NumPy 复数组、复数期限和非数值期限拒绝。

结果记录全部数值、环境与新旧源码 SHA-256；不重跑原 parameter_flow 的 12 项检查，不新增语义学习或性能优越性声明。该接口仍继承原冻结步模型的范围：它不是完整运动金融自由边界 PDE，也没有使默认区域的风险扩展成为全域 C1。

## 执行环境中断后的恢复

发布的 gauge.py 与 verify.py 从已保留的工具调用内容恢复，并逐字节匹配中断前已验证源码的 SHA-256。旧本地 results.json 的完整字节未能从离线执行环境读回，因此此处 results.json 是 h/rog 上 /usr/bin/python3 的一次新资格运行，不是旧结果的重建或转存。

REMOTE_REQUALIFICATION.json 记录这次远端运行的时间、源码身份、冻结依赖及结果文件 SHA-256。恢复过程只从既有 cloud_crosscheck.py 的 FILES 字典使用 ast.literal_eval 取出两个冻结依赖，没有执行那个整包脚本，也没有改动原 parameter_flow 或金融核。
