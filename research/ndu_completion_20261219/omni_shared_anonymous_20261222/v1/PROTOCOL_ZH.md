# shared-anonymous data 候选合同（SOURCE ONLY）

父 source_publication=c2d8f18d4fe9abeede28ac070a0022b5ac11c461；父 loaded_closure.py 为 37,783 B / 70819b73df950d156c8e5b5c8fd5f05eca9689dfb8c2e115afc1d4afb295f78c。

## 实质变更

新增 shared_anonymous.py，loaded_closure.py 只接入数据分类与诊断。生产模块导入时同时导入 stdlib ctypes/mmap，它们须被既有模块来源门实际消费；不将 stdlib 来源仅凭名称放行。

只有原 maps 精确 /dev/zero (deleted) 行会进入候选。先保留原完整 maps，再解析范围；其它 deleted 行原样拒绝。没有候选行时不创建参照。

存在候选时，一个短寿命 4 KiB 自有 MAP_SHARED|MAP_ANONYMOUS mapping 绑定当前 internal shmem backing dev。ctypes 仅取自有 buffer 地址，不读他人映射。每阶段最多一个参照，退出 context 必关闭；构造中失败也尝试关闭并保留第一异常。

候选每段必须 rw-s、offset 0、page-aligned、1页至16 MiB、非零 inode且不同于活参照、dev同参照；总≤64段/64 MiB。不能硬编码历史 dev 或 inode。map_files 只 readlink/lstat，不跟随链接、不打开 backing/设备、不读内容。

一次完整有界 maps 重读跨越所有候选，逐段字段全等；链接前后精确等于 pseudo 名。任何权限/不存在/种类/竞态/限额/超时异常均永久失败，不依据 EPERM 放行，不换路径猜测。

## 完整记录与费用

继续使用父 _write_diagnostic 的原 32 MiB 总观察预算及 8 MiB 单次原始 maps 上限。额外保存 label.shared_reference.maps.raw、label.shared_checked.maps.raw、label.shared_anonymous.json，均计原预算；未抬高 HTTP、wire、128 MiB单文件、setup1200/总3600或其它资源限额。

所有新内存/读表/链接查询/日志成本都在原 worker 单调时钟内；不是科学 tensor forward/MAC。4 KiB是申请的参照映射 extent，不声称整个观测逻辑只用4 KiB RSS。

新 JSON 明列采样分类、参照构造及 kernel release、候选完整字段、backing inode与proc链接inode的区别、probe_closed实际值。每个候选读/检查失败给出具体范围；全局参照或快照失败无假造被拒行。

I/O失败不会改成成功。若规则失败后末尾日志也失败，保存/抛出最先的规则异常，并把日志错误锁存在 diagnostic_errors；若只有日志失败，则日志错误本身使观测失败。关闭失败也不生成“已关闭”成功值。

## 保持原有边界

原 _loaded/distribution/preimport/普通provider system/四设备门不变。新分类不称 code identity、包ABI、创建者库或连续不可执行证明；也不覆盖未来mprotect、旧任务或未观察地址。受信provider内核/当前进程来源是明确边界。

旧失败、321件原件、三次首次fetch失败和第一次字节比较器失败全保留。先做固定有限本地资格；root 发布精确源码/freeze/receipt后，才能派发后继完整profile。当前不allocate/run、不安装、不改原件或Git。
