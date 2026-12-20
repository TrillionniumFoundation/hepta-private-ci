# 共享神经参数到递归 NDU 的梯度桥

本模块把已有有限 DAG 的 NDU adjoint 接到同一组共享参数。输入是神经计算图产生的终端效用向量和逐分支未归一化权重，输出是根效用及对这两类输入的导数。encoder、状态转移、decoder 与 policy 对这些输入的依赖都由同一参数 Jacobian 或 autodiff VJP 累加。

原依赖 recursive_ndu_adjoint.py 保持 8999 字节和 SHA256 25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71 不变。本桥沿用其内部即时奖励为零的模型、[0,1] 效用域、固定 profile 和有限可观察 DAG；一般 running reward 不能未经证明就搬到终端。

## 共享梯度

对一个节点，p_i=w_i/Z，Z=Σw，m=Σp_i y_i，s²=Σp_i(y_i-m)²，U=F_h^{-1}(m−αs²)，D=1+hβ+3hηU²。令 A_i=(y_i−m)−α[(y_i−m)²−s²]，则 ∂U/∂w_i=A_i/(ZD)，∂U/∂y_i=p_i[1−2α(y_i−m)]/D。

根 adjoint 从1开始，沿所有父路径累加。共享参数导数为 Σ_terminal (∂J/∂g)∇θg + Σ_edge (∂J/∂w)∇θw。每个 Jacobian 的列必须指向同一 θ；各节点独立调整 head 会变成另一控制类。

若 q=ε+(1−kε)softmax(logits)，应把 q 当实际输入权重，再通过真实 floor-mixture 计算图回传。q 本身不是普通 softmax，二者 Jacobian 不同。零权重分支的 child adjoint 可以为零，但对权重的一侧导数一般不为零。

## 数值和执行合同

evaluate_outputs 使用已审 binary64 参考。contract_shared_parameters 的小型稠密点积拒绝非有限输入、中间乘积溢出或求和溢出，不声称支持任意范围的缩放点积。make_torch_objective 是可选一阶 autograd Function：两输入仍须连接到同一原始神经图；数值 forward 在 CPU binary64 上计算，VJP 转回原 dtype/device。超出目标 dtype 有限范围的 VJP 或缩放后溢出会明确拒绝。普通舍入及下溢不具有本包未提供的严格实数误差包围。

本两输入桥不包含学习中的 α、β、η、dt 或内部 reward 的导数。若这些量依赖 θ，需要额外输入/VJP。动态拓扑、离散采样、argmax、量化和高阶导数也不属于固定图一阶接口。大规模生成仍需采样/critic 近似与偏差分析，不能默认枚举全部序列。

## 功能核验范围

固定菜单包含三组24参数合成数值网络，分别有 encoder、共享状态转移、四个 decoder 行和共享 policy。对72个参数方向做独立中心差分，检查各参数块非零梯度和一个很小的梯度步。四个标量输入是合成通道，不是原始文字、声音、图片或视频；这些检查不产生模型质量或全模态训练完成结论。

另有 floor-mixture 错误链对照、共享 DAG、零权重、值域/形状和溢出拒绝。两项可选 Torch 检查仅在实际安装并运行时计入；当前环境无 Torch，因此明确记录 skipped。RESULT 分开统计通过、失败和跳过，并保留梯度误差。原827123参数 checkpoint 和 GPU 作业未被替换。
