# Q4 已选参数的两次新前向：明确本地执行后继

## 1. 本包做什么

本包为独立任务 `ndu-q4-fresh-selected-local-29c21622-v1`，执行环境类型固定为
`root_local_process`。它不冒充 Colab、GitHub Actions 或 H 的实际。正式云计划已经由根代理尝试但未取得可用 allocation；本包不重放任何未知请求。

`RUN_LOCAL.py` 在两个相互独立的 Python 进程中，先调用已冻结数学 producer，后调用已冻结 independent saved reader。数学包 SOURCE_MANIFEST SHA256 固定为
`192fe439886353a680942fbe059f14bc74510c62534d3d35fb46497bc7dba928`。
该包的十四份已审数值源码保持逐字原样；载体不另写 G+、物理递推或导数公式。

输入只有十份完整小原件：固定输入、候选选择 ROOT_COMPLETE_ACTUAL 和它所绑定的八件结果/来源。完整 ZIP 为 226900 bytes，SHA256
`62d931e7f2c03fc181bb082efcb923dd77f9014384e8b66df776c298b7257bdf`；解开后总字节数 225748。原 82 件大父原件由固定根准入覆盖，不重新作为本次输入或计算。

根准入为 4649 bytes / SHA256
`ea103dd82294923139614d24451c36b3a210eead6802d7ca36a204960d71281e`。
它证明已保存的候选选择过程完成；它不证明本次新前向完成。本包初始 actual 全部为 null。

## 2. 目标和参数没有更换

本次仍为原固定策略、原算子：h=1/4、beta=1/2、gamma=4/5、P=1/2000，两个请求的外部 mu=(1/2,1/2)。基点 theta=(0,0,0)，被固定父结果选中的候选为 `theta2_plus_1_64`，theta=(0,1/64,0)。只允许原登记的基点及十二候选；本次实际小原件进一步锁定唯一选中项。

每个参数真正调用一次 `physical_model.build_graph`。每次保留全部 564 节点、814 动作、104 Flow、146 Reset 和 416 原子。两次合计 1128 节点、1628 动作。固定 own policy 的每张全表仍用自己的 children；不能把 optimal children 偷换进来。

Flow 的随机 post fee 位于 G+ 内，pre fee 位于折扣外；Reset 不折扣，fuel 严格下降，保留原 clock 和 raw carry，origin 使用同一 theta 的初态。Stop、固定外部 mu 与原费用完全不变。moment JVP 使用同一 history 下的 primitive 总方向；q/psi reverse 不能再重复把这些总方向沿物理 parent 传播一次。

本包输出新的完整 GRAPH/OWN/MOMENT/REVERSE/DECOMPOSITION。旧候选值与 Q128 导数仅在新计算完成后作同目标区间交集；旧端点不作为新前向结果。新 producer 总计 416 个 value endpoint、464 次根构造；独立 saved reader 验全部 464 对平方端点，调用新根次数为 0，且禁止导入 producer/builder/value/reverse 模块。

## 3. 新参数状态的提交语义

producer 写出 generation=0 的 PARAMETER_STATE_BEFORE 和 generation=1 的 PARAMETER_STATE_PENDING，但它不提交参数。只有独立 reader 完成所有原件、物理、费用、own-child、JVP/reverse、区间关系，且新算出的 selected own lower 严格大于 baseline own upper 时，才输出 `COMMITTED_REFERENCE_STATE`。否则保留 `HOLD_REFERENCE_STATE` 和完整原件。

这个 commit 是有限参考模型的精确三 Fraction 状态记录。其有效性还要求两个实际进程及本地 owner 完整成功、全日志/退出/source 前后身份通过，以及根代理作新 actual admission。它不修改 foundation 模型或项目权重，不声称最优策略训练、真实多媒体生成或 gamma=1 算子的改善。

原 gamma=.8 对负效用可能产生等待偏好。已知 no-op 语义不能在这里悄然修正；新的 gamma=1 加明确时间费用是另一个 operator/profile，应另建输入、源与实际。

## 4. 可直接运行的入口

唯一外层入口：

```text
python3 -E -s -S -B -u RUN_LOCAL.py --out <固定实际目录> --source-sha <本载体MF> --source-zip <完整源码ZIP> --review <ROOT_PLAN.json> --review-sha <ROOT_PLAN SHA256>
```

固定实际目录为 `/workspace/library-files/hepta_private_ci_29c216_restored/q4_fresh_selected_local_v1/actual_v1`，必须不存在。根计划位于其父目录的 ROOT_PLAN.json。执行前必须由根审阅后填写唯一计划；模板的所有 flags 均为 false。先构造真实 argv，再用 shlex.join 形成外部 shell；不得在已加引号的 shell 字符串中替换占位符。

外部命令使用 `set -o pipefail`、`timeout --signal=TERM --kill-after=5s 600s`，stdout 经 tee 完整保全，stderr 单独完整保全。外部 exec/poll 原封套由根代理保存；自报 hostname/PID/boot_id/start_ticks 不替代外部来源。

外层对子进程使用无 shell 的固定 argv，`stdin=DEVNULL`、独立 session；先 producer、完整机械来源验收后才 reader。两个 PID 必须不同。reader 的完整绑定由已事先批准的固定机械规则从本次 producer 原件生成；没有中途人为补填或继承旧 PASS。

## 5. 写前准入与来源闭合

在任何新输出目录或原件创建之前，owner 完整读取并核对本载体 manifest、所有当前源码、源码 ZIP、ROOT_PLAN 全字段/字节 SHA、两份冻结 ZIP；核 out/source/input 分离并要求 create-only。每个 child 在自己的任何写入前再核执行源码、数学源码、十份输入、固定 path/binding/root plan；不允许把 out 指向旧父目录。

输出内保存完整 owner 源码副本、数学包 31 个原成员、十份父输入、每个 child 的 REQUEST/BINDING/source/input 前后快照、完整 stdout/stderr、normal、PID/退出/EOF 生命周期，以及所有数学原件。记录 path、bytes、SHA256 与稳定文件 token。bool 不当作 int，所有来源连接使用精确类型比较。

两个 child 完成后，owner 对各自整个输出 namespace、每个 pin、原 stdout receipt、无 stderr、exit0、实际 argv/cwd/PID、资源观测、完整源和输入前后相等进行机械核验。reader 还完整重读 producer namespace，前后 pin/token 必须相同。全目录 FINAL_OUTPUT_MANIFEST 包括所有当时原件；它不包含自己与随后产生的总 RECEIPT。这两个后写文件由根外部完整日志和读取进一步绑定。

## 6. 大逻辑文件的完整保存

数学源码仍生成原完整 canonical JSON。载体对每件 logical 原件先不可退款地预留完整字节，然后直接写连续最多 3MiB 的物理 part；不先创建超过 4MiB 的 whole 文件。LOGICAL_INDEX 保留每片 offset/bytes/SHA、whole bytes/SHA、完整 EOF 关系。reader 在内存按固定顺序重组 whole bytes，再按原接口解析。没有删节点、缩略数组、抽样、压缩后跳过正文或仅以摘要代替原件。

15 件完整 logical 数学原件的总帽 64MiB、单件 32MiB，是硬停止帽而非声称必定完成。失败或 partial 不退还预留额。数学包的 12 个额外否定测试仍只是未执行计划；本包不把它们计作新通过项，也不在本次增加数学任务。

## 7. 资源和失败边界

每个 child：120 秒 work、最多 60 秒 close、从自身起点算绝对 180 秒；CPU 90/120 秒、AS 768MiB、FSIZE 4MiB、NOFILE64、CORE0、单 CPU、nice 至少15。第一次关闭前完整发布不可延长的 deadline，然后装 hard handler；任何 work 过期后不得再启动数学。关闭期间只保存已有结果/失败/source-after，不刷新工作钟。记录真实 signum，不能由 TimeoutError 推断 wall 或 CPU。

owner 独立为 500 秒工作、60 秒关闭、绝对 560 秒。其 CPU/AS 等也是当前进程自行设置，不能当作工具级容器内存证明。每 child 外部监督另为 180 秒后 TERM、再5秒 KILL；超时、截断日志、缺 EOF、非零退出、关闭失败均不能 PASS。owner 的 hard close 只清理自己记录的子进程组，不触碰其他任务。整个外部 timeout 为600秒。

producer 数学64MiB+metadata512KiB；reader 仅metadata512KiB；owner 全部输入/源码副本、四完整日志及元数据8MiB。全固定写路径合计上界73MiB，所有物理文件最多3MiB；最终全目录检查80MiB/416件是附加完整读回帽，不用于扩充写额度。四子流各512KiB，超出则失败并保留已写前缀，不能把前缀标为完整日志。

代码使用文件 fsync、目录 fsync 和即时完整读回；这仍不是电源故障或任意存储硬件的无限耐久证明。硬限或系统退出可能只能留下失败前缀。旧候选 actual、冻结数学包和旧失败前缀均不改写。本包只有源/元数据校验，所有新实际字段保持 null。
