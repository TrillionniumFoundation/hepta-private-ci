# Local law launcher V2：首入口前失败的最小修复

## 结论与范围

V1 在采集 `math.__file__` 时失败。完整 stdout 只有 deployment_complete 和 owner_complete；owner 保留 AttributeError、完整 traceback、15 个部署文件前后相同身份以及无 output 的产物表。科学模块尚未进入，因此本事件没有产生 FD、VJP、proper-score 或数值方法的通过/失败结果。原件、原请求与原失败保持不变。

本 V2 只更改 source/launch.py 的运行时身份处理，另为隔离部署更改 owner 的 root 常量及资源文档的 root/key。其余 11 个运行文件、两个候选、参考、固定 case、check_menu、所有阈值、计划计数与科学预算逐字保持。新 root/key 为 ndu-local-law-vjp-282018-v2；没有自动重试或覆盖 V1。

## 原失败绑定

- V1 source bundle：92607ef277b18b9e50bc3c202a5993cba2f79e66，112298 B，SHA256 2203c4edaa377d7310e4ef0e5cd2459cde0f45a4d2549b7d59b662900ccd5c36。
- V1 deployment bundle：e7744834b26ae3f65b0360141be1dbdc6ed83441，220188 B，SHA256 b075291d90a8dae6bdfcd0dd95c00048b26e29442d06dfca1c480926ebdc0b22；其中保留原 request、stdin、owner 与 freeze。
- V1 stdout：7e0be98be1203977043d817115aab52dffc93cab，18891 B，SHA256 48f866e817b1b5f3eeb34e0050b2bd11e0b9d7e51850dd4e6969571251f2791b。
- Root 提供的实际 H：rog/1a2c1cea686-49c7-15de4，digest 5f3f8ea99dca61add8b7bbfd3c3026a2a5227b2b59eebad4488da48eb101ab7b，fingerprint 字符串 6863361216283828653；终态 1，full/durable EOF。这里的 H 状态是 Root 的原件回收结论，本审计不冒充另一次 H。
- 原 request：98556 B / acdfd36b35b23b1a5bfe87f4d02776aa7048f2ebe7d3e52c84ac498e53baa774。
- 原 stdin：86929 B / 365f6e4ed5988d4dfd6b6e47f6039e7c1a074be743309c1c9b4821f145113d93。

## 运行时身份的两分支

有 math.__file__ 时继续按该实际文件路径收取 metadata、长度与 SHA256。没有该属性时，必须同时满足 math 在 sys.builtin_module_names、math.__spec__.origin 为 built-in、loader 为 BuiltinImporter；任何其他无文件模块均拒绝。

内建分支把 sys.executable 的真实路径与 /proc/self/exe 解析结果相接，并记录当前 Linux 可执行映射中的 libpython、libm/libmvec、libc/musl 实现文件。每个映射的设备号与 inode 必须等于读回文件 metadata，文件内容在读取前后 metadata 相同。Python、已选择库、模块 origin/loader/内建列表在科学入口前后再次相等。

这是运行时身份绑定，不是 libm、非线性函数、浮点舍入或数值正确性的证明。没有独立映射文件时只留下已核的实际解释器及空映射表；不把空表推断为某一种链接方式。该分支仅支持固定 Linux 路由。

每个二进制身份读最多 32 MiB；每个 before/after snapshot 合计最多 64 MiB，二者合计仍为原 128 MiB。文件按采集前长度有界读取，短读或 metadata 变化拒绝。每次 /proc/self/maps 元数据读最多 1 MiB，加一个超限探测字节；两个阶段最多 2 MiB 加两个探测字节。此项只补足 launcher 身份元数据账，不改变科学 60 秒合作线或 H 120 秒 / CPU100 / 512 MiB。

## 首错、失败路径与未验证范围

运行时 before 失败仍由 owner 保留完整 traceback 与 15 个部署文件前后身份，科学入口计数仍为零。科学已开始后，运行时 after 失败进入原 launcher cleanup_errors 并强制非零退出，不能掩盖原科学 first_error。原 runpy 唯一模块入口、invalidate_caches、-I -B 启动与 create-only root 均不变。

本次只运行 JSON/UTF-8 身份、AST、源码差异和整数计数检查。没有运行该 launcher 的任何分支，没有 import 候选/参考/模型，没有新 H，没有改普通 Git ref。完整源审不等于新实际成功；V2 是否入场和资格是否通过必须由 Root 的新独立请求产生。

## 交付结构

SOURCE_BUNDLE 保存 V2 完整源、协议、预算、AST/原件审计、最小 patch、V1 source/deployment 原包及完整失败 stdout。DEPLOYMENT_BUNDLE 是实际新请求与 payload；部署只包含 12 运行文件加 SOURCE_FREEZE、PROTOCOL、RESOURCE 三件，不把历史原件送入科学源目录。
