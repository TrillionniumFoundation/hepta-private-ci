# /proc cwd 诊断修订的真实文件反例

## 实际范围

六项固定资格使用当前 UID 1000 自有目录、普通文件和一个符号链接。
拒绝由真实 chmod 000 权限产生，不 mock os.readlink/open，不扫描 /proc，不执行 Cargo、Native、模型或子进程。
P01 保留旧“直接 readlink 即失败”反例；P02 检查新诊断明确保存 unknown，不计作不存在。
P03–P06 保留已见旧根拒绝、两个精确 unit 拒绝、cgroup 不可读拒绝及其他错误拒绝。
仅调用 frozen Batch A 的三个窄 helper 和原有界 cgroup reader；完整 observe() 尚须未来真实 build 自己运行。

## 身份与预算

固定 /usr/bin/python3.14 的完整 7,477,160 字节及 SHA。
候选、三个原 v2 字节依赖和 runner 首末均完整读取；runner 期望大小/SHA来自唯一 REQUEST 的两个参数。
原三个模块仅载入函数定义；不调用旧 build 或旧 cache 读取/复制。
源码读额度 20 MiB、64 次；含 EOF，正常首末小于 16 MiB。
生产 helper 原字节账本另外保存，并要求不超过 64 次/16 KiB；没有假造返回字节。
H 30 秒/256 MiB/CPU100；源码工作20秒、最终25秒，stdout后再核期限。不是等待时长。
自有输出不覆盖旧文件；正常形成6个 fixture 成员、RESULT、OUTPUT_MANIFEST共8件。
最终完整库存上限16件/64 KiB；RESULT≤32 KiB、manifest≤8 KiB；符号链接只记录其文本，不读取目标。
源中实际记录的读、fixture调用与库存读范围分别声明，不称全部内核I/O。

## 失败与边界

每例开始先保存 started；首错停止后续例并保留 partial/not_run。
chmod恢复异常只进入 cleanup，已有主错优先；sources最终不一致会撤销passed。
最终期限已过仍尝试原有界失败RESULT，不延长预算；写入/库存/H异常以非零保留，不称完整成功。
若实际 UID/能力使chmod不能制造PermissionError，本资格拒绝，不模拟该错误。
六项通过只说明这些真实文件分支；不证明实际旧进程组已不存在，不证明旧根没有持FD写者。
新build仍须两个完整有限 exact-unit 观察、已见旧cwd拒绝及所有固定快照/独立复制/首末身份门。
旧H、旧RESULT、历史 process_group_absent=false 原样保留。

## 交付状态

本批仅 source-only，不调用测试/import/AST/H。Root独占物化、执行与发表。
