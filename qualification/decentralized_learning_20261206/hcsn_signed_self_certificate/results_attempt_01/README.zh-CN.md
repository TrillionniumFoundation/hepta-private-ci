# Signed self 路径范数证书：唯一 v2 运行的完整结果

源冻结 commit：91bff90361a0d3cc2815d2d41a4ea88befb0469f。唯一数值 job：1a24ccaab8b-e37d-14bda。参考算子使用精确 binary32 系数的实数解释，非实际 FP32 程序的导数或部署证书。

## 结论与新增证据的范围

本轮没有找到收缩证书。96 个实际送入严格验证的候选全部是协议预先声明的 uniform fallback；其中 48 个 path0 的精确年龄方向范数为 19，48 个 path1 为 8，均严格超过 q_cert=1−2^-24。48 个 self block 各自的两个有限候选均 FAIL，没有 PASS 或 INCONCLUSIVE。0 个连续 box 获得覆盖。

这两个 uniform 负例在执行前已经解析推导并写入 v2 协议。本轮新增的信息主要是：有限预算内的 LP 提名没有取得非均匀权重，以及原候选、完整失败与实际成本已保存。不能把已知 fallback 负例包装成新的一般不可能定理。

数值搜索实际进行了 177 个 LP 调用，全部返回 HiGHS status 2 / infeasible；这些状态不是严格数学不可行证书。35 个候选完成全部五个 q 值，1 个候选完成前两个 q 值，另外 60 个候选未调用 LP。共 61 个候选记录 search_wall_cap；随后按原协议仍构造、封存并验证 uniform fallback，未延长搜索或修改候选。

因此，这份证据仅反驳 96 个实际固定候选。它没有排除两条路径的其它正权重、其它范数、其它 drive/state 约束或实际非线性网络，也没有证明网络不稳定。全域严格收缩是本研究选择的一种充分条件，并非有用 Neural Circuit 的必要条件；它还会限制长期可分辨记忆。

## 固定范围与资格

输入 TABLES SHA256：
536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79。

十二个父体仅含六种不同 recurrence；每种含八个 self block，合计 48。两个父体家族的 input/bias 并不相同。两条路径与 q 网格、权重范围、量化、区间精度和所有预算均在运行前冻结。原 v1 没有执行，v2 只修复了执行前发现的 path0 解析设计缺陷，原源码与证明已分别保留。

提名阶段 q∈{1−2^-4,1−2^-8,1−2^-12,1−2^-16,1−2^-20}，均强于最终 q_cert=1−2^-24；权重限定 1≤w_i≤65536，并量化至 2^-20。数值提名失败不能区分 q 网格、权重范围、路径、状态放宽或 signed feedback 的各自影响。

严格验证使用独立的 Python integer/Fraction 实现，192-bit dyadic 外舍入；没有导入 NumPy、SciPy 或原网络。实际 64 个精确算术/零 moment guards 通过，计算 9 个共享 point geometry、504 个列质量包络一致性检查、937 个 moment endpoints 与 2,592 个 norm row terms。正 pivot 与完整 moment 包络均保留。上述一致性检查不替代解析证明。

全部候选在首个 u=−30 point 被严格反驳：lower=upper 分别精确为 19 与 8。这是参考族闭包中的合法检查；年龄特征相同又使该方向的 feedback 项消失，因此 uniform 年龄方向结论本身不依赖该 drive 端点。它不验证从某个固定初态可达的状态管，也不提供实际 FP32 质量方向的误差证书。

候选先封存为 PROPOSALS SHA256
b16f7d4284da8ec1e3dba5b0882b5a417ad96c9986732692c1963ad14b5fccc4，
再由第二进程验证；VERIFICATION SHA256
263a6b53f090b56fef808a44ced3980b0f38bc0c5631bdf4ccb02f7e44a78e8f。
源、TABLES 与候选在正式执行前后核验一致。

## 实际成本

| 范围 | wall 秒 | user CPU 秒 | system CPU 秒 |
|---|---:|---:|---:|
| 最外层，包括 NumPy/SciPy preflight import 与 study 子进程 | 312.477734263055 | 子进程 35.382996；wrapper 0.546208 | 子进程 0.917737；wrapper 0.200315 |
| PROPOSE child，包括其 imports | 200.390871610958 | 27.146718 | 0.741211 |
| VERIFY child，包括其 imports | 80.453520416981 | 7.809762 | 0.046957 |

Study 父进程自身记录的总 wall 为 286.861371629871 秒；proposer 内部记 199.350404478842 秒，verifier 内部记 78.782434045104 秒。这些范围不同，不相互替换。177 个 linprog 调用外围计时之和为 30.299946855521 秒，最大单调用外围 wall 为 3.272545706946 秒；HiGHS 的 2 秒内部限制不等于外围调用全部壁钟。搜索 180 秒门只停止后续 LP admission；剩余候选构造和序列化仍计入 proposal 总成本。没有据 CPU/wall 差异推断加速或具体等待原因。

最外层记录的 child max RSS 为 98,852 KiB（Linux 原单位）；wrapper 为 31,932 KiB。原进程 exit 0、stdout/stderr 完整持久保存；完成不等于证书通过。0 网络 forward、0 head fit、0 新 episode、0 fresh 数据读取。

## 只读存储复核

postrun-review-01/audit_stored.py 是另一份仅依赖标准库的存储复核，不调用 solver、geometry 或网络。它核对源/结果/候选 seal、六份 recurrence 去重、96 个候选及 point 的关联、search 顺序与预算日志、234 个已存正 pivot、937 组正 moment 区间，并从原 reset/age feature 字节独立重算精确 uniform 年龄方向 19 和 8。

实际 audit job 1a24cd67544-e37d-14c44 exit 0，5,173 项检查、0 差异；审计计算至最终写入前 wall 为 1.795177053194 秒，user/system CPU 为 0.138546/0.026911 秒。它没有再次实现并执行完整区间 kernel，也没有把数值 LP infeasible 升格为严格证明。

完整 archive 同时保留原 source、TABLES、proposal/seal、所有 logs、完整 moment 包络、verification、两层成本 receipt、supervisor 状态、只读 audit 和本说明。空 BOX_CHECKS 与空 stdout/stderr 作为实际原文件保留。归档只做读取、压缩、哈希和解包比对，不重新执行研究。
