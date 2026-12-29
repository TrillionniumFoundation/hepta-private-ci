# 旧 J 两作用域只读分解：执行协议

## 固定身份

新 key 为 `ndu-iterative-J-two-scope-accounting-29c21622-v1`，安装到 `/data/HeptaRuntimeTasks/ndu-iterative-J-two-scope-accounting-29c21622-v1/source_package`。唯一入口是 `ENTRY.py`，唯一科学数据来源是旧 data20e producer 的完整原 ZIP。输出为该新 root 的 `first_saved_v1`。任何失败保留已落盘前缀；不覆盖、自动重试或复用失败目录。

完整 R2 dependency 原字拷贝到 `dependencies/reader_R2`，MF 为 `b3a33972c94e74f3f595f35921cec7b86735196964e4ea19b58de1df8aac755d`。它提供 inert graph/word/retention 解码、Archive 和 Writer 等基础设施。不会调用 R2 的 `run_saved.main`、`iwr_pipeline.verify`、objective 或 generation 全检查流程，也不会导入 producer 科学模块。`iwr_native.saved_primal` 仅检查原 tuple ABI。

R2 已启动 job `1a2bfe0fc6c-49c7-10bd5` 的原 formal request 为 1018 字节、SHA256 `ab361c782ce16a806c6458fbb7b889d349cbddbdb840c135ab2ed01019c8861f`；原 INPUT 为 3075 字节、SHA256 `d409f38e711e4d345ea5fec222367fe171ed2dc9ff77d488e4306e5628752358`。这两个固定身份不是终态成功。输入模板中的 receipt/archive/normal status 必须由 root 在实际结束后填写。

## 接纳顺序

1. 完整校验自身源和完整 R2 源；确认固定 namespace、磁盘余量及只读任务预算。
2. 全读 root INPUT 和 review；核对与 input identity 绑定的显式 review flags。模板 false 不能被控制脚本自动改 true。
3. 读取 R2 原 receipt、完整 Archive report，以及 request/start/status/logs 原始字节。只接受冻结的直接 `/usr/bin/python3 ... run_saved.py` 形态，不能插入或省略 wrapper、参数、环境或资源字段。
4. 要求实际 R2 authoritative terminal 为 succeeded/exit 0、完整 durable stdout/stderr、无截断、无 timeout/cancel/retry，完整 stdout 逐字等于原 receipt 的既定序列化。
5. R2 ZIP 每个成员重新完成 SHA/CRC/EOF 校验。要求其原 RESULT 确实是 b3a339 对 data20e、原 ca4dff ZIP、旧唯一 current/trial、原 HOLD 的完整 typed/causal 成功结果，source before/after 一致。
6. 从该 R2 ZIP 内取得原 producer report/receipt，再重读旧 producer ZIP 的全部 29,130 个成员。固定 archive pin、RESULT pin、绑定、owner pin、旧 1/16 proposal、计数与停止原因都必须相同。
7. 每个作用域使用冻结 `Retained` 的惰性数据解码，只读取既定 source label。完整 R2 通过作为 typed/causal 前提，当前工具不会声称自己再次全审了所有原图。
8. 输出两个 scope literal、两个 source map，以及一个 `ACCOUNTING.json`。所有代数恒等式使用原 finite F64 字的精确有理解释或原 Fraction，逐项闭合；没有任何新 CE/C0/codec/native/target/梯度运算。
9. 两个原 ZIP 稳定关闭，全部输入和两个源再次完整检查，写 PROCESS、完整输出 ZIP、Archive report 和 receipt。主线只有在该实际 normal、完整输出与 source map 被根审后才能引用其数字为已完成分解。

## 有界资源和基数

work 1800 秒、closing 300 秒、absolute 2100 秒、formal normal 2400 秒；CPU soft/hard 1800/2100 秒；地址空间 3 GiB；单 CPU quota=100，nice=15，磁盘 reserve 1 GiB。上述是上限，不是人为等待时长。

原 producer ZIP 固定 207,359,477 字节；R2 ZIP 最大 2 GiB；完整 source 最大 16 MiB；单原始 metadata 最大 16 MiB；输出累计最大 64 MiB、128 文件；每 scope literal 最大 4 MiB，source map 最大 1 MiB；每 scope 至多 256 个选中 entry。原 R2 惰性 CAS cache 最多 96 MiB、selected value cache 6 项；不增长它们。

固定基数为两作用域，8 对 native scalar、18 对 hard terminal、47 对 CE cell、72 对 payload descriptor。每 scope 47 cells 包括 32 个 H event、10 个 action 和 5 个 context。解析存储字会物化原 inert 对象，不会创建 live tape、native context 或重新生成新媒体。

## root 需要的操作

先根审活跃源及独立 R2 dependency identity，再使用外部 delivery 中冻结的安装正式请求。source 内只有 `controls/BUILD_REQUEST.py` metadata finalizer，无可自行启动实验的安装逻辑。

R2 实际成功后，把真实 archive/report/receipt descriptor 与四份完整 normal 原件填进 `templates/INPUT.template.json`；把真实 root 审查记录填入 review，显式标记对应判断。以固定 `/usr/bin/python3 -I -B -S` 执行冻结 metadata finalizer 可产出新 INPUT 与完整 NORMAL_REQUEST。它只写 metadata，不运行 extractor，不制造 actual success。

全部 actual、独立 peer/root 通过仍应在 delivery handoff 单独记录。不要把当前源冻结/AST 通过视作 extractor 完成，也不要用本分解改变旧 owner 或原 HOLD。
