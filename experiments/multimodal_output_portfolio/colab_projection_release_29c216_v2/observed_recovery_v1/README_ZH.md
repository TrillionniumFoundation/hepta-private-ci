# 原始四模态输入恢复

此目录从 Git 已提交的完整 SOURCE_READ 原件恢复原 ordinal 2/3（P18_08/P31_06）的八份 observed payload，未重新生成媒体。RECOVERY_RESULT.original.json 列出每份原 Git blob、源机器路径、长度和 SHA256；FETCHED_OBJECTS.json 绑定取得这些 blob 时的分支 commit。

原件总量 95,694 字节。observed/02 与 observed/03 分别包含文字、图像、声音和视频，编号顺序为 0/1/2/3。originals 中保留完整工具返回，base64 解码必须等于对应原始字节。

PACKET_BINDING.original.json 引用已实际完成的 GC V1R1 原结果中的两份 packet identity；它没有新调用 encoder。实际 F/NDU 接线仍须再次通过原始 packet 类型、输入 SHA 与同点 embedding 校验。
