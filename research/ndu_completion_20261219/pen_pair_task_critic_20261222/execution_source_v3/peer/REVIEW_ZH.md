# PEN 编译类型后继 v3 独立窄审

## 结论与范围

对最终交付 INDEX 187d48dfdceb4cfbfddfef66f3b73b7dab4e2a29 / SOURCE_MANIFEST d69b3be400b43bc86623ac68616e10ab19beb848，限定本次三运行源、十份受影响元数据、精确父差分及已发表前件的源码审阅，未发现新增确定阻断。本结论不表示新 Cargo、八 wire tests 或科学阶段已通过。

本次只读 Git 和创建不可变审计 blob；没有 Python/Rust 候选执行、import/AST/compile、模型、H/host/HIA 或 ref 更新。37 个固定对象共 445108 B 首末完整读取，字节、长度与 SHA256 均相同。184 个独立静态接合检查均成立；这些是字节/元数据算术检查，不是科学测试。

此前产物寿命 F1 的后继审阅 INDEX 7670627742680b32674a541ef51416881adcb56e 及 EOF 补充 2f352a1146b314d2f40fbd37ce13eaaf73c9a98e 保留。当前 v3 没有撤回旧失败，也没有把旧 data 成功扩成 build 成功。

## 1. 两处真实 E0282 与精确源码改变

原 build 的正式失败证据为 e193f18d8da0b858c665580c44e91712baa233ce 下 build_failed_v2/COMPILER_ERRORS.json，blob e37423286be096228af75fa90cac5bc78bb32538；本审全文读了该 9323 B 诊断和 2216 B ROOT_REVIEW，而未重新运输 883696 B 原 build RESULT。实际第一 Cargo 返回 101，报告 policy 第 54、190 行 Result<(), _> 错误类型未定，后续 e.clone 位于 81、230 行；原记录为零 wire tests、零模型。

新 pen_pair_policy.rs（bec768fe6e5a72b8d1e4a72e1af6ad9e4a489484）只把两个绑定改为：
    let answer: Result<(), String> = (|| {
将父文本中恰好两处旧绑定作该字面替换，即与整个新文件相同。闭包体、? 传播、错误字符串、first_error、费用、菜单、状态词和输出字段未改。这与原函数返回 Result<(), String> 及已报告诊断相符；其余编译结果仍须真实 Cargo 判定。

COMPILE_TYPE_AND_PATHS.patch 121287bf0dc1fd265314dd867c1f82a734f2bccf：
- policy：2 hunks，+2/-2，净增 40 B。
- run_pen_pair.py：4 hunks，+7/-7，净增 73 B。
- pen_pair_transport.py：1 hunk，+1/-1，长度不变。
三文件合计 7 hunks、+10/-10，全部正反逐字重构相等，无模糊匹配或行末规范化。

## 2. 新目录与成功 data 的单独来源

run_pen_pair.py 第 11–12、50–57 行把运行源固定为 source_v2，build/science 输出分别固定 compile_run_v2/science_run_v2，AUTH 分别为 AUTH_build_v2.json/AUTH_science_v2.json。输出存在即拒绝。data 仍为原 data_run_v1 / AUTH_data_v1.json；最终 REQUESTS 只含 build/science，没有新的 data 或下载派发。

science 准入第 115–170 行要求：
1. 原 data_H 与新的 compile_H 都有完整成功终态字段。
2. compile RESULT/MANIFEST 必须位于新 compile_run_v2，且 RESULT.entry.source_freeze 等于本次新 freeze。
3. 同一次新 build 的八 wire 名称、四原 Owner command 与无首错/清理错误相接。
4. inference 路径为 compile_run_v2/execution_artifacts/inference；其完整 pin/metadata 同原 Cargo 产物、独立副本记录与 MANIFEST，两份副本都在清单内。
5. 模型仍是原 10664 B / 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74。

transport 第 13 行只迁移 science 根；admit_data 的五件读取、真实 label/input canonical SHA 及首末读取合同完全不变。不同阶段的 source_freeze 不被错误强求相等：旧 data 保留旧 source_v1 freeze，新 build/science 互相要求新 freeze。

已独立全文读正常 ref 4859a5202773a46abf2224fa6bfa193d5556d764 的 data ROOT_REVIEW、H_STATUS、DATA_MANIFEST。H 为 1a2b13457a7-d253-2d53f，digest d921e67a1f02e74b27d97f391f453a45b39ec0a3964c39213b3a9d3d42cd445e，exit 0、完整持久终态及 Root 双 EOF 记录。manifest 为 678 B / ea34edc31fd2bbbb89d48427603f379c896d0922f089dfd57ad50cab8f6ead75。四成员 pin 与 Root 原件表全同；1792 个去重输入、真实标签及原 test 已暴露边界保留。本审没有重新解析所有数据数组，接受范围明确归因于已发表 Root 原件核收。

## 3. 最终元数据、调用和预算

METADATA_COMPILE_SUCCESSOR.patch 4827e77eedfce771ecb1cb95c6e8a7bd359a98be 的十目标为 EXECUTION_PLAN、SOURCE_FREEZE、MATERIALIZATION_MAP、两个 AUTH、REQUESTS、BUDGET_DELTA、ARTIFACT_INTERFACE、IO_CONTRACT 和 NATIVE_ADDITIONS.patch。62 hunks、+447/-166，全部正反逐字相等；本次这十父/子文件均有末尾 LF。没有把旧 EOF 例外混成规范化比较。

32 个新源物化项（31 payload 加 freeze）共 2480344 B；map、freeze、plan source_core、47 payload manifest 和总索引逐项相接。source_v2/compile_run_v2/science_run_v2 与新逻辑 request key 一致。SOURCE_FREEZE 为 d0dc3b1d68791c7db93c9ef832eb80ecf56d10d3，4511 B / 1b13a1b1d2c803f248c7399664c5e2e9053b0cf7f4d296f0b408821f41c329cb。

原 183 文件/1987197 B、24 locked archives、31 外部输入的 prepare 合同未变；两源码加入后为 185 文件/2008492 B。新 Rust 总字节只比父增加 40。没有扩大 Cargo feature、依赖、Owner、case 名单、teacher/test、fit、菜单、exp 或质量门。

本次源与计划净增 7822 B，首末多读 15644 B；保守 Python 写界只随 Rust 多 40 B，现为 261105068 B < 1 GiB。原 artifact-retention 的两件总 16 MiB、三遍新增读取最多 48 MiB/57 正常 read calls、两次完整 disk sample 保留。正常编译证据为 98664448 B，距 96 MiB 帽 1998848 B；这个式子只覆盖已准入正常 receipt，失败前缀仍服从原总账且可缺最终 manifest。科学写 48 MiB、含 Owner 52 MiB，以及 build 600/540/580、science 600/480/540、内存/CPU/Reader/Epoch 原帽不变。原失败的 15.911532480 秒不能证明新编译时限够用。

两个 AUTH 仍 approved=false/source_publication=null；compile_H 全字段与新结果 pin 空置。真实 data 字段已固定。编译与科学是否成功、质量是否改善、完整物理价与独立泛化没有被预填。

## 4. 未扩大结论

本审是明确的后继差分与准入链审阅，不重审全部 183 文件库，也不执行旧八资格。原 Owner、Byte IO、Epoch、exp 和模型的字节不变只按已审父源合同继承；真实新环境仍需它们各自的首末门。

仍须 Root：正常发表/精确材料化、冻结真实 AUTH、一次新 build、全量原件验收，然后用真实新 build 和旧 data 许可 science。科学 completed=true 与 quality_passed=false 可以并存；必须保留不改善结果。不能由本报告推导真实 critic 质量、原生路径开销、全模态或一般 NDU 最优。

附 READS.json 给 37 个完整源身份和首末相等记录，STATIC.json 给独立字节接合与算术。报告中的文件定位采用固定 blob 内行号；没有声称现场文件状态已被本审重新探测。
