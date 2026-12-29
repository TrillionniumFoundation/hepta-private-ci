# 返回值与超时原件保全：独立维护版本

## 范围与原始发现

本目录只修复已完成研究的两处失败前缀保全缺口。基线为 main `d6fe5ded0b7c7e4f018f4d1b359e344b790a3783`；其完整原始源、协议和成功结果已原样合入研究分支 `1b4ef2c944f69a3424c37d54edf3bdf7d326160d`。`BASE_SOURCE_PINS.json` 绑定两份旧入口和三个不变依赖，`ENTRY_CHANGES.patch` 给出完整入口差异。旧目录没有修改。

ACT 旧入口在 `layer(x)` 返回后先检查 shape、finite 和 hook 数量，随后只在内存累积行记录；最终参数不变性等检查失败时，尚未落盘的本轮返回值可能丢失。WSP 旧入口用 `subprocess.run(..., capture_output=True, timeout=70)`，只在正常返回后保存 stdout/stderr；`TimeoutExpired` 分支没有保存异常携带的输出。这些是失败证据缺口，不否定原成功结果，也不证明模型、NDU 或生产故障处理已闭合。

## ACT：保存后才校验

`ACT_NOOP_V2.py` 保留原 72 次循环、模型、原输入、原有限值判断和后续比较，只在每次实际返回之后插入 `retain_then_validate`。它先创建当前行目录，持久化 `RETURNED.json`，再保存 actual 与 hook captured 的元数据和原始字节，最后写 `RETAINED.json`。上述写入完成后才调用原语义验证；验证拒绝先保存 `VALIDATION_FAILED.json` 再抛出。先前已完成行不会因后续参数检查失败而删除。

密集 CPU Tensor 使用无 dtype 转换的 byte view；不先执行有限值判断，因而 NaN payload、错误 shape 等返回仍可按原字节留存。每个返回上限 512 KiB，最多保存八个 captured 值；超限或不支持的设备/layout 会保存能够取得的元数据和完整性错误并拒绝继续，绝不把不完整原件标成完整。该边界远大于原 `[1,2]` F32 合同，但不是无限量故障转储承诺。

所有文件独占创建、flush 和 fsync；目录创建和文件写入后同步父目录。若存储本身不可写，或进程在写入完成前遭遇硬杀，尚未写出的内存仍可能丢失。本实现只对成功完成的写入给出保全语义。

新实际入口要求独立 `retention_profile` 和完整新源 pins，旧私有协议不能直接冒充新执行协议。`ACT_PROTOCOL_AMENDMENT.json` 仅给出未来新协议的精确组成规则，本次资格不生成或读取该私有协议，不加载 Torch，也不执行这份实际入口。

## WSP：异常前缀、完整捕获和终态分开

`WSP_REPLAY_V2.py` 的实际调用改用 `run_retained`，原上游命令、固定输入和保存记录的数学比较保持不变。新 helper 在启动前写 INTENT，返回句柄后写 STARTED；超时时，先把 `TimeoutExpired.stdout` 与 `.stderr` 的原 bytes 分别保存，同时记录原值是否为 None。此后才向自己拥有的 child 发送 SIGKILL，并对同一进程再次 communicate、wait。

再次 communicate 返回的是完整捕获，不与早先异常前缀拼接，避免重复输出。终态记录实际 exit code、是否超时、句柄是否已取得、是否已确认退出、管道是否完整排空以及清理错误。无法确认退出时明确记录 unknown/unconfirmed；不凭发出 kill 就声称已终止。正常的非零退出同样先保全输出再交原调用者拒绝。

helper 不新建独立 session，而继承外层监督器的进程组；固定资格外层会创建新组，并在总超时时杀整个组。helper 自身只证明所持 Popen child 的观测终态，不覆盖恶意自行脱离进程组的后代。每个 stream 上限 4 MiB；本片没有为无限输出、设备耗尽或任意操作系统故障给出完整性证明。

## 固定资格及不覆盖的部分

资格仅使用十个虚拟字节返回案例和四个短小 stdlib 子进程案例。虚拟回调在语义判断内部读回文件，确认原字节已保存；覆盖正常值、NaN payload、错误 shape、缺少/重复捕获、后续参数拒绝、序列化失败、超限、独占创建冲突和越界索引。四个进程案例为 exit 0、exit 7、写出固定非 UTF-8 bytes 后超时、exec 前置失败。

该资格不会导入两份实际入口，不读原模型或私有输入，不重复 72 个头、592 条上游记录、native 或训练。真实 Torch byte adapter 只有源审查，虚拟回调不能替代其真实后端资格。新 WSP 入口也只有源接线审查；不会把合成 child 当成上游脚本复跑。未来实际执行仍需单独固定该入口、环境、输入、输出路径及外层监督方案。

执行器随完整源一起发布后，才允许第一次资格。它使用固定 CPython 3.12.16 的 stdlib、20 秒 child deadline、从监督器设置 ENTERED 后计的 30 秒绝对外层截止点、独立进程组、零重试。30 秒包括随后准入与源码复制；超时后的 kill/wait 和完整归档另记，不把整个进程含归档的耗时保证成 30 秒。-B 明确禁止 bytecode 写入，避免 isolated 模式忽略环境变量。成功与失败都保留源码快照、journal、stdout/stderr、全部前缀、逐文件摘要和原 ZIP；32 MiB transport 门只在完整归档后检查，不通过时仍保留原档，不缩减或重做案例。

## 与结果效用的关系

本片增加的是可审计失败原件，不更改采样律、模型权重、风险预算或科学目标，也没有产生新的模型质量证据。原成功结果、已知负收益、有限 law 范围和成本口径全部继续有效。关于 159 F64 字与预算精确来源的文字修正另见独立 addendum；原 Fraction 完全不变。
