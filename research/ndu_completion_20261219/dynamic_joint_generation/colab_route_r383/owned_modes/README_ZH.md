# Colab 正常维护入口：权限修复及当前入口变化

V3 原 14 方法实际通过；随后正常 before 检查在本任务新目录权限前件处拒绝，未构造或执行 provider 计划。完整 source、实际 stdout/stderr、H 记录与各代源身份保留在相邻原包。

权限修复 V1 在目录成员集合检查拒绝，0 修改；类型化文件接口明确拒绝读取 runtime sidecar。V2 仅接纳目录列表中原有的 32 个精确 sidecar 名称，未读取其内容或 metadata。一次 V2 实际成功完成 3 个目录及 6 个源文件的权限修改；38 个源文件合计 823324 字节的内容、inode 和 mtime 保持，完整前后读数与 9 项 fchmod/fsync 返回值均留存。Root 对原始双流逐字节及冻结规格执行 449 项保存证据核对，无第二次修复执行。

修复后的唯一新 before 检查仍退出 1：生产入口已变为 bb44c7f3…，不再是冻结的旧入口。错误发生在第一次入口内容 SHA 前件，早于 front 加载、计划构造和 provider。当前入口增加的 qiqian metadata prechild 委托链完整保留，后继 V4 必须接到新链。

上述成功只闭合本次权限前件。生产入口尚未由本任务 CAS，原 joint science 未重新上传或启动，normal close 尚待真实计划与既有所有权和缺席条件。

公开 H launch/terminal 为明确标记的无 nonce 投影。旧投影的 uint64 request_fingerprint 经 JS Number 解析可能舍入，不作为精确身份；使用保留的 request_digest。含 nonce 的完整原始 H 收据另行私有保存。SOURCE_ONLY 包中的状态和未执行描述按冻结时点原样保留。
