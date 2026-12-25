# R4：精确官方入口备份的最小兼容修复

R3原源与 failed/1 原件保持在固定b4511893及原ROG v3目录；本修复不在原轮补跑。R3只保存集合拒绝，未保存missing/extra，不能事后把新机器观察当作其完整原始差异。
另一个明示元数据任务9dd5ac4f-c241-412a-ad90-cbd911498557实际0：同CPython3.13.18字节，12172普通包成员对12171官方名称，missing=[]，唯一extra=torch/__init__.py.orig。该extra为130530B/bd4a10ff…，与此前完整wheel实际SHA验证后的官方__init__.py一致；不在installed RECORD。此新资源已actual release0/phase released/attempt1。
唯一新接受分支是“原官方精确成员集合加这一个固定名称”，或仍是原精确集合。备份必须普通文件、长度及SHA均等于当前完整已核wheel RECORD中的torch/__init__.py；不能接受任意.orig、未知源码、其他缺失/额外项或新的provider hash白名单。
该备份单列original_backups，绝不进入owned overlay的ordinary/links/import命名空间；overlay仍精确12261项、四个普通官方文件和12257只读链接。备份与原正式成员在构造后/关闭时全字节及stat复核；备份变化直接失败。
现有provider入口仅接受原已固定e0a867…或官方bd4a10ff…，实际import仍来自owned官方字节。所有其他正式成员继续逐文件匹配完整官方RECORD；没有修改provider安装树、RECORD或已导入模块，未称provider补丁来源已被归因。
固定wheel554620639B SHA3a78…先完整流验证，四小文件合计1477516B；不写整wheel，不拆文件绕限额。research3600s/128MiB/T4及完整native闭包/ABI、4原shard、READY、4真实请求、同一总时钟、所有失败与负结果保持。
本修复增加的一次130530B只读备份哈希及前后复核属于真实初始化墙钟；不计为神经Linear MAC，不声称零开销。
有限回归仅检查这一文件集合/精确字节/隔离/前后稳定的函数合同；不导入Torch、不调用native ABI/模型，不替代真实R4完整来源与模型执行门。
R4科学须先固定修改源码/新freeze/真实Git回读与唯一新key。当前只有候选，未执行回归或新GPU任务。旧R3 key仍未确认released，本次修复不改写它。
