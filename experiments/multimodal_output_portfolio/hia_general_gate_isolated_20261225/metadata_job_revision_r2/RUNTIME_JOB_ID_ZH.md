# r2：保留官方任务身份，继续拒绝所有 HIA 选择变量

## 已确认的旧失败

原完整候选 packet 为 e91802606920df1aee5c9b16aeff4f0367765db2，
源清单 SHA256 为 616f394b4f432b99a995b1a213ae7208b6cb0d605024279ac2ddcf257ed15e81。
其实际出版 commit c2bf1203038394d70afa1b2cdbef83114a62dc55 和首个 metadata job
1a2b0463290-d253-2b7e0 不被改写。正常 h 直接观察到该 job exit 1、stdout830 B、
stderr0 B，持久完整且未截断。外层报告 capture failed；根已核的内层失败位于
全 HEPTA_* 拒绝处、任何 Git/Z3 之前。独立 names-only job 1a2b04790ad-d253-2b811
只报告一个名称 HEPTA_RUNTIME_JOB_ID，不读取变量值，未修改环境。

这是元数据选择条件过宽，不是 profile/证明失败。旧源、失败及首尝试身份均须保留。
本修订不重跑旧科学，没有新环境锁或通过结果。

## 官方来源和被保留的边界

固定 hepta-runtime@4e0225bf4d426743ee800189d326e4d68fed0a59：

- src/mcp/runtime/jobs.rs，Git blob ea8699e69bb654988a78eb70e4a04bd4e2ac4aaa：
  launcher 复制自身环境，合入允许的请求环境后，强制赋值 HEPTA_RUNTIME_JOB_ID=req.job_id。
  它随后单独处理 HEPTA_RUNTIME_ENGINE_SCRATCH；本片不取得或改变该所有权。
- src/bin/jobctl.rs，Git blob 66324152ecc631c9502724629337b4abcb189d6e：
  Command 构造同样在请求环境之后强制赋予该 job ID，并独立处理 scratch binding。
- next_job_id 使用 u128 毫秒、u32 PID、AtomicU64 序号的三个小写十六进制段。
  本片接受的格式上界因此为32/8/16位，不推测 UUID 或允许任意控制字符。

runtime_job_identity.observe_job 首先只读名称列表。任何其他 HEPTA_* 名称均拒绝，
包括空值的 selector、HEPTA_RUNTIME_ENGINE_SCRATCH 和将来新增的未知名称。
拒绝发生在读取任何 HEPTA_* 值之前。只有该名称唯一合法时，才读取 job ID，
验证固定格式并保存。非 HEPTA 名称的值完全不由此 helper 读取。

这里不 unset、delete、env_clear、替换 HEPTA 值，也不创建新的 runtime owner。
outer 对子进程原样继承当前环境，只维持旧有线程数和 PYTHONDONTWRITEBYTECODE 设置。
真实启动权、host绑定和最终状态仍由正常 h 及根独立核验。
公开 job ID 是关联数据，不是认证令牌；相等关系不对恶意环境所有者提供认证证明。

## 两种不同的身份，不能错误合一

环境 capture 与科学 qualification 是两次独立正常作业，通常有不同的 job ID：

1. capture 先保存 RUNTIME_JOB_BEFORE，收集原有 Python/Git/GNU ld/Z3 metadata，
   在 finally 保存 RUNTIME_JOB_AFTER 并要求相同。仅成功后写 environment.v2 锁。
   锁中的 capture_runtime_job 保存这一历史 before/after 对。
2. 每个后来启动的 outer 在进入依赖准入前保存自己的 current job。
   runtime_identity 检查当前 allowlist、固定Python/Z3/tool身份及自身入口/出口不变，
   但不要求 current ID 等于锁里的历史 capture ID。
3. Popen 前同时核对当前 os.environ 与拟继承 env 的 job ID。子进程收到明确的
   expected ID，实际读取自身环境比对；不能用参数覆盖真实变量。
4. child 的 ADMISSION、科学结束记录、RESULT 和最终 PROCESS 保留同一 current ID。
   outer 对实际 child exit、所有原件和这些身份逐项核对后，才能认定 inner_passed。
   outer finally 还独立尝试保存自身 AFTER；任何身份/保全错误使最终 passed 为 false。

若依赖读取或 metadata version 命令失败，capture finally 仍尝试写 AFTER。
若 AFTER 的环境本身不再合法，helper 不读取被拒变量值，异常由调用方原 streams 保留；
不能据此声称取得成功锁。硬杀、磁盘失败或进程外恶意修改不被此字面关联合同消除。

## 纯 mapping 固定资格

独立计划16例、4接受/12拒绝，已允许 job 值读取预期16次：
单一合法ID、无关 opaque 值不读取、同次 before/after、历史capture与current分开；
缺失、live scratch、其他selector、空值、非字符串、大小写/长度/段数错误、
中途更换/删除/新增selector、伪造保留记录。每例返回或错误先保存再断言。
所有 Mapping 对象均只读，未访问真实 os.environ，不调用Hepta、Z3、SMT、ELF或模型。
这只是预先写定的计划，尚未执行。正式 host 限额10秒/256MiB/nice15/100%CPU，
无自动重试；根需先发布新源并给单独授权。

## 数学与资源未变

两overlay与原HIA/整数参考/矩阵保持原字。7工件、35正义务、3负证明、1152原生、
15结构拒绝、24host拒绝，以及child/outer/CPU/内存/原件上限都不变。
原源码的 source manifest 和当前 r2 source manifest 必须分开。
新的锁还必须绑定 r2 SHA；不得拿旧 source lock 或仅替换环境字段冒充新的metadata执行。
当前仍未定位并验收 efc259 checkout 与所需实际 Z3 4.15.4.0 Python。
