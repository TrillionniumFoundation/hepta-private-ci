# EPIC16 原视频下载实际启动与根审

本阶段已通过正常 H 唯一启动；尚无完成或媒体验收结论。

## 源码及准备

最终 source e49ad76fce4e7f76b07b56b96b1f1a4be0fc9422，19699 B，SHA256 d6f723b9a77ee5dde761025fee150089031f471fb57d61b46a50c7c26a80f854。
ROOT 先前全文阅读402行主体；最终仅删除两处 ProxyHandler，逐字逆差核对，无其他源码变化。
最终合同与48行独审已全文读取；六件交付实际 bytes/SHA256/Git blob 由ROOT独立数据读取全部核对。
请求stdin与63302 B INPUTS原字相同，三份冻结输入保持；没有执行候选、AST、模型或科学重复。
首次正常source-create遇SSH连接关闭；随后binary_read确认为目录不存在，才重试create-only成功。
远端binary_read完整19699 B/eof及SHA相同，ROOT将全部base64解码后与源码逐字核对相同。
正常view观察新get_01不存在；源码自身仍在所有GET前使用独占mkdir，旧partial不会复用或清除。
所有工具失败和成功原文本随本提交保留，超53位时间/指纹数值没有重序列化冒充原件。

## 唯一实际进程

job：1a28a4bf1b0-774e-603d；host：desktop；正常systemd后端实际launched，reused=false。
request digest：797b2157ed491750ae9e8864f39d7d4a7ce513f3e00b0ff1ac53bb90975ae79c。
created_unix_ms：1797616562608；稳定key：epic16-original-full-get-20261218-v1。
外层900秒、1GiB、CPU100%、nice15；源码共享840秒、4线程、每URL至多一次GET保持。
固定16件预期1956384776 B；全长、publisher MD5、完整落盘读回SHA/MD5必须共同通过。
实际结果仍须沿该job正常只读接收；未知或失败不自动重发。

## 原HEAD历史与后续限制

绑定的7a45原HEAD接收记录当时写terminal pending，原件保持不改。
之后已取得同HEAD job的exit.json、exit.witness.json和started.json，正常只读原件证明exit0及14206/0日志完整；独审列明三个Git身份。
GET成功也只闭合原件传输；解码、PTS窗口、自然64次encoder、训练收益及真实计算成本仍需各自证据。
