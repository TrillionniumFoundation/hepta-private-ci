# Exact-only F32 runner：source/INPUT 的 I/O 与接口窄审
结论：固定 runner8280e700f2264dbef38c7e1ee671abb2e4860029（1049行63349B/SHA822fb08899a51f2025ca5a2f37f45fd44bbe2890b9b11e0925599ba54da980bd）、INPUT2f702e5af394b9373b058430809c7cc4b2054358、40组delta7ab2f6b2f3d04b589ae76344f9229a9b6b3a9e25，当前所读范围未见执行接口阻断。
全文读1049行及core24d78的232行；W974818的load_bank/fresh_batch/cohort_metrics/comparable_record/law_floor_gate实际定义重读，local SHA069d7118…核同。旧7fe646→新40替换逐步正反原字相等。
本审未包括尚未交付的最终carrier/stager/workflow/安装包/正常PROCESS，不是整个派发包准入或实际成功。

## 输入与调用
当前中心为677d/c836a1…，原95899/6d982…只作为32冻结底线。两功能id按原M/codec/T/route规范JSON独算；运行环境身份另列，不从功能hash推出跨环境F32等价。
six源含最终core24d78及最终W原字。只调用明确helper、from_checkpoint及新core，不调用旧main/propose/BP/encoder。旧59失败与44独立恢复成功分开，历史不改。
fresh8训练先核完整record、608媒体、152公共pre-innovation head输入、interval/input/质量表一致，再进入查询。原private feature完整正文并非全有；baseline_admission显式保false，不由head hash外推原private全词。
core收到152(h,sigma)、int32 PCM和完整64原幅pair，target/context ID不作为head特征。正常UNKNOWN要求整candidate checkpoint回原677d；异常保prefix并fail，不采用部分结果。
正常return核attempt/return计数两侧相等；异常可在两次clock之间退出，不将attempt冒充成功返回。非head2_b所有原字及policy460B保持，记录完整F32整数参数位移，R8_enforced=false。
新方法门核完整z/152实际PCM、15bin、h/p/count、全部路径费用和非audio原字，允许个别负收益。旧逐pair/逐occurrence正SSE门没有复用。
normal UNKNOWN分支仍按requested z计算pair_minima；名为realized_pair_minima的字段此时只是请求残差诊断，不能当已实现收益。method.passed=false、realized_pairs=0及全checkpoint回滚才是实际状态。
严格CE和32floor用同一candidate完整law；旧B仅false诊断。width/difference的8个对象端点均用T.rational；quality/floor数组仍用原Fraction格式。
决定回读后才解44XZ、读取19个dev_*原件及model-facing dev targets。旧source/manifest/receipt可带既有metadata，不称先前未见任何dev信息，也不称8dev为独立final test。HOLD核整权重/旧class/route及全部8dev媒体不变。

## 容量与失败
64逻辑原件20,108,943B；six源均≤65536B；runner own cap98304B容63349B，INPUT48378B容65536B。两XZ与各自原件表固定SHA/大小，消费的archive角色逐项对其原manifest。
87输出cap合77,898,596B，加524288保留区为78,422,884B，低于96MiB，余22,240,412B；各单件≤4MiB。含3完整checkpoint、24×76全媒体、3套interval/content。这是静态cap，不是RSS或耗时实测。
科学依赖import前检查Linux CPython3.12.3/x86_64/小端、专用systemd cgroup-v2、memory.max≤1GiB、swap.max=0、cpu.max≤1CPU；固定单affinity/nice15与CPU480/481、FSIZE4MiB。没有把RLIMIT_AS当cgroup，实际组创建和安装仍待外层carrier审阅。
work576wall/480CPU，inverse绝对480wall/400CPU均含此前成本；最多5472查询head＋1824 fresh head=7296，fresh initial/policy/advance为24/216/192。合作clock不保证native调用及时终止，正常600外层与实资源仍须独立配置/观察。
success先有84原件再出版verification/receipt/manifest，共87，并全目录读回。晚publication异常、SIGKILL或超时可留partial，先写complete字段可能早于晚失败；采用必须同时依赖正常exit0、完整manifest和实际收件。

## 记录
298项纯文本/JSON/整数/身份核全同，checks3871e7f87557fdc559a19d8926dde3d0dac61ac8。初reader误期望T.rational六次；实际4个width端点＋4个difference端点为八，纠正记录保留，源未改。
未执行模型、原codec/core/solver/exp-log、AST/compiler、H、CI或ref。没有预填可实现、CE/floor通过或完整publication。数学接线另见control6f007aae8e063976a99d14812b49ffd1defda57c；core另见7bd0258689ba2d17cd4d051a8b2bae98e321e1dd。
