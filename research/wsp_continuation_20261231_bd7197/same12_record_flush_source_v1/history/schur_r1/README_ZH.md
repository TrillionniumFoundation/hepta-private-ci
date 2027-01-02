# Same12 Schur / LDL 与原字 token 存储 r1

状态：SOURCE_ONLY。新身份 wsp-bd719729-same12-matched-execution-v5-schur-tokens-r1 尚未执行 QP、反向图、候选或消费者。新的真实 metadata、独立终审、Root admission 和外部终态另行绑定，所有旧身份禁止重放。

## 数值范围

DIRECT 默认 dense 路径保留。BP 仍是同一384 TRAIN、12参数、379约束、128个scalar-binary64反向图与固定投影梯度步。strict-warm seed来自上一步完整独立KKT和投影持久保存；新单槽缓存只保存当前工作集的精确Gram/LDL。新因素全项独立验算，每次使用核完整原字；当前gradient/rhs/乘子/方向新算。每个方向残差、每个完整投影的379行/12分量独立KKT都保留。

等价只覆盖双方共同完成的前缀，不保证64轮、240秒臂限、20MiB或位宽内完成，不预报速度、质量或NDU改善。详见SCHUR_PROOF_ZH.md。

## 原字保存

canonical JSON+LF原encoder不变。≥128B完整JSON string token保存一次；每次引用从已fsync原件读回，逐字比较并由独立decoder完整还原。RESULT.private.json及二进制字段保留旧格式。字典、头部、引用和checkpoint全计原20MiB，不提高任何预算。

每8个完整保存投影关闭一批文件，写不可变checkpoint。Root外部正常Library收集只读已闭合成员，worker无网络。失败保留全部完整和不完整前缀，不把局部返回当整体成功。

## 持久host与运行库

唯一新根是 /home/qian-qi/HeptaRuntimeTasks/wsp-same12-schur-tokens-bd719729-r1，含package/private_inputs/artifacts。owner/worker各观察至少64MiB可用空间；这不是预留。禁止把唯一实际结果放在ChatGPT临时容器或tmpfs。

ROG CPython3.12.3 typing.py是117428B/c45d935c17234b1d6ae42d2d5499d3e03b4e2548fae0c4fce15477e23502214d。只换两个精确pin常量，原alias检查及本任务EXCLUDED_TASK_MODULES不变。Root原字审查和新namespace完整metadata仍是单独门，不复用旧cloud admission。

外部schema值ROOT_REVIEWED_LOCAL_TIMEOUT保持原值，表示冻结ROG主机上的直接timeout owner，不声明ChatGPT本地执行。实际解释器/timeout/H原请求与终态须绑定。

## 前史与数据

原StageA ZIP、parent/current384B字段、354保护与30非保护TRAIN均固定，无新增样本、heldout、RNG、C.score或生产采纳。64流仍仅已暴露诊断。

cold R1在35投影后触原240秒；strict-warm R1返回96 backward/KKT、保存95投影，第96保存触SCIENCE_TOTAL_BYTES，完整输出随后reset丢失。Root保存的原终态/控制/计数与未读质量值明确分开；不补造，不排名。

唯一已执行新辅助是旧R1保存字节核算：75science文件/714逻辑单位，13,496,292→5,154,923B逐字恢复。该成员排序模型不含新Schur事件/checkpoint，不能推128步预算通过。

## 使用

source/entry.py为原唯一入口；prepare_local.py只在真Root admission后create-only装配。ROOT_REQUEST.template.json保持false；SOURCE_FREEZE绑定完整源，SOURCE_PACKAGE.zip只含冻结成员和freeze。实际成功须合取worker/owner完整验收、输入/源/运行库前后身份、原cap、完整包及Root外部exit0。Library保管另需真实收据。
