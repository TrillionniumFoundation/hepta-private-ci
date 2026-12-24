# F7 R5 metadata_01 限定独立复核

## 结论与范围

未发现本次元数据修订引入新的确定阻断。原 R5 独审记录的 D1 已明确修正：SOURCE_BINDINGS.json 的 source_revision 从 4 改为 5，并另记 metadata_revision=1。原错误版本保留，不能写成已执行失败或未经修订的正确描述。
本轮完整读取新根的 9 件元数据共 89,162 B，末次再次全文读取相同 9 件，size、SHA256、text 和 EOF 全部一致。新目录其余 25 件没有声称本轮全文读取；其中 12 Python 的 manifest/freeze pins 与此前已全文审阅的 R5 字节逐项相同，沿用该限定代码结论。
源码根：/home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1/revision_05_metadata_01
SOURCE_MANIFEST.json：4952 B / 0beedf99b8f4ea672c2e8d836db39bc4292b415d5cc6a3e175b15b01b53454a6。
前次完整代码/数学独审：../revision_05_observable_and_entry/REVIEW_ZH.md，7406 B / 3423a57b38d3a751b21d52492844dd29d8c0cc4b23568f26ae076e635306f2c1。

## 实际差分核对

METADATA_01.patch 从原 R5 的已保存全文严格应用到 3 件对应新全文：共 8 hunks、12 行增加、9 行删除；全部 context、位置、hunk 计数及重建全文相同。
SOURCE_BINDINGS.json 的运行依赖、helper 身份、历史失败、数学条件及原预算未改；变化仅新 source_root、版本号和显式旧根/旧清单/旧错误的更正说明。
QUALIFICATION_PLAN.json 除 metadata_revision=1 外，仅 complete_source_payload_files 从 28 改为 30；原 16 case、11 query=5 SAT+6 UNSAT、25 个完整成功输出及各项预算相同。
PROTOCOL_ZH.md 只同步目录、metadata 标签、30 件数量和 -v5-metadata1 唯一 key；未把未运行源写成通过。
SOURCE_FREEZE 的 30 个 payload 与完整 manifest 的相同路径/size/SHA 逐项相等，合计 259,107 B，最大文件 36,814 B；仍满足原 32 件、每件 65,536 B 约束。清单另含 freeze/request/groups，加自身共 34 件，没有重复或遗漏。
12 Python pins 全同原 R5，包括 observable/proof/receipt/run；未改任何模型、原 7 个主目标、scalar ITE、同次 coverage 绑定、Store8 全行核或首错保存。
旧 A/B manifest 的 source_root 仍指原 R5 批次，说明明确它们是来源身份；新执行根由新 freeze.root、请求 cwd 与 entry 路径共同指定，未把旧批次根冒充新运行根。

## 入口、请求与资源

请求 cwd 与 source/run_f7.py 都位于本次新根；--freeze-sha256 精确为 de72ddbe13c930f014b93f069d17e96e8044cf291250be3181cea25d97507a15，固定 selection 路径及 SHA 不变。
原入口由 __file__ 得到 ROOT，helper 从同一源目录加载；本次没有修改 Python 迁移逻辑。入口字节身份仍是 23f29cab4ef2375db2cbf6782079b235fa7e205bb442b7d5865e7323fe155fb3。
请求仍为 /usr/bin/python3.14 -I -S -B，180 秒 / 536,870,912 B / CPU100；主 proof 60 秒、负例合计 40 秒、160 秒整体门、单 query 1 MiB、metadata 每件 2 MiB、最终 64 件 / 32 MiB 均原样。
新增元数据增加实际应登记的读取量；原 Book 256 MiB、source_identity 两遍各 5 MiB 等显式上限足以容纳该集合，没有提升原帽或预填实际费用。
PUBLICATION_GROUPS 完整覆盖 34 件且不重复：21 件复用、13 件待发布；四组 C/D/E/F 的完整文本行数分别为 452/369/407/92，均少于 500。本审未执行 Git，也未将 null publication commit 写成已发布事实。

## 不扩大的结论

这是静态元数据及绑定复核，不是 solver/qualification 实际通过。原 R4 guard 双射失败及更早三次失败保持，没有拿旧局部 UNSAT 代替本次 coverage 查询。
本轮无候选/import/AST/parser/simplify/SMT/H/模型/科学/Git 执行，未读取或操作控制侧件。R5 是否在原期限、输出帽与全部 11 查询门内通过，仍需真实运行；F8 不能从本报告取得实际 F7 成功授权。
精确首末读取身份及 12 项复用 pin 比较见 READ_IDENTITIES.json；前次 R5 的数学范围及条件边界保持。
