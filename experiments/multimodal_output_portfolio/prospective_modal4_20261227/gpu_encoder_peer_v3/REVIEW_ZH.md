# GPU V3 增量独立静审

## 结论与范围

正式来源是 `runtime_hia_colab_encoder_execution_v1/source_v3`，40 成员 manifest SHA256 为 `b4d497def333ea55d98e9f3b941cef4100ac3ec92059ffa4e679b494728cdefa`。相对于已独审并保留的 V2，21 个成员改变，19 个成员原字不变。已完整阅读三项修订的实现、新 G11–G13、相关准入及预算模板；另外独立核验全部40源、八科学源、嵌入 preparation/科学 bootstrap、22/27 release/control closure 和旧15 registry。135 项静态身份、接线与预算检查全部通过。

所审 V3 增量没有发现确定源码阻断，可以继续由 root 授权的单次纯13资格。这里没有执行任何候选模块、纯资格、模型、云端任务、下载或目标读取。纯资格成功、当前环境锁及真实28前向仍分别需要实际证据。旧 V2 HOLD 原件不改，V3 不是追认旧版本通过。

## 三项修订

1. **解释器身份。** `gpu_prepare.Preparation.environment` 在资产循环之前取得实际 `sys.executable` 与 `Path(...).resolve(strict=True)`，先比较入口/路径/版本，再按环境锁整文件核 binary bytes/SHA，保存原五字段，并要求 cfg、实际环境锁和实际返回完全一致。由此 `/usr/bin/python3` 原别名与 `/usr/bin/python3.13` resolved 文件不再被混同。后验 `validate_owned_preparation` 和 `admit_encoder` 比较这两个独立字段，ROG 不尝试解析 Colab 路径。`environment_probe` 同样保留实际字段，版本或字节变化会拒绝，不补造新锁。

2. **命名空间持久化。** `gpu_io.write` 顺序为完整写、file fsync、完整字节读回、父目录 fsync，然后返回。新目录同步自己与父目录；ReturnStore root 的完整祖先链仅初始化时同步。`_pack` 只在 write 返回后登记 CAS，capture 只有完整图读回后才加入 records 并返回 `durable/namespace_synced`。异常保留 failed/pending，不能得到 ACK。close 若已写文件但目录同步失败，会传播失败并尽力保存 CLOSE_FAILURE；read_closed 拒绝该 marker，而且消费者仍强制 actual normal、PROCESS、source-after、archive 全门。因此落盘的 success:true CLOSE 字节本身不等于成功关闭。

3. **本地 observer 预算。** execute 两次请求上限90+1740=1830秒，加每次最多15秒收尾和30秒finalization为1890秒，落在1920 work/1980 normal内。collect 最多11次请求合1800秒，加165秒cleanup和30秒finalization为1995秒，落在2100/2160内。每次请求还按实际剩余额度缩短。超时只终止本地观察子进程，不推断云作业已停、不重放 run。云1560秒、输出128MiB/每流8MiB及28/112/372计数未扩大。同步和OS卡顿仍可能导致失败，这不是时间成功保证。

## 纯13合同

原十组 body 的科学范围不变。G11 在实际父目录 inode 对应的 fsync 注入一次异常，要求没有 capture ACK、records为空、原返回字节仍在且失败store不可准入。G12 在 CLOSE 已写后注入目录同步失败，要求 close 不返回、旧已确认记录保留、失败marker存在且reader拒绝。G13 是五个独立字段的纯合同拒绝，不冒充观察远端解释器。资格入口只导入 stdlib 与这份固定 reader/protocol，不导入 Torch、SDK 或任何模型；180秒normal及CPU/AS上限保持模板原字。真正通过必须等未来实际13份报告、source-after和完整normal。

## 继承与尚未关闭的执行门

八科学源中的五个数值/编码文件与 V2 原字相同；gpu_admission 只补解释器字段，gpu_io/gpu_returns 只改变保存语义。原15 model assets、固定revision、1,488,915,288B monolithic模型、全部1,525,810,627B输入及零HTTP重试不变。新增release仍保留旧15项，只有第16项及其独立控制closure变化；原dispatcher和既有profile/ledger不改。

旧 metadata job `63c872ab-21f3-4adf-9469-4df99c05f9e7` 仍 UNKNOWN。已读其 RECOVERY_REVIEW：HTTPError 缺原HTTP正文/码，随后 FileNotFound 与SSH错误均不能证明未执行。原 ACTIVE/SessionBusy/release门保持；本审没有批准清除ledger、强行release、换账户或再次派发。新的十份 Transformers 源实际锁尚缺，完整 encoder lock 必须早于七窗口选择。当前V3没有一个可据此直接启动28前向的成功资格链。

## 审查方法与局限

这是接续 V2 全审的增量审查；并未重新全文审未改变的所有历史管理分支。完整阅读的新增/改动函数、逐字继承项及机器检查文件都列入 READ_LIST/IDENTITY_CHECKS。静态检查器自身曾有一次生成字符串 SyntaxError、以及两次不支持列表常量表达式的 KeyError；都发生在独立 checker，分别保存说明，R3仅用有限AST字面量解析完成核验，未导入候选，也未改候选或放宽门。
