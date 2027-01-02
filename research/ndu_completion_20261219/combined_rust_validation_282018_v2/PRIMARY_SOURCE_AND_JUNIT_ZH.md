# 官方锁定源码、JUnit定位与读范围

## V8

原fixed327 Cargo.lock锁v8=150.4.0；setup-rusty-v8选择ptrcomp_sandbox_release并验证配对archive/binding SHA。两文件原字保留，本后继未改。
denoland/rusty_v8 v150.4.0的Cargo.toml blob d73af077ca2fa3f012158d498e14b18055e01f54；v8 gitlink指向denoland/v8 ac1e23989121713ca642f6650b34deff7b686896。

实际常量以include/v8-internal.h为准，不能取sandbox.h早期示意图：
- cage base alignment=2^32=4GiB；
- 默认x64 sandbox=1024GiB；
- 每侧guard=64GiB，尾部另加224GiB；
- sandbox.cc true_size=1024+64+64+224=1376GiB。
- AllocateSubspace→OS::CreateAddressSpaceReservation→OS::Allocate；platform-posix.cc先申请size+alignment-page_size，再释放头尾，所以对齐临时申请<1380GiB。
- 另有第一4GiB加一页的Smi保护区和正常程序映射；它们不是相同物理内存开销。
- 默认主体失败时原代码逐次缩至8GiB下限。旧8GiB RLIMIT_AS还必须容纳程序本身，无法把该最低主体连同其余映射完整装入。

主要范围：v8-internal.h164–168/218–319；sandbox.cc190–214/245–329；virtual-address-space.cc141–159；platform-posix.cc465–497/710–728。
完整文件保存不扩张成整个V8源码审计或实际host二进制同一性证明。
官方源：
https://github.com/denoland/v8/blob/ac1e23989121713ca642f6650b34deff7b686896/include/v8-internal.h
https://github.com/denoland/v8/blob/ac1e23989121713ca642f6650b34deff7b686896/src/sandbox/sandbox.cc
https://github.com/denoland/v8/blob/ac1e23989121713ca642f6650b34deff7b686896/src/base/virtual-address-space.cc
https://github.com/denoland/v8/blob/ac1e23989121713ca642f6650b34deff7b686896/src/base/platform/platform-posix.cc
官方背景：https://v8.dev/blog/sandbox 。

## nextest 0.9.111

锁定tag cargo-nextest-0.9.111的default-config.toml将store.dir定义为workspace-relative target/nextest，并附加profile名。
core/imp.rs make_profile实际执行workspace_root.join(store.dir)，再push(profile_name)。
elements/junit.rs JunitConfig::new再将junit.path拼到store_dir。
固定仓库codex-rs/.config/nextest.toml没有store覆盖，local的junit.path为junit.xml。原just test设置NEXTEST_PROFILE=local；run-nextest.py的scoped metadata保留原workspace_root，没有store override。

因此本次正确位置唯一为：
<validation checkout>/codex-rs/target/nextest/local/junit.xml

CARGO_TARGET_DIR仅是此任务Cargo编译目标目录，不是上述锁定nextest的报告根。新suite只改路径和来源字段；原freshness、16MiB上限、完整原XML和成功命令必须写新报告的门保持。
原缺失JUnit不能由这个推导补造。

主要范围：default-config.toml全文；core/imp.rs216–242、359–432、790–809；elements/junit.rs全文；原run-nextest.py381–434；仓库nextest配置全文。
https://github.com/nextest-rs/nextest/blob/cargo-nextest-0.9.111/nextest-runner/default-config.toml
https://github.com/nextest-rs/nextest/blob/cargo-nextest-0.9.111/nextest-runner/src/config/core/imp.rs
https://github.com/nextest-rs/nextest/blob/cargo-nextest-0.9.111/nextest-runner/src/config/elements/junit.rs

## systemd、setpriv及实际准入

systemd v255 src/run/run.c1535–1723的start_transient_scope把调用进程PID放入scope，StartTransientUnit mode=fail，等待job，然后exec。--scope沿用调用环境，但添加INVOCATION_ID；sudo也可能改变环境。
新外层显式恢复原身份/PATH/INVOCATION_ID，并在owner逐项实际检查原环境摘要；若仍有差异就拒绝，不放宽。
systemd --uid/--gid不直接证明补充组恢复，所以用setpriv的明确--groups。util-linux v2.39.3 setpriv.c445–482/995–1062读到real/effective/saved UID/GID、setgroups和最终execvp顺序。
这两份版本源是API依据，不冒充本次尚未执行runner上的实际可执行文件。实际limits/membership/identity才是准入证据。

https://github.com/systemd/systemd/blob/v255/src/run/run.c
https://github.com/util-linux/util-linux/blob/v2.39.3/sys-utils/setpriv.c
https://docs.kernel.org/admin-guide/cgroup-v2.html
https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html
https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html

memory.max和swap.max是物理记账控制；内核文档明确memory.max可能短暂超出。单凭systemd-run返回不证明实际限制，故新owner读取/proc/self/cgroup及所有实际控制文件。

## 证据口径

所有固定源完整字节与Git对象身份见PRIMARY_SOURCE_INDEX.json。失败404定位尝试未当成成功读源。实际源码以成功取得的v8 gitlink与完整文件为准。
完成源码构造、AST、原五helper同字、命令/输入/范围不变检查；未import或调用controller/scope/CI。上游来源读审不等于新运行准入已经完成。
