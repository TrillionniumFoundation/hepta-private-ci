# Pocket4 配置最小正文投影 B0：原失败与可复核局部事实

## 结论

原事件 `wsp0b80-pocket4-config-projection-v1` 只执行一次，H job `1a29c378573-d253-7f75` 的持久终态为 **FAILED / exit 1**。8份约定正文均已读取并摘要绑定，总计2650字节；7份局部白名单投影完成，主fragment被严格字面子集拒绝，原因码 `LITERAL_SYNTAX_UNSUPPORTED`。这不是生产配置错误的判定，也不是 collector 恢复。没有重跑探针、放宽原语法或修改生产状态。

随后只检查本地此前已经保存的517字节 service 源。其 SHA256 与 B0 刚读取的 fragment 完全相同：`ec505dd42f21d843740e11c1b25e3f80067f97fb4ab8971420aecfd131da2e32`。该原文的 ExecStart 与 EnvironmentFile 使用 `%h`；冻结 probe 的 `literal_words` 明确拒绝任意 `%`。这闭合了本次**严格解析子集拒绝**的来源，无需再次现场读取或执行解析器。它不把原 FAILED 改成 PASS，也不证明当前 service 环境已经完成 systemd 展开。

## 已观察、仍未观察

B0 观察时刻为2026年12月22日00:26:55（纽约；原 UTC 05:26:55.461151）。scope 是 configured-source projection，未读取 `/proc` 或当前进程环境，未做 systemctl 调用。因此不声称这些文本就是历史 exit6 时的输入，也不声称本时刻仍是此前 A 观察的 activating/auto-restart/MainPID0。跨文件优先级与最终有效环境仍未推断。

|项目|保存结果|解释范围|
|---|---|---|
|8个正文文件|全部读取、每份 size/SHA、同fd metadata稳定|固定端点本次读取身份，不是多文件原子快照|
|主fragment|严格投影失败|保留原失败；既存同字源解释 `%h` 被拒|
|6个drop-in|全部局部投影完成|各文件本地文本，不自动合成为有效环境|
|execution environment|局部白名单投影完成|敏感值和其值hash均不导出|
|具体 catchup INVALID 分支|未确定|没有读取 OMS/state/HFX/journal 正文|
|真实 future 数据|本事件不产生样本|不能把别的已封存 WATCH226 计作本事件结果，也不能把全项目 future 数量写成0|

## 7份局部投影的有效信息

`dropin_4` 含一次 ExecStart 清空及一个新启动命令，后者与此前已观察执行二进制路径一致；只输出basename类别与匹配布尔，未输出参数。其余drop-in没有本合同白名单内的环境赋值。这里不展开非白名单 directive，也不据此声称它们没有其他作用。

环境文件在允许子集内显示 PAPER、user-scope=1；agent/account存在，agent具所要求的词法规范，client为正uint16，gross为有限正数。state和credentials目录字段存在，均是单个绝对词法路径。两份quote contract分类为1个CASH与1个CRYPTO，没有已检查语法范围内的坏条目。

observation-only和两项external-LMT-day字段在该文件中缺席，domain字段为空或缺席；三个显式OMS replay限额也缺席。这些都是**单文件缺席事实**，不等于最终默认值、继承值或运行分支。17个非白名单赋值被删除；本文件白名单无重复。账户、agent、client具体值、交易标的、state/credential路径值与其值hash均未导出。

## 原字与执行绑定

|工件|SHA256|
|---|---|
|最终源 23663 B|88a4c2cdbb36b0521c9c7c36849c2eb19a9766aed895dadf8036757f044e2d96|
|冻结协议 4017 B|04ccb3bdaf92452728c5f17d194b6a9c837a480b563d541762c0e2e51ff0b535|
|唯一请求 37115 B|322833373bbd178dc27296f1b21d74da7c061e3606109ec3df3677ad5467b52c|
|输入路径绑定 4717 B|e6ecd2fa1fed3a66028604c67d497fa1ce42d7fbf3d3c63aa3e11bccac6e221c|
|完整 stdout 19964 B|80600ab08e1eedbc0c13d139ef3cdad7d8d1ce8a35a0851688a8af11245cd8a3|

stderr为0字节，原H状态未超时／未取消，输出 durable、complete、synced、无截断。两次分页 read 的连续偏移为0→16384→19964；这仅回收原日志，不是重跑。源、批准、旧稿、最终1264字节fd修订差分、同行审阅、原请求、原工具返回、完整stdout/stderr都随完整档案保留。

## 消耗与权限边界

实际返回计数为73次组件open尝试和返回、9个端点、8份正文、16次正文read、一次直接readlinkat，readlink请求4097字节、返回146字节。state/credential文件正文、OMS、HFX、journal与proc读取均为0；systemctl、子进程、模型、broker请求和生产写入均为0。

末次终态序列化前的自进程CPU快照为0.029869秒，等待子进程CPU为0，峰值RSS为21304 KiB；guarded wall快照为0.005980178248137236秒。这些是源码所命名的预终态快照，不能冒充含最后序列化／退出的完整进程消耗。最后flush后仍有资源验收，原进程最后因语法子集失败退出1。

合同限制为单亲和核、nice15、CPU硬3秒、Python guard5秒、H supervisor8秒、AS128MiB。实际cgroup未验证，不能将请求配置当作已证明的隔离效果。

## 后续工作

仅从已保留且与现场摘要一致的源继续梳理配置到 catchup 的代码路径。若需新增有效环境或具体状态读取，必须先形成新的最小字段／字节／隐私合同；原失败不能通过重复此探针来抹去。本事件没有运行 Replay/Init/PreparePrivateState，没有打开broker，也没有让训练恢复。

真实模型机制主线另用原32训练和40 ACT保护样本的既有token/激活身份准备有界诊断；已曝光480和他方 WATCH226 不用于新增选参。旧552 CPU/NOOP失败始终保留。

## 保存状态

当前 Library 配额已满，遵循根协调要求，本报告和完整原字档案先保存本地并推入既有私有Git项目；没有重试上传、没有删除用户旧文件。Library状态明确为pending，不能据本地文件虚称已上传。
