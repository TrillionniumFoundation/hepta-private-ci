# T 完整原件验收、共享90参数推导与 F32 运输恢复

用户时间基准：2026-12-17 America/New_York。远端运行记录里的原始时间戳原样保留。本批持续推进实际研究，不新增定时任务。

## 已完成的实际生成证据

原 T job 1a293377fff-774e-c30e 正常 exit0，unit 已停止。本批完成全部44件原始科学文件的接收及 ROOT 独立字节核验，共17,987,471 B；43个manifest成员逐一一致。22个gzip graph解压为58,784,451 B，完整size、SHA256、Git对象身份均一致。299段接收数据与版本链核验通过。58次传输失败的原响应保留，另保留并发切换时尚未返回的请求，不把它们算成成功或失败。

原科学执行产生22棵完整条件树、1672次实际head输出与生成解码、990次列控制动作、198次参考policy查询、2794条事件。所有22棵树的公开视图、私有承诺及物理比较均一致。科学CPU52.261908207秒、wall54.062134297564626秒。上述计算没有在回收过程中重跑。

ROOT 对保存结果作了128项精确quality与原κ比较：public_history/actor_feature两域，每域all_error_A/success两端点，每端点8输入×4模态；每组32项均无负margin，其中8项为零。原件保留精确有理数，显示的小数仅便于阅读。

| 保存的域 | all_error_A cost | success cost |
|---|---:|---:|
| public_history | 0.8734653240893451 | 0.8732841310469672 |
| actor_feature | 0.8734803416376988 | 0.8734335291375466 |

这些是该承诺控制问题保存的cost区间端点，不能与原implicit NDU目标的0.6269311478直接比较。列成员本身可能不满足seed条件质量门；端点混合法则满足保存的root质量比较，也不等于已找到一个共同115参数神经头。

输入使用8个train packets的已有encoder embeddings，执行了小型adapter、head、状态推进和codec；原始encoder未重跑，weights_updated=false，new_entropy_calls=0。实际T仅为hidden_J与unknown_preaction_error_rate这一配置。随机源均匀性/独立性未验证，deployment_accepted=false。完整图的接收关闭了原件缺失问题；端到端四模态联合训练与部署还有实际工作。

[ROOT完整验收](../recursive_event_promise_real_tree_v1/ROOT_FULL_RECEPTION_NORMAL.json)
[保存结果复核](../recursive_event_promise_real_tree_v1/ROOT_SAVED_RESULT_REVIEW.json)
[全部科学清单](../recursive_event_promise_real_tree_v1/actual_run_01/ARTIFACT_MANIFEST.json)
[接收原始记录包](../recursive_event_promise_real_tree_v1/READBACK_TRANSPORT_EVIDENCE.zip)

## 共享头的表达能力推导

在当前所有mask为1、root/child两stage的72节点catalogue上，原每动作23个参数可准确变成16个state权重和2个stage offsets；五动作至多90有效系数。原box4投影恰为 |a|≤24、|2b−a|≤24、|a−b|≤4，给出回到原115参数的确定性lift。该表示保留跨节点共同权重，覆盖此前state权重为零的8DOF子类；没有计算feature rank，不能把“至多90”写成已证恰90维。

ROOT 全文审阅了双向映射、条件组质量和root权重导数、softmax/tanh链式梯度及320条同reach sibling必要行。下一步冻结两次同seed、同结构、同预算的NDU/mean训练proposal；当前没有新增训练成绩。实数等价不保证F32运算顺序等价。当前已证lower继续为0.6269311477944751，upper为0.6437827347073094，gap区间[0,0.016851586912834303…]。

[完整推导](../continuous_policy_shared90_research_v1/SHARED90_ZH.md)

## F32 隔离恢复的实际结果

observable-recovery-v3的46件payload共1,450,815 B全部已冻结。ROOT逐字节核对旧37件、整个科学源、21件staging payload及运行合同：科学源完全不变；18件payload原样保留，只有task/unit与对应INPUT/RUN pins更换。候选、science预算、144次policy固定菜单均不变。

唯一v3 stage原工具返回MCP timeout；同key对账得到job 1a2937ab190-774e-c4cd、request_digest b2438388828e713db37ec53281bec8d77a9da4fb979b15692446cd9be67ae1ce、launch_unknown、reused:false。原始状态/日志及新task路径读取报告FileNotFound。随后正式process_retire_unobserved返回future_original_launch_fenced=true、retirement_publication_confirmed=true，保留historical_execution_outcome=unknown、current_process_quiescence_verified=false。science从未调用。

原请求不可重放，超时根因尚未确定。下一运输方案使用官方binary_upload的chunk/commit完整size/SHA校验，将wire先置于独立文件，再由同预算stage读取；提案仍须完整审阅。不会改动资源上限或把未知启动写成成功。旧v2/c40f及c1b8失败原件均保留。

[ROOT v3预检](../continuous_policy_two_stage_torch_observable_recovery_v3/ROOT_PREFLIGHT.json)
[原始响应与正式fence](../continuous_policy_two_stage_torch_observable_recovery_v3/ROOT_STAGE_OBSERVATIONS_AND_FENCE.json)

## 仓库与原目标

冻结main 9b849ab60cb26677831b3fcac409317093e9585e的全仓目录清点是12,636文件；已有544路径完成全文语义审阅。下一batch仍在审阅，不能将未完成路径计入覆盖。现有NDU资源adapter、默认provider入口、encoder owner、训练/发布链的缺口已逐批记录。

连续时间NDU的缩放、稳定区间、diffusion/jump生成元、hazard及共享θ约束正在形成独立固定验算包。HIA仍须以真实状态推进、权重梯度、采样、资源合同与机器码执行的对照数据证明用途。原Colab与HIA未知任务保持原身份跟踪，本批没有声称取得GPU或原始encoder训练结果。
