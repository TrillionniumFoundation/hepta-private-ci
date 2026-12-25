# 固定网格 cusp 修正的一阶 VJP

本目录目前是 source-only 草稿，未运行本目录数值资格。
环境中断和远端保存不算测试通过；旧资格不能自动转移。

## 受控提取

旧 RenewalTape.vjp 没有注入任意 cohort 伴随量的独立入口。
root 授权提取 density 初始化到返回的 101 行，旧源字节保持不变。
仅 self 改名为 state，两个解析 partials 函数仍从旧模块导入。
verify_extraction.py 对照规范化 AST，并验证原模块 SHA256：
7d0083e0c006f39e07b3de5ffa3cb8ab1389030de51850ccca02d52a999e5c1d。
来源 commit：203ecfe8ef6db7d846639f943c28e548127fd867。
每次 VJP 只重放一次 cohort，不使用 N 次旧 VJP 或伪造 tape。

## 新反向

固定步长 h、不应期 Lh，时点数 N+1：
\[
W_{ji}=h+\beta_jE_{i-L-j},\qquad
J_i=f_{0,i}+\sum_{j<i-L}J_jR_{j+L,i}W_{ji}.
\]
计数 \(M=c^\mathsf TJ\)，内部 \(c_j=h+\beta_jE_{N-j}\)，端点 h/2。
对 \(\ell=u^\mathsf TJ+\eta M\)，初始化
\[
\bar J=u+\eta c,\qquad \bar\beta_j=\eta J_jE_{N-j}\ (0<j<N).
\]
按 i 逆序累加
\[
\bar f_{0,i}=\bar J_i,\quad
\bar R_{j+L,i}\mathrel{+}=\bar J_iW_{ji}J_j,\quad
\bar J_j\mathrel{+}=\bar J_iW_{ji}R_{j+L,i},
\]
\[
\bar\beta_j\mathrel{+}=\bar J_iJ_jR_{j+L,i}E_{i-L-j}.
\]

cohort helper 对两张通量伴随表反传。令 \(\gamma=2\sqrt{2/\pi}\)，则
\[
\bar a_{j-1}\mathrel{+}=\gamma\bar\beta_j/\sigma,\quad
\bar a_j\mathrel{-}=\gamma\bar\beta_j/\sigma,\quad
\bar\sigma\mathrel{-}=\sum_j\beta_j\bar\beta_j/\sigma.
\]
由 \(a_i=\mu-(b_{i+1}-b_i)/h\)，每个 j 给边界
\(\gamma\bar\beta_j[1,-2,1]/(\sigma h)\)。beta 对共同 mu 的直接项抵消；
cohort 的 mu 导数保留。beta=0 时曲率方向导数仍存在；
r>T 时计数直接 beta 链仍可能非零，reset margin 梯度应为零。

## 域、预算与待执行资格

仅严格正权重内部，继承 cohort 质量域拒绝，不对拒绝判定、时间网格、
节点数、cutoff 或不应期求导。旧命名数组预算另加
\(8[2(N+1)^2+20(N+1)]\) bytes，在 parent 求值前检查；
这不是进程 RSS 硬上限。

Torch 返回强度和修正计数，共享小 NumPy tape；保存五个输入 Tensor
检查版本，保留 once_differentiable。仅单路径 CPU float64 一阶，
profile 配置须随 checkpoint 保存。不声明 continuum 梯度界、
新质量证书、GPU、速度优势或生产网络训练。

protocol_v1.json：两条 8 段/128 节点路径、全部 13 坐标、两个目标、
两个固定 FD 步长；其中一条平直且 r>T。另有 16 段/192 节点混合方向、
平移/漂移补偿、预算/版本/固定配置/二阶拒绝和一次固定学习率 SGD。
前向对照共享 cohort 定律，只证明映射一致性。保留所有 stencil 和失败，
不按结果修改门槛。

运行前必须生成并发布 frozen_sources.json，source_sha256 的键相对研究目录，
值为实际字节 SHA256。至少覆盖本目录全部 Python/协议及旧 manual、cusp、
renewal_transport、moving_boundary。缺少清单时不启动；不匹配时拒绝。
冻结后以 Python -B、单线程运行 qualify.py 并传入已发布 source commit。
当前没有本面板通过记录。
