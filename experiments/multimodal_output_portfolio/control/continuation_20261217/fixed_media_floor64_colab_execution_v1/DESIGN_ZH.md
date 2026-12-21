# floor64 官方私有输入载体：作者静态说明

本包只新增云入口，不修改已经冻结并独立审阅的 fixed_media_probe.py、INPUT.json 或原 PROCESS。新 request 名为 ndu-fixed-media-floor-probe-colab-v1。旧 UNKNOWN 作业完全不访问、不重放。作者 T 仅写文本/核元数据；ROOT 独立审阅并唯一 plan/execute。

## 唯一源码入口和身份

入口读取 ROOT 已确认的官方环境变量 HEPTA_PRIVATE_INPUT_ROOT 和 HEPTA_PRIVATE_INPUT_ATTESTATION。前者必须是规范绝对 inputs 目录；后者必须是其同父 work 内的规范普通文件。七件实际消费文件逐一核完整 bytes/SHA256/Git。它不把整个目录库存误当七件闭包，也不解析或执行 attestation 内的任何指令。

工作目录切到 work，原报告子目录和三个平面输出名必须不存在。只有通过该新命名空间准入并真正尝试 source runpy 的目录，才允许提供原报告前缀。原子式创建原报告目录仍由原源码负责；wrapper 不事先创建它。

sys.argv 固定为实际源码绝对路径、--input、实际 INPUT 绝对路径及原 SHA。runpy.run_path(actual_path, run_name="__main__") 只有一处、一次调用。因此 __file__ 仍指向原27930 B源码，原自检不会意外检查本wrapper。调用前后不覆盖源码BOOT时钟、数学常量、菜单、参数或门。捕获并保存原SystemExit；非SystemExit异常单独记录，不伪称源码已正常exit1。

只用Linux CPython3.10–3.14标准库，无Torch、NumPy、SciPy、下载、网络、子进程或新线程。从当前真实affinity中选最小CPU并设置、核验单CPU，不把过往CPU5观察当成当前绑定。

## 原科学限制及运输限额

同一进程一开始降低CPU软/硬限至11/12秒、AS512MiB、单文件4MiB；若继承限制更低只保留更低值。原source再次lower_limit仍不会放松。CPU硬限按整个进程累计，包含wrapper和复制；源码返回后不尝试恢复更高硬限。

原source仍使用自己的8CPU/12wall工作及10CPU/18wall出版。新wrapper从自身最早BOOT记录总计11CPU、24wall协作限，其中源码进入前准入墙钟不得超过4秒。源码返回后按wrapper原绝对24秒截止恢复剩余timer，绝不重新发给24秒。

必须准确保留一个边界：source的configure会重设ITIMER_REAL为其自身剩余18秒，runpy读取/装载延迟不是零的定理。因此24秒是wrapper协作/成功验收包络，不能单凭该入口声称源码内部所有时刻都有独立24秒硬墙钟监视器。ROOT须保留官方外层至多60秒watchdog；若必须更紧的全入口硬截止，应在官方dispatcher绑定，不用猴子补丁替换source的signal/time函数。成功路径在复制与carrier出版前后继续检查原24秒包络；超过就失败，不能把延迟隐藏成成功。

wrapper总读取另有24MiB帽，覆盖最多4MiB attestation、七件约1.3MiB输入、两原件及复制后全字节读回。它不挪用原source的16MiB读取计数。三个flat artifacts最大合计8MiB+64KiB，连原报告副本的工作目录最多16MiB+64KiB（不含inputs/attestation）；ROOT必须在plan前确认当前官方artifact总额相容，不能将4MiB单件限制误当总额。

## 平面传输和失败

正常时原OUTCOME、MANIFEST逐字复制为FLOOR_OUTCOME.json、FLOOR_MANIFEST.json，并完整读回相等；原manifest里的OUTCOME.json名字不重写。FLOOR_CARRIER.json明确记录原名与别名映射、哈希、原退出码、资源观察和时钟范围。

wrapper只检查出版元数据：原manifest必须完整，绑定原INPUT/source、完整OUTCOME字节与原退出码；不解析case分数、不重算上界、不重选坐标、不改变科学pass/negative含义。源码exit0却缺原件或manifest不一致，只能是载体接收失败。

源码非零则最终仍非零，原件有几件便保留几件；缺失的OUTCOME/MANIFEST不伪造。硬杀、截止耗尽或新namespace尚未确认时，carrier也可能不存在。官方固定artifact收集在这种早期失败下可能另报missing artifact，ROOT应保留真实外部终态及已有前缀，不能据三个预声明名字假定三件都产生。建议artifact参数按carrier、outcome、manifest排序，但本包不假设官方收集器一定保证部分上传。

这是控制层新增文件，不是对作者自己实现的“独立peer通过”。源码、合同和元数据正常Git保全后交ROOT全文审阅；作者零执行、零import/AST/compile、零H、零ref。
