# 根执行顺序及当前停止点

此文件描述新源码具备的执行接口，未授权或声称任何实际调用。当前 f4 原作业已失败；必须停在源码审阅/保存阶段，不能填写原 reader 成功或新六项 review。

## 当前可审阅部分

完整源码与继承快照由 SOURCE_MANIFEST.json 固定。delivery 中 INSTALL_PACKET.original.json 包含同一完整 ZIP；NORMAL_INSTALL.json 的 `-c` 必须逐字等于 controls/INSTALL_SOURCE.py，stdin 必须逐字等于 packet。安装器只创建新根、逐文件 SHA/CRC/EOF/AST/mode 核验，不 import 任何项目模块。新 root_inputs 可以由根后续显式创建，不能更改 source_package。

## 成功前置条件成立后的顺序

1. 根取得实际 producer 和原完整 saved reader 的成功原件及完整 archive。模板的每个 size/SHA 都来自完整原字；不能根据状态摘要猜值。已失败 f4 不满足此步。
2. 根逐字提供四个原 saved normal 工具封套及完整 ROOT_ACTUAL_ADMISSION。JSON 读取优先原 content.text，不能经 JavaScript Number 改写 u64。producer 的四 normal、report、receipt、完整源 ZIP 已包含在原 saved archive 中，不再伪造外部副本。
3. 将 SPEC.template.json 的 null descriptor 填为实际原件，保留所有固定 namespace。仅在满足前置条件时，根使用 NORMAL_METADATA_DRAFT.template.json，填入冻结 source SHA 与该 spec 的 whole SHA。draft 不运行诊断，只确认实际原 saved status 成功并形成 input identity 和六 flags 全 false 的 review。
4. 根审源码、完整实际旧资格、输入来源和资源，只有六 flags 与 passed 可以变为 true；其余所有 review 字段保持 draft 原语义。用新文件 root_inputs/ROOT_REVIEW.reviewed.json 保留该精确字节。作者不代签。
5. NORMAL_METADATA_FINAL.template.json 只填 source SHA、DRAFT_INPUT 的 whole SHA、review whole SHA；final 重新全读来源、逐字限制 review 变动，产生 INPUT.json 与 NORMAL_REQUEST.json。不由 final 自动派发 reader。
6. 根审最终 INPUT/NORMAL，然后以唯一新 key 派发一次。RUN_SAVED 不启动任何子程序或旧 checker。失败同 key 不自动重试，旧输出不覆盖。

## 外部输入清单

| 原件 | 本次是否重新全字读取 | 是否执行其中源码 |
|---|---|---|
| producer ORIGINALS.zip | 整档 SHA/EOF、全部成员 CRC/EOF/SHA | 否 |
| 原 saved ORIGINALS.zip | 整档 SHA/EOF、全部成员 CRC/EOF/SHA | 否 |
| 原 saved report、receipt、request/start/status/logs、root admission | 完整原字，结束时重新核 SHA/token | 否 |
| 原 saved 内 producer normal/report/receipt 与完整 f4 source ZIP | 完整成员原字，分别连接原输入 descriptor 和已通过 RESULT | 否 |
| 两档中的 RESULT/PROCESS/INPUT/BINDING/source before/after 和选中 ACK 条目 | 完整成员原字、保存入新档 | 否 |
| 旧外部模型、targets、venv、F/H 实体和 legacy 树 | 本次不访问；原实际完整 reader 的成功是独立前提 | 否 |

## 失败边界

任何原资格未成功、归档不全、normal/receipt 不同、source gate 未闭合、坐标漂移不匹配、区间交集为空，均不能产生成功 receipt。新数学结论只关于原 own-policy 保存区间；原 paid J 与原选择逐字保留。

当前已知失败原文在 provenance/f4_actual_failure，KNOWN_BLOCKERS.json 精确引用它们。未来若使用新私有 legacy 版本，必须另出固定新 source/root/normal 的诊断身份适配，并先让新 producer 和其原完整 saved reader 实际通过。本包不会静默接受该新语义，也不会重新判定旧失败。
