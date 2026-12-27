# Private archive Contents 分块修订：源码与离线功能资格待审

## 范围和依据

原大包任务的已保存阶段链在 archive_put 记录 ConnectionError，未到 archive_readback_verify 或 science_wrapper_execute；后续 FileNotFoundError 不解释首次错误。本修订没有证明 ConnectionError 根因。旧 UNKNOWN identity、ledger、原 release 和科学预算保持原样，禁止重投。

唯一生产变更是 OfficialSDKProvider.upload_private_archive。原 private.contract、完整 ZIP 长度/SHA、claim 和 destination absent 检查保留。内容只经原 bounded Contents._request 的认证 PUT 传输；认证、endpoint、owner、资源 profile、ledger 与控制消息路径不变。所有 PUT 返回后仍要通过整包 readback 长度/SHA 检查，才返回上层允许继续。

依据为 JupyterLab 官方 filebrowser/model.ts 的 CHUNK_SIZE 与 _upload 实现：https://github.com/jupyterlab/jupyterlab/blob/main/packages/filebrowser/src/model.ts 。本次读取日期2026-12-20；这是当前 main 来源，不冒称已固定该仓库 commit。小文件单次 save、多块正序与末块 -1 规则对应新实现。已安装 SDK 固定 commit d2d97794941723ab806c0f3642416691a951ec7d 的 sdk_contents.py 完整原字作为参考；其旧 upload 为整包一次 PUT/chunk=1。既有 bounded authentication/timeout/redirect/response cap 源码逐字不变。

## 请求与回执预算

每块至多1048576个解码字节。包大小不超过该值时省略 chunk；多块依序为1,2,...,n-1,-1。最后恰好整块仍用-1，不发送额外空块。每PUT一次；任何异常立即传播，不探测续传、不重试、不覆盖已有目的地、不删除未知远端前缀。

原16文件/每件4MiB/总内容8MiB/ZIP9MiB上限全不变。ZIP还包含manifest/header，所以最多9个PUT，而非8个。逐请求仍使用既有(10,30)超时；这不证明全流程总wall小于逐请求超时之和。未来真实提交的controller预算要单独冻结，科学预算不扩大。

每块复用 archive_put 的一个 ENTER 和一个 RETURN/RAISE，顺序由同一固定函数解释。原固定成功序列37行/17对/3 observation，在9块时增加16行，合计53行，小于128。容量用例以 endpoint/kernel/session 各1024字节ASCII身份构造完整53行，检查256KiB。该用例不是对任意JSON转义字符串或无限额外refresh的通用容量证明。既有sink容量失败只关闭观测，不改变原操作返回或异常；不扩128行/256KiB，不补造历史。

## 唯一待执行的12项新增资格

按冻结顺序：small953B、exact1MiB、1MiB+1、exact2MiB、9MiB边界及53行容量、首块异常、中块异常、claim变化、已有目的地、原字/hash及9MiB/8MiB上限拒绝、readback同长损坏与截短、末块提交后异常的不确定状态。

边界测试将archive视为有完整长度/hash绑定的opaque传输数据；不是有效私有ZIP解包或科学全链资格。数据由固定合成pattern生成，没有模型数据。调用实际修改后的生产方法，但不调用真实 OfficialSDKProvider 构造器；唯一外部边界由内存 Contents 请求响应代替。claim与事件校验使用固定原源。各case请求序列、块长度/hash、模拟远端前缀和阶段链在成功/失败时均保留。假事件明确位于synthetic fixture，不是生产历史。

源码冻结后只允许一次本地隔离child：CPU软5/硬6秒、wall15秒、AS256MiB、FSIZE4MiB、NOFILE64、CORE0、一核nice15。保留最早stderr标记、child PID、逐case durable started/completed、完整两流和父receipt。failfast；失败/unknown不自动重跑。不导入真实SDK或数值库，不读真实账户、不联网、不配置/注册、不运行科学。旧15/7/6/11/7资格不导入或复跑。

离线通过仅说明这些新源情形的行为。真实Colab的标准分块兼容性、认证、多块整包回读和释放，仍需后续单独批准的新无模型正常链验证。当前不宣称大包阻塞闭合，不安装新release。
