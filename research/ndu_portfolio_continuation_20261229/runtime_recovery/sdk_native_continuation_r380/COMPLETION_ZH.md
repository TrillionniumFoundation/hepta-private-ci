# SDK 原依赖恢复与正常 Colab 续训通路

V3 唯一原执行已 exit 0：恢复 47 个原 native 文件共 171159035 B，并独立核验原已存在的 cffi 文件；48 个原文件共 171503715 B 全部回到原 RECORD/轮包字节。版本与 dist-info 元数据未变，升级次数 0，修复脚本自身模型调用和 provider 分配次数均为 0。V1 信号终止与 V2 已存在文件失败完整保留，不改写为成功。

正常 SDK 之后成功完成原 request 的 plan、execute、inspect、collect。provider 为 Colab，600 秒普通 CPU 科学档，实际没有重新运行 g001 父模型工作。收回 28 个产物，无缺失；原 owner 与科学程序均已完成，科学结果在独立目录继续审计。资源记录是单进程约束，不宣称已经证明整个进程树的聚合配额。

另已从原完整 context archive 原样提取 3597523 B 的 CURRENT.context_ndu.pt，SHA256 3666b2c57055a86299e3e81bcf945e1f458b2f5588e81109cde4af8176851494。仅做标准库 ZIP/CRC/SHA 与完整写回校验，未调用模型、Torch 反序列化或 provider。此 48 Tensor 的 context 模型与 44 Tensor 的旧 g001 两臂架构分别保留，不能混用或补随机 head 冒充恢复。
