# 本次正式计划的认证拒绝出处

原计划H `1a29cf7426d-d253-9091` durable exit2，08:56:21 UTC 返回 `NO_READY_ACCOUNT / AUTH_KEYRING_LOCKED`。完整日志552B stdout、0 stderr；这不是模型、显存或依赖错误。没有形成PLANNED科学记录，没有allocate/upload/kernel调用。

实际已安装 `authorize_colab.py` SHA `2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9` 的 `preflight_keyring` 只检查 SecretService 元数据：核backend类型后，对preferred或默认collection调用 `is_locked()`；结果真才抛这个固定码。backend类型、连接失败、超时有不同错误码。

`account_launcher.py`（6fea463d…0726b）固定本人 `/run/user/<uid>` 的 XDG_RUNTIME_DIR 和 DBUS_SESSION_BUS_ADDRESS，依配置绑定账号服务名，并禁止legacy token回退。新GPU入口没有修改此源。`manage_colab.Backend`（1d7154e7…3ae1）先调用非交互authorize，成功后才创建正式Client读取inventory。

authorize有两次相同keyring前置检查：一次在get_credentials之前，一次在其后。固定错误码本身不区分哪次触发；不据此声称未读取任何缓存凭据或未发生认证HTTP。本次工具输出没有凭据。它能支持的是：本次正式账号授权未完成，当前owner/T4/active/费用没有获得可接受证据，绝不能拿旧快照补齐。

正常恢复前提是账号所有者经已配置OS SecretService会话解除该collection锁，然后再走正式路由；本次不读取或导出secret，不改keyring backend、账户、服务权限或原合同，不把历史未知重写为未执行。现有失败和原只读inventory的retired_unobserved独立保留。后续若恢复，须明确新的只读观察身份和原科学key，不能重放已fenced的旧inventory。
