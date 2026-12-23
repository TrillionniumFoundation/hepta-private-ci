# 两段普通字节 staging

本组只复制已冻结文件，不导入任何候选、NumPy 或数值函数；H 请求均是原配置 host=rog、/usr/bin/python3.14、-I -S -B -、60秒、512MiB、CPU100、nice10。科学请求仍另用原venv、180秒合同。

固定 base 为 /home/qian-qi/.cache/ndu-joint-step-qualification-282018167c22-v1。原 runtime_metadata_v1/NUMPY_FILES.json 保持原SHA 29a20b00460d9c44dba560eb9e815594e7db6d462429ebc1573d0f90e61071ca，首末只读核对；没有删除、覆盖或改配置操作。

## 两段集合与容量

- part0：runtime_v1 下固定四件 RUNTIME_BASE.json、RUNTIME_EXTRA.json、NUMPY_FILES.json、NUMPY_METADATA_ACTUAL.json，原文件共656085B。只新建 runtime_v1 和闭包外 byte_transport_v1。
- part1：source_v1 的九源+freeze，source_v1/references 的五机械副本，execution_v1 的三源+freeze，receipts_v1 的两真实publication，共21普通文件；另建空 outer_cache_v1。
- run_v1、child_cache_v1 在两段执行时都必须不存在。part0要求所有五个新目录尚不存在；part1要求四个非runtime新目录不存在并复核part0四件完整身份。
- 每成员单层base64，整个canonical JSON不再base64。CAPSULE_JSON用Python字符串字面值嵌入stdin；外层capsule SHA覆盖其完整UTF8，inner SHA逐成员覆盖普通文件原字节，独立记录完整stdin SHA。
- builder强制capsule<=950000B、实际H stdin<=983040B，低于工具1MiB界。原runtime四件约875kB编码，实际大小由builder记录；不得用估算替代实际门。
- 两段均固定科学freeze SHA26790f10dd98f3ad6fbf0c382ecc4abb7772f13bb2454c054772872f6ea1fe35；part1还核真实执行freeze、两publication字段与源码/引用字节链。

## 顺序与真实退出

1. root审阅这两个小helper。build_capsules.py --part 0只构造本地capsule/request，不启动H；part1要求已实际source/execution publication及执行freeze。
2. 新staging/partN目录保存CAPSULE、STDIN、REQUEST.private、MANIFEST；全部create-only，首末input字节一致。局部原始H请求含完整stdin，不能省略或替换实际stdin后冒用其SHA。
3. 经root确认的原part0请求实际执行一次，收到真实H0及双EOF后，核返回文件身份，再顺序执行原part1请求。unknown只读原identity，失败保留部分树，不换key重提或覆盖。
4. stage_bytes.py在任何目标写入前完整解码/验证所选全部成员，并检查目录不存在；仅Path.mkdir和open(xb)普通文件写入，flush/fsync后重新读SHA。不能向source/runtime封闭树调用会生成锁文件的工具写入。
5. 两段内部50秒绝对预算，不保证文件系统调用可被合作式抢占，外部H60秒承担终止。result与stdout之后仍检查deadline。任一早期/末期I/O失败可能只有H真实失败与partial，不能凭已有RESULT宣布成功。
6. 科学之外的byte_transport_v1/partN_RESULT.json记录内外SHA、成员身份、原metadata首末同、stage wall/CPU；真实H终态/完整stdout/stderr由调用方另存。helper_sha256由本地构造绑定并与实际stdin身份一起审阅，不冒称stdin能自证自身。
7. stage全部成功后再按原正式REQUEST执行科学；本两helper无数值运行或权限授予功能。库、source、Owner和任何预算不修改。

源冻结及publication原件均保留；不将派生stage receipt替代真实发布或科学退出回执。
