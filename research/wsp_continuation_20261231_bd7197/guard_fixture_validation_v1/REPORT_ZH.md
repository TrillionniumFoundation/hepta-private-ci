# Frozen-source loader：独立纯导入夹具验证

## 结果

本夹具真实外部退出码为 0。新建四模块玩具包的两个对照中，标准 CPython 加载器出现 4 次被 guard 拒绝的 .pyc 读取探测；仅从冻结源码加载的实现出现 0 次拒读。两边都在安装 toy guard 后读取 4 个绑定源文件，最终 VALUE 均为 3，拒写数均为 0，也没有产生 .pyc 文件。

基线实际记录的路径为 __pycache__ 下的 __init__、verify、contract、admission 四个 cpython-312.pyc 文件。这是**新玩具夹具的实际轨迹**；不能据此补写旧 v5 未保存的四个历史路径。

| 内容 | 原字身份 |
|---|---|
| SOURCE_FREEZE.json | SHA-256 f1be3b2b22a852e01fdd48ddeda0f36595893ad0eeb0cd531b60a7c6e034d6a0 |
| RESULT.json | SHA-256 5948960f68d1652481243422952384b187539176ba2cf2fbdfb0e9d3e3039445 |
| POST_EXECUTION_READBACK.json | SHA-256 4bb84419278a955ac6cda7c31ca65a689feccc4a709393c104b90433a4b4d148 |
| frozen_source_loader.py | SHA-256 b8afb5ccd6f0f36e0e496c5447511732105772724d290d7abb19f89bdab44096 |
| import_mechanism_fixture.py | SHA-256 0013a3f73fd2c1144db8d2d15ed1e8f67ff416435135fd9f4041d439cc68de68 |

## 范围与控制

没有导入 NumPy、SciPy、模型、Python random 或 secrets，未调用 numerical reference、读出验证、历史重放、bootstrap 或显式 RNG API。夹具为这些数值/RNG 模块设置拒绝导入检查，并在结尾验证未出现；同时拒绝子进程和网络。进程初始化的 OS 熵未做仪表化，不能将“显式 RNG API 为 0”扩大成整个操作系统没有随机行为。

该次执行使用固定排他目录，替换了旧未执行草稿中的 TemporaryDirectory，保留全部玩具源码。源文件在执行前编译检查、冻结，执行后逐 SHA 读回一致。资源上限为 1 CPU、128 MiB 地址空间、10/11 秒 CPU，外部 GNU timeout 为 20 秒及 2 秒失败清理宽限。RESULT 的 elapsed_inside_main_seconds 只表示 main 内部时间，不是包含解释器启动的性能基准。

仅源加载器保持原 open guard，读取明确绑定的规范路径，核完整 SHA-256 后以 assertions 开启和 dont_inherit=True 编译；不开放 .pyc 或未知文件权限。已导入的目标包及未注册子模块会被拒绝。此夹具验证了玩具导入机制与源码语义一致性，没有把修复安装进旧 v5，也没有宣称任意插件的 OS 级沙箱安全。

## 保留的准备失败

第一次 metadata 准备遇到 ENOSPC，留下的 0 字节 SOURCE_FREEZE 已以 SOURCE_FREEZE.preparation_attempt_1.failed-empty.json 原样保留，原外部 exit 1 也写入 EXTERNAL_OBSERVATIONS.json。随后仅将本任务的 31 个、298300 字节重复源缓存逐字核对后移到 /tmp；它们不属于 v5 的任何 92 个绑定路径，另有完整原源与 Library 副本。第二次 metadata 准备和唯一实际夹具运行均退出 0。缓存迁移清单随此目录保存。

这次执行不增加原面板的任何科学计算，不修改旧 v5 的 failed 终态。旧 v5 的数值证据资格、完整归档资格和 shadow 准入继续由各自独立审查控制。
