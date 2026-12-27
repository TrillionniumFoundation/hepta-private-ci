# T7 准备阶段的并行只读审阅

本记录区分源码审阅、结构／整数资格和未来实际学习。准备阶段没有学习或新native执行。并行审阅者与实现者共享任务环境；这里不是第三方实验复现、独立数据保管或统计确认。

## 源码审阅身份

另一并行审阅者完整只读了以下五文件，未改源码、未运行学习或native：

| 文件 | SHA256 |
| --- | --- |
| `t7_contract.py` | `a3f07f8cef1325d38931e7108dba6ec6cc9b014830c50f441020c86886852f25` |
| `memory_math.py` | `73c4877d4702e5f159773fc2986559cf89cfe00a2de805b44ca90751a3448d45` |
| `memory_data.py` | `e192c32f7680a7d0de40bbea629bade774a81c04ca4480f6159750127df16779` |
| `memory_fit.py` | `9d3d09745781139fe39bf731a4f74360961d0e4ad3c8b7e8d68a43176c247329` |
| `memory_assessment.py` | `a25a0bca6e92d5db35405faeb558164b0c209035840eadac2ca546b7020cebf8` |

未发现阻断该有限实验的算术／采用接线问题。核对了32S目标分母、half-MSE梯度、nearest-even编码、精确热和、两次重放与每块24调用的控制流、每任务8条Select等权门、24family配对，以及学习斜率分母160和AUC。该轮没有审运行器／native后端，因此不写成“完整执行链已经通过”。根任务还会独立审阅最终源码并先冻结后执行。

## 审阅明确要求保留的边界

1. `fit_stream` 接收整条八块Train/Select，形状检查预读未来训练标签范围；数值更新按前缀，并不意味着未来训练字节对进程不可见。Evaluation不进入fit，后置评估顺序由runner另外审查。
2. `1+c*c'≥7/16` 只证明这些任务子空间不是互相正交，不保证任意样本或梯度不正交。
3. 与固定基线的主比较同时改变bank寿命和teacher／真实标签目标；不能单独归因于时间尺度。`fast_only` 的W恒零、最终durable恒零，仅是到期消融。
4. 主终点按24个family配对、四task等权，不能把每条Evaluation当独立复制。负的 guarded−fixed 才有利于guarded。
5. 重用Select不是独立置信界；旧任务退化、被拒但有益、采用但held-out有害及全部成本都保留。再次学习的初损失与AUC同时报告，避免headroom混淆。
6. 热补偿恒等只在无溢出／无裁剪和明确bank界内成立；异常保留后按协议失败，不得截断后仍报恒等。

上述边界已写入协议、推导或README，不由未来结果决定是否保留。原始有限资格的命令、未改源码快照和输出在对应 `preflight-*` 目录；数学资格是固定输入精确检查，科学学习仍为零。

## 运行器补审与冻结前修复

同一审阅者随后只读补审 `run_memory_t7.py`，SHA256 `9e8b01c0612fe14a8fa383e1eb901d8179e505d7dafa94c019b8cc1cbbf86073`。正常顺序为120流及实际更新账核验／fsync、close native、FIT_COMMIT，再assess；commit前失败不会进入assess。Evaluation 的语义解析／评分后置，不等于其原始字节此前不可见：生成与hash已读写过。

补审同时发现初版launcher在Popen成功后的非TimeoutExpired异常路径只记异常，没有先回收child就归档；可能边更新边读取partial文件。首轮结构资格虽然通过，未覆盖该生命周期，原源码和资格均保留在 `preflight-01`。冻结前仅T7修复为所有已知child在finally中终止／有界回收，未知launch或child不归档可能仍在写的结果，不把异常后的零退出码当成功；旧T6冻结源码未改。

修复后的结构资格额外启动两个短暂、无科学代码的本地Python child，核验受控非超时异常后的真实kill/reap和已退出child的幂等观察；它们不是训练、native资格或云作业。修复后的源码与实际资格由后续 `preflight-*` 记录绑定。未因此声称完整云执行已经通过。

在上述审阅与前两次资格之后，根任务要求用T5/T6实测成本预设更充分的预算。该冻结前调整仅修改t7_contract中的wall／外层常量、对应launcher与协议，并添加归档成本测量和收据；没有改变学习机制或科学终点。精确历史审阅SHA仍按上表保留，最终版本另以SOURCE_MANIFEST及第三次结构资格绑定，成本依据见 `BUDGET_RATIONALE.json`。
