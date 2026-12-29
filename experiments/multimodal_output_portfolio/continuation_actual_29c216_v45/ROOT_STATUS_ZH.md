# NDU 多模态输出组合：V45 证明与实际执行

本批继续推进 encoder 初值、Hepta 动力学、递归 NDU、输出概率律和动态计算分配。main 已重新观测为 a09f6a410113eea200c5d4651d1c61d8dc7e0fea；本研究分支的前一已发布提交是 a827a0a2d759e9a01cd4eec607e5e5f913413e0f。原件保存来源时间戳，不用客户端日期重标实际执行时间。

## 1. 本批完成与正在执行的工作

| 工作 | 实际结果 |
|---|---|
| HIA C3 producer | 1a2be0ab2a9-49c7-bc42，succeeded/exit 0；同一实际176 B tape的两个固定unit seeds |
| C3 独立 reader | 1a2be24301f-49c7-bfb1，succeeded/exit 0；14,093 checks，533成员，5,959,821展开字节 |
| C3 完整原档 | 3,165,447 B；49个固定版本块，全SHA、逐成员CRC/EOF通过 |
| 三组 PROJECT 独立回读 | Equal、J-priority、NDU-only 全部实际PASS；各自仍是候选，不能据此宣称采纳 |
| 三组新输出 TRIAL | 已完成39份实际输入原件安装并启动各自独立normal；本快照均运行中 |
| 旧文本失败前缀 reader | 1a2bdeee867-49c7-b826，succeeded/exit 0；15,163 checks，0科学重算；原producer仍FAIL |
| 文本分页修版 R1 | 1a2bdf20f82-49c7-b8c0，仍运行中；两个真实端点和一次固定top-2输出律更新 |
| Agentd R2a | 1a2be153eac-49c7-bdd6，仍运行中；恢复精确原MODULES后执行剩余四gate |
| 完整94支持集理论 | 结构不变性、共享递归伴随、非零条件和共同定义域误差传播已形成冻结源码/文档 |
| 动态控制理论 | 新增C0负偏导反例、单调参数化、稳定性与有限树Bellman证明 |

## 2. HIA C3 的实际闭合范围

C3复用R3实际forward tape与reverse Core，未新增forward、builder或reference primitive。实际为4 VM、4 eval-native、2 leased-native调用，1次released-lease拒绝；53 gateway requests，96 transcript records。固定的两组输出词通过原定义的逐字比较。

独立reader读取完整保存归档及其历史来源关系，记录48 official-worker和5 public-consumer requests；不重新计算数值oracle，也不重新审计外部normal。root另核新producer/reader真实normal与完整双流，并完成全档本地保全。

原档SHA256为 c00169f38f292e6c2cda7ffba3faabb401b1aec969a43b2baab7559a5600281f；reader RESULT为1707 B / 01a413ef234814ed03051c54dbc7cb97f8684601fb2edf7ba3ca4ac98d813b9d。producer保存的耗时约92.944秒，reader保存的耗时约0.790秒；这些是不同操作的观测，不能当作模型加速比。

全输入F64 refinement、任意seed机器词线性、完整Rust字等价、端到端成本与性能收益、生产采纳仍未证明。下一步已定位复用现有HIALawClient/modal adapter，把实际NDU的8组输入及混合seed接入HIA；当前C0 cubic、CE、psi与完整400状态链仍有host实现。

## 3. 共享 W 的真实新输出比较

三个完整PROJECT reader分别为：Equal 1a2bdf8bf82-49c7-b9e7，J-priority 1a2bdfebae6-49c7-bab3，NDU-only 1a2bdfef5a8-49c7-babc。它们核完各自完整归档与typed/CAS/ACK关系，未新生成、未重算F/R或目标。

root已完整审阅TRIAL builder、原TRIAL源码及两臂差分，保留原费用、环境、旧F/R来源和历史曝光。新的资源观测1a2be1708de-49c7-be2b实际PASS，记录约121.9 GB磁盘可用和47.2 GB可用内存；这是观测，不是资源预留。

纯元数据安装1a2be23cd34-49c7-bf9f实际PASS：39文件create-only、全量读回；安装receipt为11873 B / 57a64134fee0c73615a5147a73eda016544e5153896752ee62f561a66560b5cc。科学启动为：

| 臂 | 实际 TRIAL job | 固定判定 |
|---|---|---|
| Equal-five | 1a2be25325c-49c7-bfe1 | 新J严格提高且四H均不降 |
| J-priority | 1a2be2548e5-49c7-bfe5 | 新J严格提高且四H均不降 |
| NDU-only | 1a2be255b14-49c7-bfe9 | 新J严格提高；四H完整报告 |

每臂各一次新N2、18 bundles/72 payload，封存后才使用同三份已曝光development exports。相同开发输入不被改称新盲测。原梯度词与F32位移的正内积只是条件方向诊断；采纳取决于实际新输出。失败、HOLD或质量权衡都会原样保留。

## 4. 文本输出律：失败因果已完整读回，修版仍在运行

旧V1在after_closed阶段因5,609,006字节的完整元数据图超过2,097,152上限而失败。独立prefix reader保全before目标、一次提案、after已生成以及后续未完成的边界；不能把最终null误读为从未产生提案。

reader本身原档为19成员、10,824,924 B / c5825ea90f0bf155ea2fd5d1da0e5b7543f5ebd65c200d79756cd1ae43b9a7e1，本批纳入完整normal、RESULT和语义返回，并保留该远端原档位置及身份；不把它冒充已嵌入本提交的完整ZIP。

R1按原冻结边界分64-report页保存元数据。每端点36 bundles/144 payload，总计72/288；26 native commands，16 contexts，一次94-bias参数方向，但概率律只支持固定top-2。完整94输出律属于独立后续profile。

复用R1已有成功reader的源码审查已完成，保留原run-binding路径并修正metadata装配中的实际输出目录first_actual_v1r1；尚无实际R1终态时不预填成功或启动成功reader。

## 5. 理论上新增的可实现条件

现C0满足 (a+3κy²)∂y/∂u−=w−+s、(a+3κy²)∂y/∂u+=w+−s，其中s=(2A/d)tanh(x)sech²(x)。w−=w+=1/2、a=A=d=1、κ=t=0、u−=0、u+=(log3)/2给出∂y/∂u+=−1/4。故逐节点局部改善不一定改善根NDU。

新参数化A=(5/4)d min(w−,w+)r，0≤r≤1，利用全域界|s|≤4A/(5d)，保证非负child partial，并得到C0在sup norm下的1/a稳定性。与单调、1-Lipschitz的归一CE组合后，可明确传播共同定义域中的终端与节点误差。

有限树Bellman论证还需要充分状态、合法预算转移和矩形可行策略集。共享θ在多个节点复用，不能被各子树独立选取；训练应合并所有共享参数贡献。Merton式组合选择主要对应固定θ下的动态模态/预算/继续停止/输出分布控制，外层再更新encoder、状态动力学、decoder和价值参数。

原源码先归一policy再保存log-policy，意图是概率律；保存log词的精确实数解释不自动具有单位总质量。raw CE和normalized CE相差logZ/η，后续非线性C0使不同节点的质量项不能用单个根常数普遍替代。新严格区间薄层保留J_raw和J_normalized的区别，不追改现有实验。

完整94支持集理论也区分：整个受控参数族的结构不变性、输出law的局部导数、祖先伴随与共享梯度合并。两个端点恰好相等不构成全参数域不变性的证明；94类全支持也不自动排除payoff常数或共享梯度相消。

## 6. Agentd 与运行环境

旧R1已通过fmt和7个neuron prepared行为测试，但owner在编译阶段因缺少docs/modules/MODULES.json退出，零owner测试运行。R2a使用研究提交0d477676的原文件60169 B / 6b46c1514ef59ec1b9a593f01802d3daa3e6b159a17ed8bf58c98db652bf90f7；没有生成stub、重置基线或重跑已通过的前两gate。

修正后的源码计数为恢复前10479、恢复后10480；旧R2错误计数版本仅保留为未执行历史。R2a实际启动响应在exec会话重载时丢失，随后按精确请求与稳定key取回同一job，reused=true；记录明确标记为reconciled start，不伪造原首次响应。

先前一个只读资源观测的launch_unknown保留原状态；后续SSH/unit/目录观察与新独立观测分别记录，没有据此反推旧请求从未发生。Colab/Kaggle既有鉴权与连通性阻塞仍未解除，本批实际在Desktop/x230推进，没有创建周期续研任务。

## 7. 距离原目标的具体剩余项

正在运行的三臂新输出、文本R1及agentd四gate首先给出真实结果。之后完成完整94输出律实际caller、严格有限N2数值边界、真实NDU↔HIA边界接线及新单调profile对照。进一步仍需充分状态/采样一致性、费用与时间校准、未曝光样本、多输入模态的端到端收益和规模化训练验证。

这些事项分别维护实际源码、推导与结果；当前已闭合的有限算子和归档问题，不替代全模态大模型或全局最优的最终验收。
