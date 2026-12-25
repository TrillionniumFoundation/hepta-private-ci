# Identity 文件读取上界：四项实际验证

固定源码提交 10ec35f532bfaf39dbe216876205b7a4f06d3bf2。H 1a2acd55f39-d253-25d37 实际退出0，完整、持久且终态确认；stdout 389 B、stderr 0 B，双EOF。

四项真实文件夹具全部通过：恰好上限的文件、stat后增长而不越读、零上限空文件、超上限时在payload open前拒绝。运行时首末5项来源完全一致，10次file attempts、34次read、15007078 B已返回。首错为null，cleanup为空。

Root全文读取并核SHA的原件为RESULT.json、OUTPUT_MANIFEST.json、TEST_OUTPUT.txt，总计19825 B。源码/full_common.py固定7424 B、SHA256 bd6bbb4448a17cc19734d04ee0e3f22525ee37c7db13b67326096e15a54966ee。本轮只执行Python3.14独立文件夹具；0模型/decoder/backend，未编译Rust，未声称完整stdlib字节profile或真实Python3.13音频运行环境通过。
