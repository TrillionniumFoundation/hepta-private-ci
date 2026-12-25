# 全局多子步尾界：当前云取回状态

科学 request `pft-global-tail-cpu-20261214-27970-v1`、adapter job `fc0188a1-6df6-4933-a984-5bc8f852ebbc` 使用冻结14,084B源码，SHA256 `2c1a4a4f6ce49b53d752df345607ca26eef5a1db14b2e0abe72da7bdf22b4c5a`。这是独立于首轮86例的97题、90位精度协议，不能用首轮结果替代。

## 已观察的状态

首次指定备用账号的plan以`NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY`拒绝。官方inspect随后返回`REQUEST_NOT_FOUND`，确认该科学request没有被绑定。保留同request与同source，选择fresh evaluate显示可用、不同于首轮身份的Colab账号，plan成功。没有换request来规避不确定执行。

有效execute106.106816148 s，inspect14.684398877 s，都返回`REMOTE_TERMINAL`；provider终态`succeeded`、`compute_succeeded=true`。原collect在31.675286514 s后返回`COLAB_ARTIFACT_CONTENT_MISMATCH`，未达到`COLLECTED`。控制器包装进程最终exit0仅代表其记录流程完成，不能代替嵌套collect的exit2，也不能作为全部97题结果已经回收的依据。

## 当前证据与未解决问题

原manifest包含7个用户artifact与2个标准日志。原collect已严格校验并保留前三个按名称排序的JSON：`global_cloud_manifest.json`(551B)、`global_protocol.json`(1904B)、`global_source_manifest.json`(358B)，以及stdout/stderr日志。下一个是`global_tail_check.py`，原manifest明确要求10,096B，SHA256 `f8b804f5dda404561e6d1d31aaac31997e08328e53bca8e910e5384f690fa00b`。因此最初关于空stderr的猜测不成立，未基于该猜测改代码。

通过原release dispatcher的只读make_plan，确认原runner选择`research-30ec7cd-20261130`，保留原account/provision/profile身份检查。原Colab SDK的`ContentsClient.download`默认请求`content=1`；显式base64才解码，否则把content转成字符串后UTF-8编码。这个源码事实还不足以判定本次失败根因。

观察性原fetch在不改变provider返回值、不改变manifest/hash检查的条件下，再次读取时返回`FileNotFoundError`。调用轨迹表明`status.json`可读，目标`.py`的Contents请求返回404；尚没有获得可与原manifest比较的actual bytes/SHA。后续显式representation诊断job `1a274ef7363-10ced-198e1`因SSH路由超时返回`launch_unknown`，原status随后找不到job目录；该未知诊断保持，不创建替代key重派同一命令。

## 科学结果已取回，原七件合同尚未完成

通过原官方account launcher和原account/provision/job身份独立读取其他已声明artifact后，六件文件均返回 `adapter_verified=true`，并在本地再次逐字节核对原manifest的长度和SHA256。完整科学结果 `verified-artifacts/global_tail_results.cloud.json` 为93,100B，SHA256 `d5baceb04e8ee96e13c0e9c8b5b9b6bf1adbf10a6bc42793916b3a3803103f31`，结果声明 `passed=true`。科学作者可以据此独立审核97题、冻结源码绑定和协议，而无需重新执行这些题。

其余五件是 `global_cloud_manifest.json`、`global_protocol.json`、`global_source_manifest.json`、`global_validation.stdout.txt` 和 `global_validation.stderr.txt`。最后一件确为0B，空文件SHA256与原manifest一致，说明空stderr不是此次未闭合问题。精确长度与哈希见 `PARTIAL_ARTIFACT_VERIFICATION.json`，原readback回执见 `remaining-artifacts.readback.observations.jsonl`。

这只是原七件artifact中的六件已验证取回，**原request仍未达到COLLECTED**。唯一未取回的 `global_tail_check.py` 原本要求10,096B、SHA256 `f8b804f5dda404561e6d1d31aaac31997e08328e53bca8e910e5384f690fa00b`，经历首次content mismatch和后续原路径GET 404。目前没有该次失败的actual bytes/SHA，不能把SDK表示形式的怀疑写成根因，也不能宣称原生命周期已经闭合。

原研究源码自身仍由已冻结outer、protocol和source manifest绑定；没有用本地同名源码填充云artifact，没有删除原合同中的`.py`，没有弱化长度/hash检查，没有重派97题，也没有修改已安装release、dispatcher、配置、cache或凭据。若原环境确已缺失该文件，保留生命周期阻塞及恢复证据。

## 原资源当前观察

随后通过原account/provision的官方 `manage reconcile` 只读核查，返回exit2、`status=blocked`、`error_code=FIXED_RUNTIME_NOT_FOUND`。这表示该固定runtime在当前官方资源核查中不可找到，不能宣称它仍在运行或仍由本任务持有。没有提交release，没有跳过原collect合同，也没有把router的旧 `REMOTE_TERMINAL` 记录改成 `COLLECTED`。精确回执见 `original-resource-reconcile.observations.jsonl`。官方normal release包含task-owned、固定job ledger、无active/unknown job、无foreign/busy kernel检查；当固定runtime无法找到时不应绕过这些检查进行删除。

原表示形式诊断controller `1a274ef7363-10ced-198e1`亦经官方`process_retire_unobserved`以原完整digest锁定，返回retired_unobserved及future_original_launch_fenced=true。该操作不重派诊断、不回写历史，historical_execution_outcome仍为unknown；工具并未声称current process quiescence已验证。见`diagnostic-controller-retirement.json`。

相关完整脱敏观察见本目录JSON/JSONL。后续只有取得新的可靠恢复证据才继续恢复，不盲探、不重复97题。若取得真正的expected/observed不符根因，应在独立源码副本修复并保留真实内容不符仍拒绝的测试，再仅对原request重试collect。
