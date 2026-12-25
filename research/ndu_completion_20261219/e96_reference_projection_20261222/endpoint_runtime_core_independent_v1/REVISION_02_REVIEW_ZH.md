# Mixed96 双角色端点核心：V2 窄复核

结论：V1 已报 F1 在 V2 关闭；本次范围内未发现新的确定阻断。仍仅源码核心，不扩大为完整装配可执行、模型端点通过或原历史比较通过。

V2源根：/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/endpoint_runtime_core_review_v2。
SOURCE_MANIFEST.json 1497 B / 21f0d2cf821fa420d3ab3509bf8bf358185d17c2ad13098a31ab8ddc586b032c。
运行源 e96_backtrack_runtime.py 9120 B / 66e635075ab130e525fb89f356c3a3f9c42586053044e722362064f421839e9c。
REVISION_02.patch 965 B / d39c5258d04134e1b1659dfb1e4c563bd55971d118704db7ce760ab9b79e2c49。

已全文读取12件并首末完整回读相同，独立重算字节摘要与工具一致。父版→V2补丁仅2个hunk、1增1删，把同一MODEL_ROLES写语句移到完整计数/phase成功门之前；完整文本反构精确等于V2。原baseline954bed80…→V2的5个hunk也精确反构，23增13删。e96_bias_edit.py与e96_staged_decision.py逐字同V1；无额外数值/预算/角色范围变化。

现在edit.report()返回后先尝试持久保存MODEL_ROLES，之后完整2069/1045及2倍copy、poison、phase、逐事件validated门仍执行。若此成功门拒绝，角色事件已保存，primary和trial失败保留；若角色读取/写入自己失败，保持真实cleanup失败，不能宣称文件存在或已恢复。未放宽任何成功条件，文件集合不增。

两块copy的partial/poison/只恢复原有块、19其余角色固定、完整96 p/4、原cheap/null/五门，继承V1报告的明确已读范围。实际新增copy_计数4138/2090仅是角色目标写，不冒充原MAC或全机复制成本。完整父端/保存候选准入/双member核对/搜索与owner尚待作者接线；旧64 TRACE缺失仍保持。

本复核0 import/AST/资格/模型/参数编辑/LP/HIA/Native/Git，无新H运行，仅文件读取与文本patch/字节摘要核对。作者的AST/H记录只作为原件说明，未计为本审实际执行。
