# CE Colab 环境准入：可审请求，尚未执行

## 实际当前事实

本 lane 没有新 evaluate、plan、allocation 或 execute。event 的 2026-12-18 15:06:36 UTC 普通 Colab T4 查询已显示 qiqian ready/authenticated/eligible/profile_binding_ready=true、active_runtime_count=0、无 blocker；原 stdout blob c0bb754d284cae65ab1c35da6e51ab2de5bd4352。它不保证实际分配，也未报告 kernel 的 Python/mpmath。Kaggle 三账户 HTTP_ERROR 原 stdout blob 3e8a54bdda42de4bc4312d7f285386f9d5ad8b38。两条原请求在 75f31d1b2dc01406200dadd6a4ffcc911edf5615。这里不再做独立 evaluate；普通 plan 自带其必要的资格核对。

本次只读当前 entry/remote_runner/resource_profiles 的三文件请求 962f19d194e596101b66a17d27e2d6ab0585658b 返回原始错误 6cfc83c0e805977f7d49aa6b4474be007d1c604f，只有“multi-file read could not complete”，无具体根因。不能据此认定资源忙、认证失败、源码改变或已分配。已保存此前实际安装源；当前字节相等尚未重新确认。

## 已审阅的正常接口

已保全的 router 源 7b440647992d6a19747b72552a3be602a9542584 支持 plan 的 cpu/T4 两种 accelerator。plan 冻结 UTF-8 源字节与 request intent，source 上限 262144 B，至多 32 指定产物；execute 才进行任务专属 allocation/bind/submit/run。使用同一 request-id 的 inspect/collect；未知效果不自动重放。来源：af9c6f4cac7cdd53eab583ffe0f77c137e339eea 的 colab_cpu_interface_20261218 原始帮助及安装源。

remote_runner 原件 c0f712d8144b0636fa3924c79a3f211635e5d627 使用 kernel sys.executable 启动普通子进程，设置 RLIMIT_FSIZE，再执行任务代码。默认每文件 32 MiB、stdout/stderr 8 MiB，不在该层固定 Python 补丁版本、mpmath、RLIMIT_CPU 或 RLIMIT_AS。此小任务的 7.8 KiB source/少量 JSON 不受先前 1.316 GB MUNI checkpoint staging 冲突影响；没有改变资源 profile 或限制。该接口不提供已观察到的独立 Colab 大输入 upload/mount；T4 支持不证明大模型资产准入。

## 一次非科学 qualification

REQUESTS.prepared.json 给出了完整源创建、哈希回读、plan/execute/inspect/collect 的精确参数。源 091c591a0ba5312f0c901619a55e53af586e36b5 的 SHA256 是 80ceffa262d29987932bc73420b62e5fa1aca9a9e2adb43085cf962731f6d00a。拟用正常 Colab CPU；CPU eligibility 由 plan 在本次身份内核查，不把 T4 的 ready 直接写作 CPU 已分配。

ENVIRONMENT.py 只启动一个干净 Python 子进程，读取实际 Python、mpmath distribution metadata、mpmath 现有 .py 文件哈希、二进制浮点平台事实和实际 limit 回读；不 import mpmath、不 import CE、不读内容/模型、不安装包。mpmath 只读取其 metadata 列出的相对 .py 路径，最多 256 文件/4 MiB。对子进程设置 CPU 60 秒、AS 536870912 B；qualification 子进程最多运行 20 秒，普通任务 wall 90 秒。输出区 create-only；完整 stdout/stderr、source、CLAIM、ENVIRONMENT、QUALIFICATION 六项保留。CPU/AS 约束只覆盖该子进程，不把 controller 内存或 kernel 解释器占用说成科学子进程费用。

plan/execute 请求本身是 controller 管理进程，120/660 秒等外限容纳正常分配、submit、回执；不放宽科学 90 秒/CPU60/AS512MiB 的内限。无安装、切账号、清锁、改 quota；原件未知时只沿同一身份 inspect。collect 成功还须检查正常 release 回执。

## CE 科学版本的边界

冻结 source 3ec75bf1bf7237bfc2be7708b7ca17eeff8a2a2b 的 verify.py 自身要求 PROTOCOL.json 的 Python/mpmath 值，原 protocol SHA256 482a63e46b53fe3a3660971c809698535d64ebfefc0f357408535c509f47bcac，要求 Python3.12.16/mpmath1.3.0；RUN_ONCE.py 还固定 primary 绝对解释器路径。因此不在 Colab 直接调用或暗改原 RUN_ONCE.py。

若实际版本恰好满足，可另冻结明确的 Colab 外层，只改变解释器/工作目录定位，科学 source 与旧 protocol 完全不动。若实际 Python 补丁版本不同，按 root 指示单独形成 environment-qualification 版本：保留原 protocol 文件，新增 protocol 只显式改环境字段并加入派生关系；872 cases、70位 reference、2e-12 容差、全部源哈希与输出计数不变。版本差异必须在结果名称/receipt 中写明，不能称旧 primary run 或通过修改 platform 返回值绕过检查。两种情况都需观察 qualification 后冻结精确 wrapper/source bundle，再进行一次科学派发；本包不包含科学派发授权。

实际科学 run 开始仍需重新比对同一源码和已冻结 runtime/package 文件绑定。qualification 只证明此次记录的环境能施加这些限制，不保证未来另一个 runtime 自动相同，不证明 872 测试已经通过。
