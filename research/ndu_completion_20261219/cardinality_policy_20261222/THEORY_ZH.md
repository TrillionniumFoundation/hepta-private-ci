# 完成期限内的可微集合动作

状态：候选理论与实现，尚未运行本目录资格或模型。此层接入原NDU的动作核，不重新定义目标。

## 1. 依据与目标

ICML 2026的《Learning Unmasking Policies for Diffusion Language Models》训练独立的解掩码策略，把底层模型作为环境。已读取的作者稿第3节使用Bernoulli动作，并说明全零动作的兜底仅用于推理。这里采用标准条件概率，构造训练和执行一致的完成约束；不宣称条件Bernoulli是新发明，也不移用论文的乘性正确率奖励或性能结果。
出版记录：https://proceedings.mlr.press/v306/jazbec26a.html
实际读取的作者稿：https://arxiv.org/html/2512.09106v2

以下为本项目独立推导。

## 2. 合法动作与归一化

状态内有m个尚未完成的位置，actor输出有限logits l_i，p_i=sigmoid(l_i)∈(0,1)。事前规定本步最少完成k∈{1,…,m}个位置。对A_k={a∈{0,1}^m:|a|≥k}直接定义
\[
 \pi(a\mid s,k)=\mathbf1_{A_k}(a)
 \frac{\prod_i p_i^{a_i}(1-p_i)^{1-a_i}}{Z_k(p)},\quad
 Z_k=P_p\{\textstyle\sum_i A_i\ge k\}.
\tag{C1}
\]
同一函数用于训练、采样、likelihood。这与独立采样后把空集改成argmax的推前分布通常不同；替换策略要升级profile，不能沿用旧likelihood。基数条件并不涵盖任意内容、时序或跨模态语义约束。

## 3. 无重试的有界采样

令T_i(h)=P(位置i到m−1至少成功h次)，h≤0时为1，h>m−i时为0。终端T_m(0)=1、T_m(h>0)=0，倒推
\[
 T_i(h)=(1-p_i)T_{i+1}(h)+p_iT_{i+1}(h-1).
\tag{C2}
\]
从h=k开始，按
\[
 P(A_i=1\mid A_{<i},A\in A_k)
 =p_iT_{i+1}(h-1)/T_i(h)
\tag{C3}
\]
选择；成功后h←max(0,h−1)。h等于剩余位置数时后续全选。合法前缀的分母为正，条件概率链相乘正好等于(C1)。算法无重试，处理m个位置；预计算至多mk个格点，存储(m+1)(k+1)个标量。

候选用log-sigmoid/logaddexp，数学不可能的−∞+−∞分支直接设为常量，避免未定义梯度。证明使用实数与理想随机原语。实际外部uniform表需独立均匀；形状检查不证明该条件。非确定浮点分支若丢失0或1侧支持则明确失败，不补floor。有限PRNG和浮点误差不被称为原实数law逐位无偏。

## 4. 正确的actor梯度

\[
 \log\pi(a)=\sum_i[a_i\log p_i+(1-a_i)\log(1-p_i)]-\log Z_k.
\tag{C4}
\]
令S_{-i}为其它位置独立Bernoulli之和，则
\[
 \partial_{l_i}\log Z_k=
 \frac{p_i(1-p_i)P(S_{-i}=k-1)}{Z_k},\qquad
 \partial_{l_i}\log\pi=a_i-p_i-\partial_{l_i}\log Z_k.
\tag{C5}
\]
证明：将Z_k按A_i=1/0分解，两项对p_i的导数差恰为P(S_{-i}=k−1)，再乘p_i(1−p_i)。概率总和为1，因此期望score为0。

k=1时score为a_i−p_i/Z_1。k=m时唯一动作全1，log概率与全部actor score均为0；若漏掉归一化项，强制最后一步反而产生非零训练梯度。候选保持归一化计算图；live encoder/confidence输入不能被额外detach。底层生成器的token law、可微状态、费用及递归NDU仍须保留其原链式项，不能把greedy argmax当普通可微映射。

## 5. 与剩余模型调用预算连接

r表示已获得资源准入的剩余完整backbone调用数。m=0时进入已经预留费用的decoder/提交；m>0,r=0时不可行。r>1用k=1；r=1用k=m。将选中位置不可逆完成，并更新(m,r)为(m−|a|,r−1)。

归纳可知：若未提前完成，最后一次必完成全部剩余位置，所以至多r次调用完成掩码。没有额外强制每步完成m/r，不假设剩余mask减少就使整canvas模型计算减少。最后一步确定策略仍是同一个(C1)的合法域特例，训练和推理一致。

这保证位置完成，不保证答案正确、codec成功或真实wall截止。remasking、追加位置或改变输出形状破坏此rank论证，须新合同。必须预留全部backbone、策略DP、encoder、校验、codec、提交及取消费用；没有可信wall上界时须接入timeout/settlement，有限调用次数不能替代它。

## 6. 预声明资格

m=1…6；三种固定p profile：全1/4、全1/2、循环(1/4,1/2,3/4)；全部k。共63配置、963合法mask；小m可能有重复profile，数量不是独立样本数。独立Fraction完整枚举不调用候选DP；比较归一化、每mask概率、每坐标score、期望score及固定非线性终端reward梯度。再检查确定最后一步、非法输入、uniform边界、每条实际采样路径与r递减。无模型训练或权重下载，实际结果另存。

API为prepare、sample、log_probability及remaining_minimum。纯CPU核不产生执行授权。后续真实Omni策略实验必须另行固定；本工作不改变当前32/8/8/32基线。HIA实现须保留归一化、浮点顺序与失败语义，并实测完整控制成本。

