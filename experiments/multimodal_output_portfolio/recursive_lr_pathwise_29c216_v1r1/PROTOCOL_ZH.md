# 固定九组 LR/pathwise 纯代数资格协议

## 状态和目的

SOURCE_ONLY，作者执行数0；仅AST/compile与元数据检查。根审阅并补manifest SHA后可单独执行一次。它是新的纯数学运行，不称“零科学只读”，不追认任何旧native/codec/encoder执行。

目标是有限概率/隐式式的完整链式代数与拒绝门。非零指数质量用有理t_i作exact输入，符号v_i=−log(t_i)/η，不实际算exp/log。真实有理C0 primal只用z=0、tanh(0)=0，非零tanh/root forward未资格。

## 固定矩阵

| 组 | 固定输入和比较 | 命名请求 |
|---|---|---:|
| Q01 | w=(1,2,3),t=(1/2,1/4,3/4),η=4,seed=3/2；商微分对weight+payoff链 | 2 |
| Q02 | w=(2,3),v=(0,0)；raw/normalized质量、双normalization路径、ηbar=0 | 4 |
| Q03 | q=(0,log3/4),η=4,α=4/8；共享q双路及负分量 | 5 |
| Q04 | y=1/4,ρ=1/4,κ=1/2,A=1/8,u±=41/128,z=0；有理隐式根/费用bar | 3 |
| Q05 | w=(3,2),x=(−1/2,2),u=(−1/4,1/2)；全部weight/increment/child方向 | 2 |
| Q06 | p=1/5,x=(−1/2,2),dx/dp=(−25/16,−25/4)；固定span与总p链 | 3 |
| Q07 | 5 actions、4对事件、9个t、η=4；纯CE嵌套/平铺质量及law链 | 11 |
| Q08 | π=(1/2,1/2),t=(1,1/3),score=(−1,+1),η=1；1/2样本比值偏差全枚举 | 2 |
| Q09 | 一份synthetic law声明及8类固定拒绝 | 10 |

共42命名request，34成功return和8预期failure，共84完整journal frame；含每组一个complete返回，不是42次独立科学实验。32个固定布尔断言。输入/API返回/complete结果先durable，再断言该组。

八拒绝固定为float、零权重、η0、重复increment、非零score均值、重复支持、移动支持、企图微分greedy codec。非预期错误首错停止，不改配数。Q08穷举全部有限样本历史，不调用随机源；Q07不含C0。

`chain_vectors`是源级共享路径接口；不另运行大参数Jacobian或encoder。Q03核同q两路代数，不代表所有后端共享梯度积累已资格。

## 入口和隔离

```text
python -I -B -S SOURCE/source/run_qualification.py --source-sha MANIFEST_SHA256 --output NEW_ABSOLUTE_DIRECTORY
```

runner先核全部源身份，再显式加入自己的source目录并只导入本包三个模块。无NumPy/模型/native/网络/target/codec/子进程/GPU依赖。输出create-only，父目录已存在。

root另绑定source/normal/一次运行身份；本包没有global-first-run不存在断言。原件与协议是新独立profile，不改任何既有科学包。

## 资源和体积

单进程work40s、close10s、绝对total50s；root normal建议60s。work handler先锁定并武装 `min(entry+50,expiry+10)` hard exit，再raise；finally不延长。关闭截止不可捕获，不允许ZIP unwind继续重I/O。

V1R1 仅修 LR-B01：同一已固定 closing deadline 保持武装至最终 stdout 完整 print+flush，并在其前后各检查一次，随后直接 `os._exit(0/1)`。正常退出不撤销 timer，也不把解释器清理置于截止保护之外。若 stdout 阻塞或截止到达，仍由原 handler 非零硬退出；不补做新档或新 receipt。新 request namespace 为 `ndu-recursive-lr-exact-nine-29c21622-v1r1`，原 V1 不执行、不覆盖。

CPU soft25/hard30s、AS256MiB、RLIMIT_FSIZE10MiB、输出分区free≥64MiB。SIGXCPU默认终止；CPU/wall/storage截止只保证已有durable前缀，不保证完整receipt/ZIP。

每frame≤65536B、最多84：84×65536=5,505,024B，小于6MiB journal门。单control≤512KiB，归档前≤16文件，raw总≤8MiB。ZIP_STORED≤10MiB，不以压缩率作预算。超门失败，不裁剪返回。

正常输出体积是≤8MiB原件+≤10MiB档+≤512KiB外置receipt；source bundle另在静态元数据测量。64MiB现场free门覆盖这两份证据及有限写入余量，不把文件体积冒作RSS界。归档不含随后绑定其SHA的最终receipt，避免自引用。

通用有理接口每输入/helper返回≤4096位；临时乘加可短暂更大，返回越门拒绝。support≤16、vector≤16255、共享路径≤64。本固定矩阵最大support9，方向维数≤3，sample history≤4；预定静态循环的基本小整数/Fraction算术保守上界20,000次，不是实际CPU测量。CPU/AS硬门始终有效。

## 完整保全

request先写/flush/fsync，成功返回或异常类型/消息紧接着独立写/fsync；目录项同步。基本Fraction helper不另建第二journal，其公开API返回与参考结果在group complete内完整保存。

JSON显式区分Fraction、tuple、list；metadata时间和Q09非法float请求用有限little-endian F64字tag保留，不把它作为合格数学输入。

正常关闭保存SOURCE_BEFORE/AFTER、REQUEST、CALLS、RESULT或ERROR、PROCESS；ZIP完整核成员、CRC、EOF和SHA，再写外置RECEIPT。硬终止时保留normal原始退出及已有前缀，不补造return/receipt。

成功门为42/34/8/84实际计数、全部32断言、源前后同字、完整档读回及无关闭错误。任何失败不自动加精度、换输入/断言或重跑。

## 解释边界

通过只支持有限有理恒等式与拒绝语义。不支持非零transcendental primal已包含、真实sampler无偏、hard codec梯度、完整encoder训练、新目标泛化或训练收益。实际接线还需同点输入/输出/handle/law/费用完整准入。
