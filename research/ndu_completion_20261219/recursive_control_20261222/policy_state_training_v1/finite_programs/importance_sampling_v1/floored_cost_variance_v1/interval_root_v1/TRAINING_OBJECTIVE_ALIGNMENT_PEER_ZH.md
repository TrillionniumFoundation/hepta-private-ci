# 训练准则文稿独立窄审

全文对象：commit 24eb85663d680058eb8383c9b6e6e0c555f5f456，TRAINING_OBJECTIVE_ALIGNMENT_ZH.md，7030 B / SHA256 5ebcccce74a88cd88c6c7bfebf6a082846e5af7b4f042d8aeae45acb6c3a15bb；实际 blob f2e72a9f501bdd9a576730d5182ec149fb127c5f。

已完整读取。式(1)的条件平滑下降界、相应最优固定步长 Mgrad/(L S)、式(2)每预期成本的 Mgrad²/(2 L C S)、式(3)固定 iid batch 的分母 C[S+(n−1)Mgrad]均成立。文稿已正确限定本次抽样前确定步长、完整可达更新区间、有限二阶矩、当前完整目标的无偏梯度，并明确非墙钟最优/非全训练轨迹最优。原两分布的1/(200L)与1/(203L)及给出的二次目标解析实现相接。没有新数值入口执行。

Root 消息中补充的正偏移投影变换也成立：t_i=c_i q_i/C，H=sum(t_i/c_i)，q_i=t_i/(c_i H)，C=1/H；于是 C(S+D)=sum(A_i c_i/t_i)+D/H。可行域为 sum(t)=1 且 t_i≥l_i c_i H 的凸多面体；正费用保证 H>0，原 q 顶点的 projective 图像给其凸包。D≥0 的 Hessian 为半正定；A=0 可失去严格凸性，不能仅由本式声称唯一解。用有限顶点精确线性最小化取得的 FW gap 是这个凸变换问题的合法上界。此处只核消息中的数学公式，未读取或审阅尚未交付的 FW 实现。
