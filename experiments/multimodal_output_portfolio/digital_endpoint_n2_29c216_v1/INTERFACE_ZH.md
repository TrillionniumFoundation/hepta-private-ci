# 可执行接口与实际来源门

## A. 生产端：已有真实 N2 图之后的显式 capsule

`source/de_capture.py` 的唯一入口：

```python
capture_n2(
    base=actual_base, actuator=actual_actuator,
    rows=actual_two_rows, closed=actual_generation_seal,
    release_return=actual_target_release_envelope,
    score_rows=actual_48_hard_returns,
    objective_rows=actual_two_objective_rows,
    price_policy=original_preregistered_price_policy,
    source_binding=preexisting_source_binding,
    recorder=actual_phase_recorder, directory=new_capsule_directory,
)
```

以上必须是已准入原 producer 的实际活对象及同一 recorder，不是手工编的数值 fixture、重放的旧成功摘要或独立 Active/Joint/H2 profile。目标 callback 仍只由原 TargetRelease 正常入口执行。本 bridge 不调用它；调用本 bridge 也不授予目标权限。

producer 进程必须已经加载 SOURCE_PINS 中11个完全同字模块；bridge 只查 sys.modules 和源码字节，不临时导入另一个生成器。full source manifest、环境、owner、normal 的完整准入由外层绑定；这11个显式模块 pin 不声称覆盖全部继承依赖。

source_binding 固定7字段：
profile、exposure_stage、cohort_identity、producer_source_manifest_sha256、producer_request_sha256、target_manifest_sha256、pre_target_freeze_sha256。
exposure_stage 只能 development_exposed。其余五个身份字段都是已经存在的64位 SHA。producer_source_manifest 必须含实际本次 capture 接线和真实旧 producer，不可只填一个旧独立 profile 的 manifest。

capture 返回实际 CAPSULE.json 的 path/bytes/SHA、总字节和文件数。数据固定为386件，CAPSULE 为第387件；目录 create-only，单个原 hard payload≤32768B，通用文件门≤32MiB，总量≤32MiB，CAPSULE≤4MiB。完整路径、输出词、old capture receipts、48 hard 返回、原完整 fees、root400、native C0 record、policy/critic词均入胶囊。没有 target payload/目标 descriptor 正文。

bridge 的新增开销是复制和逐字验证约18.36MB完整输出词、192 payload、元数据和两次原费用记录验证；原实际 offline work ledger 另列，不伪称原操作计数已包括这些文件 I/O。原 owner/完整图仍由原 producer 保存；不在 capsule 再复制大权重。

**最小外层改动**是：在原单候选真实 N2 source 的 score_released 与 evaluate_row 已完成后、最终归档前，加入此调用，随后按原外层保存 complete normal、原图和全部新增 snapshot。必须新 source manifest/new output/key，并保留原来源。该实际外层、原目标发布授权和 runtime request 目前尚未绑定，不能运行。

## B. 后置 root origin admission

完整原始 producer 归档与独立 typed reader 成功后，root 才填 templates/ROOT_ORIGIN_ADMISSION.template.json。它与 capsule 分离，不写回 capsule，因此无 SHA 循环。

必需证据13角色：
producer_request/start/status/logs/receipt；
reader_request/start/status/logs/result；
owner_capture、native_capture、pre_target_freeze。

每个角色是 admission_root 下的完整相对 path/bytes/SHA；本消费者完整流式读这些文件，普通工具 outer 中的大整数/原字符串不得经 JS Number 改写。大 generation archive 的完整 path/bytes/SHA/member count 也保留，但由该独立 reader 的实际成功承担全档准入，不在当前180秒消费里再次扫大档。

root 在填写前必须确认：

- normal REQUEST/START/STATUS/LOGS 对同一实际 job/key/source/cwd/参数；真正 exit0、完整两流，不能只看 passed。
- 两个来源都对应本 candidate、这两行、这个192-payload seal及该 capture 收据；无未完成尾、无错误替换。
- 原完整 typed reader 对所有 payload/数组/alias/source/member 做了它声明的全量核对，且逐字核 capsule 的每个 hard return、native record、policy/critic、fees、resource ledger 对应实际 retained graph。不能只把 receipt 序号表复制进一个 JSON。
- 所有 generation return 与 seal 在 target request 前；hard request/return 在其实际 target release 后。pre_target_freeze 真正早于目标访问，不能事后旗标追认。
- 费用定义、state-dependent ψ 来源固定；目标/观测/公开输入源一致；全部路径枚举费用与真实 work limits 都成立。
- 归档或 typed reader 失败/超时/unknown 时，origin admission 不得填成功。

`verified_receipts` 保存这些已核图的原 sequence/SHA，唯一序号≤16384。消费者对所用每个收据做这个精确 join；它不把 caller 的“durable”字样当独立证明。`root_approved_scope` 是 root 审阅结论范围，不是授权获取私人文件的自动机制。模板的 null 和空列表不能作为实物通过。

原件链“来源真实”与新数学“所定义值的外包”分层：当前数学消费者不会自己发 H、fetch、解码 target 或重做 producer 全图。输出明确限定依赖根已准入的来源。

## C. 独立消费请求

入口：

```text
python3 -I -B -S SOURCE_ROOT/source/ENTRY.py --request ABSOLUTE_REQUEST.json
```

9个 request 字段在 RUN_REQUEST.template.json。必须给真实 source MF、capsule_root/capsule_pin、origin_admission_root/origin_admission_pin、create-only output_directory。source root 与输出目录分开。所有路径必须实目录；受控文件采用 O_NOFOLLOW、逐层 directory descriptor、regular+nlink1、前后 fstat、完整 SHA/EOF。输入根允许另处持久存储，但不接受软链接替代物。

入口首先按 MF 检查整个源包与 source/ 精确可导入命名空间，然后才加载 strict profile。所有新 strict import 在独立进程；禁止从已加载其它 `profile` 的模型进程调用消费者。此前 float 元数据问题不会复现：时间测量保存为原 float.hex 字符串，数学输入/返回只用完整 little-endian F64 hex 或 Fraction/有符号192位网格端点。

此首版固定一个候选、一次消费者请求；不内置第二候选、比较器启动或自动优化。compare_saved 只是后续明确绑定两个实际完成结果时的纯保存区间接口；没有 CLI 自动调用它。

## D. 输出与终结

成功保留：

- REQUEST.original.json、SOURCE_MANIFEST.original.json、所有 MF 源原字；
- INPUT/CAPSULE.original.json、INPUT/ROOT_ORIGIN_ADMISSION.original.json；
- 成功18 records（准入、ln2、两行、五上下文 request/return），每个数值 return 含原完整 trace；
- RESULT.json 五项区间、完整定义身份、实际候选身份、全部 primitive 计数、旧图来源与精确边界；
- PROCESS.json 实测 CPU/wall 的原 hex、source前后、错误范围；
- INDEX.json，随后完整 original.zip 的 member SHA/CRC/EOF；
- FINAL_RECEIPT.json 在 archive **之外**，完整绑定 archive和request/source，最后实际 normal须exit0。

RESULT.math_passed 不等于最终任务成功；RESULT 中 final_archive_status=pending 不会伪改为success。最终合取是无primary/closing错误、完整ZIP校验、FINAL_RECEIPT.passed、外部normal真正exit0。外部工具失败、hard deadline退出或存储失败可没有最终receipt；已落盘前缀与原工具两流必须保留，不能重发同任务掩盖。

关闭绝对期限=min(entry+240,math_end+60)。工作期180秒到期先武装同一关闭期限，再抛 WorkDeadline；关闭到期 os._exit(124)，不靠 ZipFile.close 的隐式 unwind 延长。receipt、stdout flush 与所有关闭工作共享该截止，不另给宽限。

## E. 源安装

INSTALL_SOURCE.py 仅接受固定 source ZIP、whole SHA、MF SHA和全新目录。只校验/复制全部成员、AST+compile，不 import 模块或运行 ENTRY。其 report 在源目录之外，根必须保全 installer自身实际REQUEST/normal。源码模板里 runtime/host/actualpins均为null，须root按真实环境先填并审阅，不能把源包生成当安装或数学PASS。

当前包状态：source-only；producer actual=null，origin admission=null，consumer normal=null，五项实际区间=null。完整正常调用和实际数据不存在时，所有这些门继续关闭。
