# 7876 保存输入模板资源错配：追加勘误

本文件追加于原 peer；原 REVIEW_ZH.md、HANDOFF、manifest 和完整 ZIP 均保持原字。原“无确定必改项”的结论在默认 reader metadata 接线上新增本项具体例外，不将旧报告改写成曾经发现此问题。

## 确认的五个字段

| 字段 | 冻结 SAVED_INPUT 模板 | active reader 要求 |
|---|---:|---:|
| address_space | 6 GiB | 8 GiB |
| archive_cap | 35 GiB | 52 GiB |
| max_captures | 98,304 | 262,144 |
| member_count_cap | 600,256 | 900,256 |
| normal_memory | 8 GiB | 10 GiB |

active saved/jwr_contract.py 的 resources()、controls/CONTRACT.json 的 reader_resources、saved/reader_io.py 与 SAVED_NORMAL.template.json 的有关字段一致。producer 的 BINDING.resources、jw_resources.resources()、CONTRACT.producer_resources、producer normal 也一致。问题局限于保存输入模板的上述五个旧值，不是当前 active hard limits 有不同版本。

## 实际传播与拒绝点

MAKE_METADATA.reader_draft 从 SAVED_INPUT.template.json 取得 b 后，只更新 producer 来源、正常请求、receipt/report/档案描述符；没有覆盖 resources。finalize 将完整 draft 原样读入，核 root 单独签定的 input_identity 后只增加 root_review descriptor，继续保留旧 resources。

saved/run_saved.py 在完整输入 schema/source 身份检查中要求 data['resources'] == R.resources()。因此按未修改模板生成的默认输入必拒；当前只作静态定位，未运行 metadata/reader 或伪造 actual FAIL。

## 显式外部修正可行，但不能静默替换

finalize 接受根提供的完整 draft 路径与 SHA，没有要求 draft 与模板逐字相同；故根可以另写明确修正五字段的 draft，重新算 review.input_identity，独立审查后执行 final。旧 review 的身份不能复用。该路径没有放宽 run_saved 的资源检查，也不允许修改原冻结文件。

根要求的正式后继将建立全新 source/root/key：只修模板和相关说明，并作必要 namespace 变化；所有数学、实际目标、原接受门、active CPU/AS/wall/归档预算和 reader 验证函数不变。原 7876 完整源档、差分、旧 peer 和本 finding 全部保留。

本勘误为源码与 AST-literal metadata 关系核验，0 项目函数、0 H、0 科学、0 reader、0 Git refs；future actual 与 root flags 不预填。
