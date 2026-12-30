# NDU 研究继续推进：工作区离线期间的可恢复提交

这是部分发布，不是完整 checkpoint53。完整发布方案已在工作区离线前完成：181 个文件、179 个唯一 blob、36,049,573 字节、20 份完整可用原件归档、16 份来源清单。上传前 4 个 blob 后，执行环境断开；分支当时尚未更新。此提交保存已经成功上传的全文理论、清单、声明矩阵，以及完整待上传身份索引。其余原字仍待工作区恢复后继续取得和上传。

## 当前实质进展

### 完整 NDU 训练梯度

已完整上传的 [global_adjoint/theory/THEORY_ZH.md](global_adjoint/theory/THEORY_ZH.md) 推导有限 DAG 的全局伴随：
\[
\lambda=\nu+A^\top\lambda,\qquad DJ=\lambda^\top b.
\]
风险权重、时间折扣、下降 reset、共享参数和完整局部 law 导数进入同一条链。lambda 是风险倾斜访问权重，不是名义模态配额。额外初始风险层须另接其 law 项。该理论已有独立全文 peer；peer 完整原件尚在待上传集合，不能把本目录称为完整源包。

另外两项新证明也已在工作区冻结并通过独立审阅，但本提交尚未包含其全文原字：

- 循环固定点与伴随：允许同层 Flow 循环，Reset 严格降低 fuel；当 rho>eta>=0 时，kappa=[1+h(rho-eta)]^{-1}<1，全图放大常数为 C_K=K+1/(1-bar-kappa)。理论 SHA256 为 086aaa9d4e42be1f93e375712a8d412596f61ffe122d2adeed8c60cc33734298。
- 显式 cotangent 与梯度残差：固定 p、h、beta 和共同值盒宽 D，R_D=sqrt(1+D²/(4h))，Lpsi=1+2 beta D+(beta D³/h)R_D(R_D+1/2)。它不依赖最小原子概率，并包括截断和零概率边界；不是 h 一致梯度极限。理论 SHA256 为 79048b7e47e6e2b8c5ce147a17f1136c5c3668efc28f23d6b34c765511cb208a。独立 peer 绑定作者补充：eta 当前为0不等于 Deta=0，只有固定零或零方向导数才可省掉该敏感度项。

结合独立实现误差 eA、eb、伴随残差 eomega，结构保持的近似梯度满足
\[
\|DJ-\widehat g\|_*
\le(C_K^2L_b+C_K^3L_A B_{\widehat b})\varepsilon
+C_K e_b+(C_K^2e_A+C_K e_\omega)B_{\widehat b}.
\]
epsilon 必须是真实算子值残差，局部数值误差另行取得；不能由训练 loss 或两个同源近似相等自动推出。

### 实际检查与保存断点

稳定 cotangent checker 源安装完成；保存结果检查 job 1a2c8d5593f-49c7-27a6b 成功终态、exit0、complete/durable。已收齐的原 RESULT 报告20个旧案例、3个新增边界、16个特定负例拒绝、61个value basis、41个law basis及80个方向检查。

其完整归档应为3,413,684字节，SHA256 ef41d4b3afb88bcccf59905826a6cf14ef6bb1a52f3945fb6de0f52d87c10c51；当前仅收齐589,824字节。HeptaRuntime随后明确返回404 / tunnel_client_not_connected。完整归档的本地SHA/CRC和全部保存关系尚未闭合，最终 root actual admission仍为null。恢复后只读同一不可变版本的缺失偏移，不重跑科学计算。

新的八例循环伴随检查器也已冻结：24节点、18 Flow、3 Reset、3 Stop、42原子、16个线性系统、3个共享参数。producer构造有理见证，独立reader检查完整行变换和两个原方程残差，不调用producer或矩阵求解。源MF为 f137e9e1379e3d90d289168c14f2473b290c9d0703cfed157d06220e26a3981c。全部actual为空，独立源审尚未完成封包核验。

### 已发现且正在修复的执行 blocker

旧 saved reader 源MF 08fe2b977760d3dad197bcc27a5492846d36492f8334f16cc6bb39360fef68b4 已标记 HOLD。独立审阅发现 COS-B01：close_clock先设置closing=True，再安装hard-close；工作SIGALRM在两步间重入，可消费单次工作timer而阻止硬截止安装。原源保持不改，未执行。实现者另报告外部installer有同构问题，此项仍待独立逐字核实。新版本须保留第一次完整发布的deadline，所有重入都安装同一截止，禁止延长期限。

新canonical owner v1r1源MF 8e34a1f9e381eba6896edac92113f5b0d47f59c9a46c23a5ad0e496438967038 已通过限定独立差分peer。238 payload中235原字不变；3文件仅4个namespace literal替换，227 canonical项目源全同。新安装、模型执行和新reader actual尚为空。旧installer已正式fence，但历史结果仍unknown，current quiescence=false；不重放旧身份。

## 固定主仓审计范围

main固定于fc44989916a2832869db235845924ad403825b2d。完整39,818路径、5,458 tree身份重建；相较前截点新增145个blob，旧blob无修改/删除。145件全原字已保全；本轮29件186,175字节全文语义审阅，其余116件未冒称全文语义审完。canonical227件仍是53同字、174缺路径。HIA、Agentd默认接线、四模态语义encoder和真实条件law的缺口没有被新论文自动关闭。

## 对原研究目标的当前判断

encoder作为生成过程初值可行，但闭合动态规划还需要后续状态/记忆、合法动作、预算、费用、终值与联合条件law。全局NDU可统一模态生成、继续/停止/reset及计算资源分配；金融portfolio解析解不能直接当成通用生成模型的解析最优解。HIA适合承载已定义的数值核、状态和执行约束；实际浮点语义、完整梯度、模型质量和性能仍需真实验证。

现在阻塞远程执行的是HeptaRuntime连接，阻塞完整文件发布的是工作区offline。GitHub连接仍可用，因此先把已上传的完整论文和恢复索引提交。没有创建定时续研任务，没有后台空跑20小时，也没有声称全部blocker已闭合。

完整发布恢复时须先读取本提交后的分支head，按新parent重新建立追加树；不要沿用旧7e52父提交盲目更新引用。保留本次部分提交及全部失败原件。
