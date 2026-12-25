# Encoder.0 affine v2 派发前审查

本版继续原固定 28 case 数值资格；只修复 v1 已有终态失败的模型来源接线。v1 实际 H 1a2a864eab2-d253-1d1b6 exit 1、双流 EOF，0 build、0 case，原失败原件保留于 c7dfbb260fd777c4f4764869d8c4628f55b00aa9。

## 来源与最小修订

Root 已完整读取 26 件新 payload 214165 B 和 4487 B manifest。18 件冻结输入中 15 件逐字等于 v1；变更为 INPUT_BINDINGS、PROTOCOL 与 qualification_io，全部算术、独立参照、原 28 cases、runner 和预算不变。

历史 MODEL_INPUTS 的 full_flat_parent_sha256=null 保持。新源读取已完成 HIA96 的 RESULT、OUTPUT_MANIFEST、transaction/RESULT、MODEL_MAPPING、INITIAL_HEAD 共 135545 B：Root 已独立完整读取并核 SHA，实际 child 0/完整双 EOF/wait/ECHILD/group消失、13项检查、完整 manifest、21角色、checkpoint 与 initial ready head 交叉吻合。仍完整检查119864 B模型父快照及每角色切片；没有将未知历史字段改为推测值。

发布沿用已有 canonical 相对路径，以当前 commit 区分版本；原 v1 commit、实际失败、ROG 源根均保留。新冻结源码 093c2c6066dfa5bcb1cff1fb64a59c3a662afea5，24件已在该普通Git ref完整回读；另外两件 upstream references 与机械预览沿用已核相同原件。

## 实际依赖与执行

实际 RUNTIME_SELECTION 的830 B原字节已 create-only 写入 v2 根并完整回读，SHA 9e62045268c43542ad56aad938d147798fbbcc36b7b6ab314d87aae50c034390。固定 Python /usr/bin/python3.14，使用已取得的 exact Hepta d3e2c90173cf733e42b299d0c4274df4b593a12f checkout。此前取得依赖的 H 已 exit 0、完整双 EOF；2580文件与Git完整tree逐一对应。本次不再次取得依赖。

实际请求仅填两个既有槽，新 key ndu-hia-encoder0-affine-qualification-282018167c22-v2，H 1020s/1GiB/CPU100，work900/final1000。新来源五文件进入原读账与末尾复核；原读128MiB/写8MiB、最终512 files/64MiB均不变。副本模型输入、编译器树、生产安装与 Final Native V3 不修改。

## 接受条件与当前结论

本记录写于派发前，尚无 v2 Native 结果。接受需要实际H整数0、持久终态、两个EOF、原28 case全部匹配及来源/完整输出门通过。无返回或数值不匹配保留实际错误，不将未运行计作通过。有限案例成功仍不能完成全域binary64、机器lowering、全模型或四模态NDU收益证明。
