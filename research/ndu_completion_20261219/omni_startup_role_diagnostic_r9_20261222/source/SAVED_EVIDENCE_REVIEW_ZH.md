# R8 startup role：已保存证据与一手来源
状态：只读结果审阅与新诊断候选；没有新分配、模型运行或来源门放宽。

## 1. R8 事实

- 固定发布 f16e86955fd1c8f355ce3796a2f23cfd3638a774；provider ac74028e-4078-4145-b240-e35249c0bb6f 实际 failed/1，控制 CLI 实际 0。原 release 1a2a22d63ed-d253-11bba 实际 0、phase released。
- 原包 3,370,196 B，SHA256 553c5ee2361ec684cde295103cc91785f1fe6a638e3c5f519177c892b0a229d2；185 个普通成员、24,580,840 展开字节。两层 manifest 完整回读通过，未重跑任何源。
- imports.rejection.json：467 B，027472eef6e0b5f6c10e49685f3b1502370702594ffef460eb9251319b321445。
- 模块 sitecustomize；原 filename /usr/lib/python3.13/sitecustomize.py；resolve 路径 /etc/python3.13/sitecustomize.py；module_loop；规则 unowned_loaded_file_outside_declared_system_roots。
- imports.modules.json：1,239,554 B，729df501c9fd9495883817862a520f59df1743393847c0ff9f60b9fef8dba159，10,064 个模块。admission_checked=false；不能把完整快照当作全部模块已通过。
- worker 命令是 /usr/bin/python3 -I -B -X pycache_prefix=<新目录> worker.py …，没有 -S。site 原路径为 /usr/lib/python3.13/site.py。
- 四个环境观察一致记录 CPython 3.13.18、GCC 13.3.0、Linux-6.6.159+-x86_64-with-glibc2.39。解释器 6,536,120 B，SHA256 dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f。
- 原 archive 中没有 sitecustomize 内容副本、目标 hash、os-release、dpkg owner/version、逐层 lstat/readlink 链。resolve 的最终路径不能代替这些记录，也不能据 glibc/GCC 猜测发行版。
- R7 原失败没有文件路径；本次定位只属于 R8，不能补写 R7 原结果。

## 2. 现有门

R8 loaded_closure.py 21,871 B / 33d5a85050ffc0f99b3bda2752d976d2fe2a26a9f05b6a78da824d82f16831d9：
先 resolve(strict=True)，第三方目录走完整官方 wheel/RECORD；其他文件走 _provider_system。
其声明根只有 /usr/lib、/usr/lib64-nvidia、/lib、/usr/local/lib/python3.13，并检查 root owner、不可组/其他用户写、文件字节与后续稳定性。
provider OS/Python/driver 本来就是显式信任边界，并没有宣称这些文件来自官方 wheel。
R8 对 /etc 目标的拒绝符合现有合同；不能只因出现了一个路径就把它加入允许范围。

## 3. 一手资料能支持的结论

[Python 3.13 site 官方文档](https://docs.python.org/3.13/library/site.html) 说明普通启动自动导入 site，随后尝试 sitecustomize；-S 才禁用该自动步骤。
[Python 3.13 命令行文档](https://docs.python.org/3.13/using/cmdline.html) 明确 -I 含 -E、-P、-s，不含 -S。R8 命令保留全局 startup hook 与此一致；这不是该文件内容的证明。
[Debian trixie amd64 libpython3.13-minimal 文件表](https://packages.debian.org/trixie/amd64/libpython3.13-minimal/filelist) 同时列出 /etc/python3.13/sitecustomize.py 与 /usr/lib/python3.13/sitecustomize.py。
[固定 Debian python3.13 3.13.5-2+deb13u5 打包规则](https://sources.debian.org/src/python3.13/3.13.5-2%2Bdeb13u5/debian/rules/) 的安装段复制 debian/sitecustomize.py 到 /etc/<PVER>/，并从 stdlib 位置建立链接。
该固定 Debian 源只证明一种官方安装布局；它既不匹配本次已观察 3.13.18 的版本身份，也不证明 Colab 的发行版、源包、文件字节或链接链。
直接取该版本 sitecustomize.py 的两个 URL 返回不可访问；不使用猜测内容、论坛片段或其他版本 hash 作为本次放行依据。

## 4. 下一步的最小信息缺口

新候选只读取精确 startup 角色、os-release 和四个 Python 包的局部系统元数据；不安装依赖、不运行原 imports closure、不加载模型。
保存原始链接文本、每层目录/节点身份、只读 root 权限、普通目标原字节及 SHA256、site.py 原字节、实际解释器、候选 dpkg owner/version/conffile 行。
缺失 owner 或不同链接仍原样保留；本机 dpkg 元数据只作为观察，不能自称官方来源验证。
待新观察与精确官方包/源对应后，再由独立版本实现窄角色规则；当前 R8 及其 SYSTEM_ROOTS 不变。不通过 -S、删除模块或热替换来规避原门。
