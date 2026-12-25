# AUTH_KEYRING_LOCKED：现有会话的非凭据定位

## 结论

本次错误确实对应默认 SecretService collection 的锁定状态。已观察的运行环境中，会话总线存在、Secret Service 正常运行，环境地址也与官方 launcher 的约定一致；没有证据支持通过更换总线地址或启动缺失服务解决此问题。

唯一元数据检查为 `1a2970426aa-d253-25ee`，观察时间 **2026-12-21T05:12:41.912Z**，实际 succeeded／exit 0，stdout 2,392 bytes、stderr 0，输出完整且持久化。本次没有调用云 provider，也没有重新执行六候选 evaluate。

## 直接证据

- 实际 UID/EUID 都为 1000，用户会话 active、linger 已启用。
- 继承的 XDG_RUNTIME_DIR 与 DBUS_SESSION_BUS_ADDRESS 已等于正式 account launcher 为当前 UID 设置的值；运行目录与 bus socket 都存在，归当前用户所有。
- dbus.service、gnome-keyring-daemon.service 和相应 socket 均 loaded／active／running。
- org.freedesktop.secrets 已有 owner，进程为当前用户的 gnome-keyring daemon。
- 官方 Colab SDK 运行环境选中的 primary backend 为 `keyring.backends.SecretService.Keyring`；keyring 25.7.0、SecretStorage 3.5.0。
- 默认 collection 的元数据读取成功，`Locked=true`；没有配置另外的 preferred collection。读取到的三个依赖源码摘要与事先审阅版本逐项相同。

## 错误映射与操作范围

已安装的 `authorize_colab.py::preflight_keyring` 将 metadata 探测超时映射为 AUTH_KEYRING_PROBE_TIMEOUT，其他服务异常映射为 AUTH_KEYRING_UNAVAILABLE；只有 collection.is_locked() 返回真时才产生 AUTH_KEYRING_LOCKED。因此本次错误不能被写成通用“缺 D-Bus／缺服务”。

检查直接构造 `secretstorage.Collection` 并读取 Label／Locked 元数据。源码确认这条路径不创建 collection、不打开凭据传输 session、不搜索 item、不读取 secret，也不调用 unlock。未调用可能创建或解锁的 `get_default_collection`／`get_preferred_collection`。没有改变 keyring backend、认证配置、账号或持久会话设置；仅在该短进程内使用与正式 launcher 相同的两个总线环境值。

## 最小正常处理与边界

需要用户在原桌面会话的系统密码／密钥环界面，解锁**已经存在的默认 collection**。不要在聊天或命令参数里发送密钥环密码。当前没有依据要求新 OAuth、换账号、重建密钥环或更改认证配置，也不应关闭该锁定检查。

本次没有确认 collection 为什么被锁定；桌面活动状态不代表 collection 已解锁。解锁后仍须按正式 SDK 流程确认认证和资源可用性，不能提前承诺 ready。Kaggle 的三个 HTTP_ERROR 是另一条错误路径，此次元数据结论不解释它们。原 v4 请求仍保留 unknown；未对其执行任何动作。

`STATUS_PROJECTION.json` 保留最小非凭据证据。完整启动、终态、输出及安装源码读取原件另行归档；本目录不包含账号别名、邮箱、私有主机路径、连接参数或凭据。
