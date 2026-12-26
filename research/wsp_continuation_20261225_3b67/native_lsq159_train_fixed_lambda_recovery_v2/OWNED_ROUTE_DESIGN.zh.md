# 已封存 TRAIN 二次目标的一次 fixed-λ 原生求解

当前为 prepare-only；没有执行新的 LDL、SPD、残差、Core、native、模型或训练。G/b/λ 输入已按原字节拼接，未重算任何矩阵元素。

## 输入与目标不变

固定输入是原 TRAIN 的 `G[3,53,53]`、`b[3,53]`，加上原 direct 已选 λ 的 8 字节 `dbf99fbc209e653f`，共 68,696 B，SHA256 `6c3337ff992d53d40763976df54bcc13065f184515a0a64e8293d1cfb54882e1`。λ 的精确值仍为 `6084837951666651/2305843009213693952`。

G 原字节已经包含 ridge `1/65536`，不再加 ridge。m=`1/131072`、R=`708199901541993/1125899906842624`、reservation=`1099511627775/1099511627776` 保留原合同；reservation 不是最终球门。η=1 是原 teacher 的风险 hinge 阈值，不是本 λ。

唯一新数值计算拟为一次 `ldl159_rne(input, workspace, output)`，其 1272 B 输出是 159 个 residual δ 参数。它不与父 θ 相加，不写回模型，不替换现有 direct/Adam/zero 候选，也不重新拟合或搜索 λ。准确计数应称“一次已封存二次目标的 fixed-λ 线性求解”，不能隐藏这一次求解，也不能把它称为新的独立训练对照。

## 使用真实 owned API 的可行路线

原 LDL159 q1 已完成 12 个独立符号案例、24 Core 和24 native，原 DB 关闭后归档。归档 SHA 为 `7bd21d798029776dfe680a1b12f7169555b2837b8a7521a536ae6a3296f5ceed`。其中 `run_q1/service/` 恰有68个原件、6,938,890 B；只有 `state.sqlite3` 和67个不可变 artifact，没有 WAL/SHM。只读 SQL 已确认原 slots/versions/leases 均为空。

新入口只在任务隔离目录恢复这一完整 service 副本，原归档、原科学目录和原 DB 保持不变。副本明确继承原编译、admission、encoding 和已完成 evaluation 记录；不是伪造一个新的 evaluation。原 objective 是 `artifact_bytes`，`allow_unchanged=true`，原比较是同一个完整 image 对自身，outcome=`unchanged`；因此可向正式 `hia_adopt` 申请将这个已合格的数值 kernel 激活到全新研究 slot。该动作是库函数 slot 的局部采用，不是模型参数、交易策略或生产服务采用。

必须使用正式工具验证的 `hia_adopt`，不手工插入 slot/lease SQL。随后调用原 `service.owned_slot_leases`、`acquire`、`invoke`。原 owned API 在真正调用之前提交 pending intent，在匹配终态后提交 complete；真实 returned buffers 由服务保存，metadata 包含原 lease ID、generation、artifact、function、argument 和 termination。

这里存在真实 API，故无需改用借用式来源。上一轮 borrowed evaluation 只提供 kernel 资格及其原数据，不会被冒称为本次 owned 调用。新的 native 调用必须确实发生，得到真正的 owned SQL、原始外层 intent/done 和读回 artifacts 才能标为 `recorded_owned_receipt`。

`numeric_receipt` v1 与真实 generation 的字符串形式不兼容，现已另立 v2；其唯一表示变化是正 canonical-u64 字符串。v2 已完成 6 方法、22 次人工格式 review，0 SPD/残差/native。该格式资格不替代本次真实调用。本次 v2 接收原始记录，不先做 int 转换。

## 冻结的一次执行序列

1. 对代码、原 proto/结果/可信终态、G/b/c/λ、完整归档、依赖和旧安装身份执行 before 门。检查 v2 独立资格已成功，旧 kernel/image/Core 身份未变。
2. 将归档内完整 service 恢复到新任务目录，逐字核68项；拒绝非预期文件、符号链接、WAL/SHM、既有 slots/leases 或任意未知 owned intent。不初始化或修改原 service。
3. 由原已合格研究服务配置打开副本，核 worker/backend/catalog 和原 kernel metadata。正式 `hia_adopt` 一次、`owned.acquire` 一次。
4. 持久化固定 plan 和原始 intent，执行一次 `owned.invoke`。workspace 用已合格的0xa5填充，output用已合格8字节 marker重复159次。只允许 `ldl159_rne`，3个buffer长度固定。
5. 保存完整 response、正式 owned SQL 记录、done 和实际三个 buffer。以原 lease 及其字符串 generation 直接构造 v2 回执合同；核原 packet字节、kernel、完整 metadata、精确球/SPD/残差/gap及 after 读回。
6. 原调用明确完成时，可安全关闭该新 owner。若 pending 或终态未知，只使用原键观察/保留，不重调用、不伪造 done、不强制释放 pending lease。保存整个副本 DB 与 artifacts。
7. 对所有 frozen 原输入再核 after；新结果只有所有门都闭合时可完成。原 dtype、λ、半径、预算或结果均不因失败而调整。

## 后验数学门

实际159个输出词解码为精确有理数。独立重新分解原 `G−mI` 并要求严格正 pivot；这不是引用旧 SPD 结果来替代新核验。用原 G、原 b 和原 λ 计算

\[
S=\|\delta\|^2,\quad r=(G+\lambda I)\delta-b,\quad
\mathrm{gap}\le\lambda(R^2-S)+\|r\|^2/(m+\lambda).
\]

只有 S≤R² 才能给这个球约束 gap。没有人为 ε_gap 通过门。native内部 RN(Gii+λ) 与证书使用的精确 G+λI 区分清楚，残差会包含内部舍入的影响。数学门只对原 F64 编译二次目标成立，不能推出原任务 NDU 或三预算改善。

若 native 非零返回，要求 output 仍是原哨兵并保留 refusal；若实际 δ 超球，保留不可接受 proposal，不缩放或换 λ。无论结果如何，`decision=null`、`quality_evaluated=false`、`adoption_authority=null`、`production_eligible=false`。

## 计数与预算建议

计划1次新研究slot采用、1次 owned acquire、1次 native fixed-λ 入口；0新 compile/emit/encoding/evaluate/Core，0模型、teacher、PMF、TEST、梯度更新和 λ 搜索。原24+24 kernel资格成本单独保留，不充当本次调用成本。SPD仅成功数值返回后3个53维块，残差159行；记录各阶段 wall/CPU 与完成后的 child CPU，失败次数不能误报0。

资源拟1 CPU，512 MiB H内存限制，协调器 AS1GiB，CPU45/50秒，alarm60秒，H外限75秒，文件上限8MiB、总输出64MiB。原context仍是1GiB native子进程/60秒；不会改写它来通过新入口。外层限制可能使新资格失败，失败保留，不扩大。该预算是预声明工作上限，不是已证明的耗时保证。实际调用前仍须 root 对完整代码、协议和 exact request 单独批准。
