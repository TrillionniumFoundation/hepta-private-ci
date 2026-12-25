# maps 失败前诊断修订 V1（SOURCE ONLY）

## 固定依据与单一变化

父科学发布为 5c878bb206630f6e823552dce36a9b33e91d619f；原 loaded_closure.py 为 578 行、34026 B、SHA256 e5f0c5148b0881b2ba65e219fab3953de625e68b53962cb8c9d7d98cab4ef24d。原 provider a25aab58-b892-4033-9daa-028157cb3f42 实际退出 1，完整319原件已保存。它只证明 maps 的某绝对路径以“ (deleted)”结尾；未保存实际路径，不能追认其来源。

本候选只修改 LoadedClosure 的 maps 观察及诊断：新增 maps_snapshots/maps_rejections，原其他分发准入、jieba、Torch alias、Google namespace、native版本、设备4路径、HTTP/文件/期限规则均保留。原 worker/launcher/输入/模型不改，不启动任何 provider 动作。

## 读取、保存、拒绝顺序

1. 原模块快照与模块循环成功后，开始 maps 观察，显式记 module_loop_completed=true。独立调用此内部方法只适用于资格夹具，不代表真实模块闭包。
2. 仅打开原本已读取的 /proc/self/maps，使用二进制有界 read(8 MiB+1)。不解析或打开其中的文件目标。
3. 长度超过8 MiB立即拒绝；只记录 observed_bytes 下界与 read_complete=false，不声称持有完整 maps，不把前缀当全文件。读取异常也记录缺失范围。
4. 范围内的完整原字节先交原 _write_diagnostic/write_new 写入 label.maps.raw；flush/fsync 返回后标 persisted=true，保存长度/SHA。然后才 UTF-8 解码、逐行解析及执行原拒绝判断。不能把多次读取或模块/maps两次快照称作原子快照。
5. 仍以 split(maxsplit=5)、len==6、绝对路径筛选；仍原样拒绝尾部“ (deleted)”。不删除后缀、不 resolve 被拒路径，不允许 /tmp、memfd、未知设备或任意已删除文件。
6. 仍至多1024个不同映射文件。每个普通路径走原 _loaded；/dev 路径走原 _device。额外 context 只补记录，不改所有权或文件身份决策。
7. 失败记录含阶段、行号、去行尾文本、6字段、原始路径、可得的 resolved_path、首条对应行、模块与 maps 快照身份。原始 maps 同时保留完整行尾字节；缺失字段为 null，不猜测。
8. 保存失败仍抛原异常；记录异常不覆盖首错，永久追加 diagnostic_errors。已有部分文件与预留字节不回滚、不重试、不换名覆盖。worker原 finally/Owner仍收尾；本补丁不声称在磁盘或进程被强制终止时可以保证所有文件落盘。

## 原资源合同

每份观察仍≤8 MiB、全部观察/诊断合计仍≤32 MiB；新原始 maps 与失败记录计入同一个计数，没有额外豁免。所有原 setup/运行/Owner期限与provider128 MiB单文件限制不改。若新增完整记录占满原预算，必须失败，不能删日志通过。没有改动本次实际已失败的原源码、RESULT或清单。

## 资格预声明：16 cases / 64 checks

每例固定四类命名检查：结果/原始快照/首错详情/路由与锁存。3接受、13拒绝；调用 _observe_maps 共16次，其中2次经完整 observe 入口（空模块夹具）进入。所有 fixtures 是预声明字节，实际 /proc/self/maps 读取0，外网0，模型0。

|例|固定目的|
|---|---|
|empty|完整 observe 接受空 maps，保存模块/原始 maps/观察三件|
|deleted_first|完整 observe 拒绝首行deleted，未产生通过观察|
|ordinary_duplicate|相同有空格路径聚合两段；伪映射/短行维持父跳过语义|
|declared_device|只验证设备分支路由；设备函数为明确 trace stub，不核真实设备|
|deleted_later / deleted_space|前置合法行及空格路径不掩盖deleted拒绝；没有提前调用目标验证|
|unowned_file / undeclared_device|原文件/设备处理器的合成拒绝保持，不把stub当真实来源资格|
|read_failure / invalid_utf8|读取错误和完整原字节落盘后的解码错误均保留|
|raw_cap / mapping_cap|8 MiB+1及1025个不同映射的固定拒绝|
|snapshot_io / rejection_io|保存部分原始快照的I/O错误、写拒绝记录的次级错误分别保留首错|
|total_budget / existing_output|原32 MiB预留耗尽拒绝，不覆盖既有maps文件|

资格只 AST 提取固定候选8个方法以及父 require/write_new；不执行其模块顶层导入、不导入Torch。_loaded/_device 是保存调用的明确测试桩；所有未改生产方法以AST和父字节核同，不能把16例写成真实加载闭包/ABI通过。父 stdlib/runtime 身份表原样复用，实际执行前后逐字核；CPython3.14.4 -I -S -B，独立新空 pycache，100s内部/120s H、512 MiB、CPU100%、输出16 MiB末次检查（不是实时写入系统限额）。

资格和后继完整profile均须由根代理完成发布/回读后派发。当前只落源、AST与身份；不执行资格、模型或新的资源分配。实际cloud仍为原CPython3.13.18/T4合同，不能由本地3.14夹具推定通过。
