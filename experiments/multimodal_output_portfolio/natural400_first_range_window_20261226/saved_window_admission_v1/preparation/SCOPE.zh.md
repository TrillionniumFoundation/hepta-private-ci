# 原始已完成窗口的独立只读准入

V2 原 normal job 1a2b337f62a-d253-31615、child 和 outer 全部仍为 FAILED。其 9 次 GET、2 次容器打开、8 次 codec 已实际完整返回；最后 native AFTER 门发现原70库清单外的3个系统 ELF。该新程序不修改任何旧文件，也不把旧 validator 的未执行状态写成通过。

本程序仅对原完整32,713,359 B ZIP及729成员、原 source/manifest、原 normal 完整失败、31份已存typed返回、保存的HTTP/offset/ETag和PTS一致性执行只读核对。新增环境域明确列出3个绝对路径/长度/SHA，其余1548个原环境文件和原70映射文件仍逐字严格核验。新环境域必须获得独立Git源码发布和root输入绑定，不能用旧安装资格冒称原清单已有这些库。

新 window_validation.py 的旧代码主体来自原 range_validate.py：把资格成功门改为只接受这一次已保存的 post-return native-binding failure；PROCESS仍须FAILED且唯一已知错误、pending空、封口错空；Range请求头单独修正为正确 bytes=，响应Content-Range仍为bytes空格。旧 validator 未运行及其错误字面值永久保留。去掉对transport模块的导入，只复制原冻结常量，避免任何网络类在后处理中装载。

capture_validation.py 仅反序列化原typed对象，核31个原序号/名称、8个原codec返回和原8 payload原字、原图像/视频像素与原PCM返回一致、5项PTS coverage与音频midpoint摘要。不调用codec、PyAV、NumPy、private_windows、encoder或模型；不重做像素变换、音频插值、窗口选择或目标评分。未保存的内部decoder数据没有被重构。

3库来源已通过当时本地包记录交叉核对：libcap2:amd64 1:2.66-5ubuntu2.4；libnss-mdns:amd64 0.15.1-4build1；libnss-resolve:amd64 255.4-1ubuntu8.19。本地md5记录与独立读取实际文件一致。此前dpkg-query的15秒超时原件保留；后续纯标准库读取也保留正常终态。该来源证据不等于签名deb验证或历史安装认证，不据此修改原环境资格。

通过后只生成新schema natural400.saved-ranged-observation.v1、相同8个原payload字节和独立producer source/input身份。旧public/private manifest原字保留。全MP4 MD5仍未核验；仅沿HTTPS/强ETag/206片段一致性的原假设。它是P25_05一条原窗口的独立准入，不能替代尚未完成的另15条，也不是64 encoder forward或自然收益资格。

固定normal300秒、1CPU、1GiB、nice15；CPU120/130、AS768MiB、协作180秒；新输出32MiB、ZIP40MiB。一次固定key；任何失败只保全、不自动复跑。必须以完整正常exit0、PROCESS/PASSED、SOURCE_AFTER、RESULT、完整归档一起判定该新只读工作，而非由单项内JSON宣告原V2成功。
