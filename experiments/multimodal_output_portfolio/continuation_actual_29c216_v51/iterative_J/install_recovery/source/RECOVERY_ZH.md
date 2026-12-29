# 迭代 J 源安装的有界恢复控制

本包仅恢复源码安装。科学源仍为 b60f618621feca5e2917fe5b393478d5a3de390426948ea01a06db9d19bb2553，科学 root、数学、矩阵、接受门和资源不改；未执行任何恢复器、候选或科学函数。

## 已有实际事实与允许修复的范围

原安装作业 1a2bf1f3ba3-49c7-e45e 在 300 秒 work 截止退出。完整失败报告 410774 字节 / 79bd253a399d76a3e08ae556a7084d89b9bcf6107c6e3f2efa3ce0db168cd063，报告 779 件完成、341 AST，最后已记录文件 source/run_once.py。这不是科学失败。失败栈在 write 行 96；仅凭栈不判定总耗时的唯一原因。

完整冻结清单为 783 件、342 Python 文件。剩余四件按原排序为 source/tl_report_shape.py、templates/BINDING.template.json、templates/NORMAL_REQUEST.template.json、templates/ROOT_REVIEW.template.json，总原字 20017 字节。第一个可能已完整写入但原函数尚未返回；恢复器不预填它已存在。

恢复器先核原失败报告全字与 source manifest、779 件已记录集合及每件原 pin/stat，再扫描真实目标全集。任何现存文件都必须是完整冻结原字、regular/single-link、无路径或叶 symlink；已记录件 stat 必须仍与失败报告相同。任何额外源文件或未知目录、缺失已确认件、现有半写件、非同字文件均失败，绝不覆盖、删除或宽泛忽略。

只对四件后缀中真正缺失的文件使用 O_EXCL 创建。已存在同字但未进入旧报告的文件保留原 inode/metadata，只补文件 fsync。新文件先各自 fsync；受影响的有限目录收集后按由深至浅仅同步一次，不反复同步所有祖先。原 779 件不重复写入，也不重复对每件父目录 fsync。

## 完整成功条件与资源

成功必须全 783 件重新读回并匹配完整 MF，全部 342 Python 只 AST/compile；原 733 件父源全字及 stat 在前后两个全集中完全一致；恢复前已存在的每个目标文件在最后仍同字、同 stat；旧 INSTALL_RESULT.json 原字/stat 不变。没有科学调用、候选导入或自动重试。

source 原字合计 11977468 字节；父源合计 11427791 字节。主要完整读回量上界为 2×target+2×parent=46810518 字节，另有原 MF、四件补写读回、两个小输入原件与控制结果；程序逐文件界 16 MiB、source 全集 32 MiB、namespace 4096 项、stdin 1 MiB。控制结果含完整前后清单，受 16 MiB 写入上限约束。内存仍 256 MiB，CPU soft/hard 240/300 秒；work/close/absolute 为 300/60/360 秒，normal 为 420 秒。该上限不是成功用时保证。

work handler 先设置唯一 min(entry+360, now+60) 的不可捕获退出截止，再抛工作异常。退出计时器贯穿结果保存、stdout flush 与 os._exit。CPU/硬 wall/保存失败只保证已有 durable 前缀，不承诺失败时一定存在完整恢复结果。

## 独立控制身份与执行入口

新 key/root：ndu-shared-W-iterative-J-install-recovery-29c21622-v1。新控制目录与原科学目录并列，保存 RECOVERY_PACKET.original.json、INSTALL_RESULT.failed.original.json、INSTALL_RECOVERY_RESULT.json。原失败文件不覆盖，新科学输出不创建。使用 NORMAL_REQUEST.json 原封请求，正式 stdin 为 RECOVERY_PACKET.original.json；root 独占实际调用与成功准入。

本包 source/RECOVER_INSTALL.py 为真实源脚本；NORMAL_REQUEST.json 内 -c 源与该文件逐字相同。没有运行 builder 或候选。源码原 783 件不含本恢复控制，因此其科学 MF 完全不变。
