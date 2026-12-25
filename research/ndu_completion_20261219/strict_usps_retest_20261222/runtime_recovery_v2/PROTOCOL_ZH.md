# USPS 明确运行库恢复身份：源码候选 revision_02

## 当前事实与范围

原 metadata H `1a2a74e3869-d253-1a366` 以1退出；原47件树、原 RUNTIME.json、原失败 RESULT 都保留。
Root 已完成独立恢复 H `1a2a7617779-d253-1a617`，实际0、完整持久确认、双EOF。
恢复源是已保存的103809024字节 wheel 前缀；恢复记录不声称完整wheel经过验证。
libc10.so 保持1553824字节和 SHA256 `9c142dbe5f1c5291e57605586bf22eaa07cd27da720825b1cf02fc2f6eb8047e`。
新文件 mode0755、uid/gid1000、nlink1；旧观察值nlink3单独保留，原三链接拓扑没有重建。
本包只准备新运行身份及字节装配，没有执行装配、metadata、资格、模型、USPS解码、LP、反传或安装。

## 原调用链和必要修订

完整已读的47件旧源含33个Python文件。CALL_CHAIN_READONLY.json 保留实际源身份和调用位置。
prepare_identity.py 加载 usps_gate，前后直接调用该模块的 runtime_check。
collect_once.py 和 run_once.py 前后调用 usps_gate.snapshot；snapshot 在本模块内解析 runtime_check。
legacy_gate.snapshot 内部仍有旧nlink3门，但本调用链不调用它。legacy_gate.py 的5773字节原件保持原SHA。
原 MECHANICAL_REFERENCES.json 的19项恰含 legacy_gate.py；直接修改它会违反下一机械字节门。
因此本版仅替换不在19项集合中的 execution/usps_gate.py，并新增 execution/RUNTIME_RECOVERY.json。
新 usps_gate 只从旧模块导入原 identity 函数，不改变旧模块变量或函数，不使用 monkeypatch。
旧19项逐项继续原路径、原SHA、原机械父冻结身份；新装配还明确核这19项对应的新树字节等于旧树。
literal_plan、SCIENCE/REFERENCES、snapshot流程、来源验证与全部科学模块均保留原逻辑。

## 48到50的确切集合

|阶段|数量|构成|
|---|---:|---|
|旧失败前冻结输入|47|完整保存的旧SOURCE_PLAN.files|
|新metadata前输入|48|46件逐字不变、1件新usps_gate、1件由Python生成的恢复profile|
|装配根输出|51|48件frozen文件、SOURCE_PLAN、assembly RESULT与MANIFEST|
|新metadata后冻结源|50|48件加RUNTIME_EXTRA和SOURCE_FREEZE|

SOURCE_MAP.review.json 的profile条目明确pending；其bytes/SHA由实际装配产生，不能当已生成文件。
SOURCE_PLAN与SOURCE_FREEZE使用真实新文件集合；不得复制旧49件freeze或旧RUNTIME_EXTRA冒充本版。
原47源254493字节；替换3788字节旧usps_gate为12799字节新源后，新增profile前为263504字节。
profile上限65536字节，因此初始48源总量至多329040字节。实际精确字节数记录在新assembly RESULT。

## 恢复profile的真实性

assemble_recovery.py 在Python中从原RESULT的原始JSON字节读取全部stat整数，再构造profile。
mtime_ns/ctime_ns没有经JavaScript number、浮点数、字符串猜值或人工重录。
profile绑定原恢复RESULT和H_PUBLIC的完整bytes/SHA、固定job_id及request_digest；公开记录不含凭据。
模板中的pending字段仅表示尚未生成最终运行profile；真实恢复H已经成功。装配才将此字段置false。
新runtime_check同时核profile、原RUNTIME字节、真实H0/双EOF及原RESULT，再核新inode/dev/uid/gid/mode/nlink/纳秒时间戳。
恢复目标在14项原运行库字节验证前后各核一次完整stat；原14项完整SHA、版本、路径和解释器链接规则保持。
libc10的唯一允许链接数是1；NumPy METADATA既有10链接例外保持，其余13件原要求不放宽。
新runtime_check不重读wheel前缀；来源证明来自固定恢复原件，不能称本轮重新验证完整wheel。
bounded_json每次三次完整证据读取：SHA前核、最多65537字节实际JSON读取、SHA后核；四个证据文件都有65536字节上限。
旧 runtime_check 和旧 snapshot 若另被调用仍执行原nlink3规则，不能把新分支通过称为原分支通过。

## 字节装配与后继metadata

新owned根固定为 `/home/qian-qi/.cache/ndu-strict-usps-retest-runtime-282018167c22-v2`，旧根不写。
装配从旧47实际文件逐字读取，替换一件并生成profile；所有旧输入和七个控制输入首末完整读回。
原 SOURCE_PLAN.plan/limits 逐值保持，六个locations仅改为新owned根；395科学文件/401外层文件计划不变。
装配100秒工作、110秒收尾、H120秒，512MiB内存、CPU100、读16MiB、写4MiB、最多51输出文件。
启动至少512MiB空闲、保留256MiB；全部写入create-only，失败保留部分输出且不重放。
每文件读前预留，读入/完整读/写入分别登记。成功须最后完整库存核、最终stdout flush后检查及实际H0共同成立。
ASSEMBLY_REQUEST.template.json 已固定实际合同SHA，可由Root审阅后唯一派发。
后继只复用原prepare_identity.py，固定venv使用 -I -S -B -X 新cache，H180秒/512MiB/CPU100。
METADATA_REQUEST.template.json 唯一待填项是实际新SOURCE_PLAN的SHA；未装配前不得猜填。
Root取得实际48输入、50完整源及新正常ref全文/blob核等后，才可独立推进原科学入口。

## 资格与科学边界

原43项资格 H `1a2a745c4c8-d253-1a232` 的实际通过及原件保持；本版没有重跑它。
该资格的三候选来源模块与输入字节未改；它不证明新runtime_check已经执行通过。
新运行库门由后继metadata全链前后实际验证，不能预填其结果。
固定7103/k4、8207/k5、9301/k4及2007行外部分布范围不改，不根据外部标签重选或调整候选。
原科学预算、12042端点、6021pair、7784334144注册forward MAC与零新反传合同保持。
这次恢复没有产生任何新的模型收益、推理速度或泛化结论；旧训练反传费用与所有历史失败继续保留。
