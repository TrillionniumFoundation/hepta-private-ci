# 首错与最小修订自审

- 原件绑定：a25 science RESULT 274949 B / 0a30dff9fb5b2c31580add12edfe29bf066359ba06673e049d606d288b080e64；trace为 worker:319 → loaded_closure:531 → no_deleted_loaded_native_file。
- 原模块循环已完成；111分发、6311实际观察文件和jieba54成员已保存。imports_closure/ABI/meta/完整权重/READY均未通过或未到达。
- 原 maps 判断先于最后 row 写入，且位于模块诊断try之外；具体拒绝行不可由已有模块快照还原。已停止的原process不能用新process的maps回填。
- 新 _snapshot_maps 先存完整有界原字节，再解码/判断；超界不是静默截断，metadata明确不完整。
- 新 _observe_maps 保留原筛选、deleted拒绝、1024上限、普通/设备两分支。向 _loaded 额外传context但module_name=None，不触发Google例外；只记录其原有解析与分发归属过程。
- 新 _record_maps_rejection 不修改原异常，不重试写入。失败预留不可退款；新记录仍占原8/32 MiB额度。
- 对当前6字段的含义保持“原解析字符串”；没有新增从路径推导来源或设备内容的信任。
- 资格的3接受仅是空/普通/设备路由夹具，不是许可扩张或真实环境资格。13拒绝包含原拒绝与诊断失败；固定16/64尚未执行。
- 其他生产方法/全局常量、worker、official_wheels、torch_overlay及输入不改。最终静态工具只解析AST/计算字节身份和差分。
- 候选无Git写入、没有provider动作、没有新的模型/依赖导入或setup/build/install。
