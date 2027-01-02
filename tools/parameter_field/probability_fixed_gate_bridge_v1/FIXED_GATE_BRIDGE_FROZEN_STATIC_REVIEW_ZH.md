# Fixed Gaussian finite-precision bridge 最终冻结静态复核

## 1. 结论、身份和执行边界

最终 SOURCE_FREEZE.json 的实际 SHA256 为：
1ede0390c3bbaa6c93725b1b0ac56c6fae891a6b7c423dbb85eeecf22340f286。

对四份新 Python 源、规格、固定输入及保存/状态接线的静态复核未发现实质阻塞。
未导入任何目标模块、未调用 reference、waterfill、量化器、bridge 或 fixture。
本报告不能作为首跑结果、功能通过次数或实际耗时记录。

本地审阅目录：
/workspace/scratch/05110bb45cdf/pft_continuation/probability_field/fixed_gate_bridge_v1/

| 文件 | 最终行数 | 本轮实际字节 SHA256 |
| --- | ---: | --- |
| bridge_exact_bounds.py | 235 | 58618cae3a35054adbf35bb9d8ba16e6936390c000638640623fec4a5c4c9c77 |
| bridge_training.py | 266 | 3ce1e9b76a963c29bdda6f7cd99fbf8cc15a2cb433fd0d6383b6f55e5880eaf7 |
| bridge_fixtures.py | 42 | 4fa7ab1c328d1df0e3eaacef24d448c4d55c21eec16400416149c399717df14a |
| run_fixed_gate_bridge_once.py | 308 | 3e9578fe6e86c79c9663d070032b86d8ebbdcc413a53a4fb199863e62218673f |
| FIXED_GATE_BRIDGE_SPEC_V1.md | 122 | b1cc61e9cb379bc5f09dc9a1946018995acbe9633feff35131bb187f03d662f3 |

先前完整审阅的候选 freeze 为：
95ddc6700803db881e4f47fa454210572443c5cff6a9899b891d0903f1278cc5。
最终差分只收紧下降界字段、区分预期/实际 inconclusive 计数，并澄清更新接口位数。
training、fixtures 与八份依赖的冻结身份没有改变。

作者明确新 bridge 源尚未由其创建远端 Git blobs，发布由根代理统一完成。
因此本报告绑定本地实际 SHA，不把清单里的预计算 Git object ID
表述为本轮已从远端取回的 blob。原 dyadic 四件的远端读回另有独立报告。

## 2. 当前 counts 和 raw 尺度

每轮 reference 使用当前实际保存的 B，且 bridge 先精确检查 simplex、floor 和网格。
原 reference 的真实 Gaussian posterior 区间因而对应本轮条件 NLL。
row-id、标签、raw weights、分片顺序及策略参数绑定到同一输入对象。

对 raw 区间取中点 M 和半宽总和 E_r，D_r=E_r。
源码给出的质量一致性检查、逐行 n 误差收费和 raw W 归一顺序正确。
局部 mean 没有被相加；当前初版只对合并后的完整行集作一次 reference 调用。

producer 直接使用 raw M 不改变精确 waterfill 极小点。
更新 coefficients 精确构造为
a_r=M+[c/(1-c)] row_sum(M) B。
没有把 n 或 kappa 的变动漏出误差界，也没有另行舍入 a_r。

## 3. 当前 gap 与保存误差门

实际计算的
\[
\widetilde g_r=-M/B,\quad
\widetilde\Gamma_r=\sum(B-\delta)
(\widetilde g_r-\operatorname{rowmin}\widetilde g_r)
\]
与理论一致。
q(B) 使用每个坐标到两端 delta、u 的最大距离除以该 B 坐标；
因此 zeta_r=q(B)E_r 正确支付当前统计误差。

U_r≤W epsilon 才停止。
若继续，另要求 zeta_r≤W epsilon/4，所以真实当前 gap>epsilon/2。
停止判据本身不额外要求该更强精度门，顺序正确。

实际保存后的 eta 来自 independent saved_values 的 gap，
不是未保存候选的零 gap。
tau_r 使用 (alpha/delta)(E_r+cD_r/(1-c))，
正确覆盖 kappa 随 counts 变化的部分。
eta_r+tau_r≤W d_*/2 与当前更新门共同给出每次接受更新的 d_*/2 下降。

最终字段 mean_descent_lower_if_both_gates_pass
在保存误差门失败时为 null，并明确还需要当前 decision 为 update_required。
这避免把只通过单个门的候选报告为已有正下降界。

## 4. 零行、零权和真实保存对象

近似零计数行直接保留已验证父行、返回零 surrogate gap；
它没有被误说成真实 posterior 质量为零，剩余误差仍在 E_r 中。
W=0 的 mean loss/gap 为 null，只是 no-op。

正质量行先走原 exact producer/independent verifier，
再走 dyadic writer/independent verifier。
下一 parent 从 reader 的 saved_values 重建，核对 writer 返回值和原移动下界。
实际文件的 Fraction 值和 binary64 hex 都读回核验后才提交下一状态。

当前 candidate identity 与 last_fresh_gap identity 分开保存。
一轮接受后，旧 gap 不会自动改名成下一 parent 的 gap；
下一轮参考拒绝时也不会用旧 gap 宣布新 parent 已停止。

## 5. 有限停止、拒绝和观察器接线

policy 的统一理论界 floor(2alpha/(delta*d_*)) 与定理一致。
实际 cap 是另一项冻结预算；超过 cap 只返回 inconclusive。
固定192-bit reference、53-bit保存和各依赖位数不保证任意 epsilon 可达。

256-bit waterfill 输入限制在确需更新时适用；
可以先对高于该接口位数但仍在 bounds 工作域内的当前统计完成停止检查。
若需更新却超出旧接口，则拒绝，不修改旧常量或截断中点。

私有载入器核验源字节并保持公共依赖类的一致身份。
既有 audit.encode 对所用 private alias 的 Budget 和 dataclass 支持吻合。
该检查不等于本次重新认证整个观察器的全部执行行为。

runner 将 purposeful_inconclusive_cases
限制为预定期待且实际状态匹配的例子，
另列 observed_inconclusive_cases；未把意外失败算作预期成功。
functional_plan_passed 仍只对应五例计划和证据流程匹配，
不代表五例训练成功，也不代表模型质量改善。

## 6. 最终范围

本次结论是最终冻结源码的数学与语义静态复核。
输入真实性、真实首次运行、记录完整性、运行资源消耗、部署数值误差和模型质量
仍须各自对应证据；文件身份不代替这些结论。
没有移动 ref、重跑已有实验、读取新质量标签或追加科学试验。
