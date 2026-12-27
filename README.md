# 唱歌 AM（SingAM）

Windows 本地实时人声消除工具，版本 1.1。用于对用户已能正常播放的音乐做实时音量处理，不下载或保存歌曲，不需要提供 Apple Account 或 API Key。

## 功能

- 轻量模式：使用立体声中心声道处理，低延迟，可能同时削弱居中的乐器。
- AI 模式：使用 MDX 模型进行伴奏分离，CPU 推理；界面标注约 10–11 秒延迟，具体效果依电脑而定。
- 原唱音量 0–100% 调节，提供去人声、保留少量原唱、恢复原唱三个预设。
- Windows 共享模式音频设备读取与输出；通过 VB-CABLE 路由声音。
- 使用 Tkinter 图形界面，无需另装播放器或登录账号。

## 文件

| 文件 | 用途 |
| --- | --- |
| `sing.pyw` | 图形界面、设备选择、本地设置与启动控制 |
| `engine.py` | 轻量和 MDX 处理、重采样及播放 |
| `audio_win.py` | Windows 音频设备和 WASAPI 读写封装 |
| `Install.cmd` / `setup.ps1` | 安装 Python 环境、依赖、模型和启动入口 |
| `Start-AM.cmd` | 启动程序 |
| `Install-Cable.cmd` / `cable.ps1` | 下载并验证官方 VB-CABLE 安装程序签名，交互安装或卸载驱动 |
| `Uninstall.cmd` | 调用安装脚本的卸载模式 |

## 安装（Windows）

1. 安装可运行的 Python 3.12（需能使用 `python` 命令、venv 和 Tkinter）。将此仓库源文件下载 ZIP 后解压到 **`E:\桌面\唱歌 am`**。原安装脚本严格检查此路径；不会自动接受其他目录。
2. 双击 `Install.cmd`。安装脚本在此目录下创建 `.bench`、`runtime` 和 `models`；安装 `audio-separator[cpu]==0.49.2` 及 `soxr`，其他库由依赖解析安装（包括 NumPy、Torch、ONNX Runtime）。需要网络下载依赖和模型。
3. 首次使用如没有 VB-CABLE，双击 `Install-Cable.cmd`，确认管理员授权，在官方安装程序中选择 Install Driver，然后重启电脑。驱动需要写入 Windows 系统位置，不在 E 盘虚拟环境内。
4. 启动 `Start-AM.cmd` 或安装时生成的快捷方式。在 Windows 音量混合器中，把 Apple Music 的输出设置为 CABLE Input，系统默认输出保留真实耳机或扬声器。进入程序后开启人声消除；高级设置可选择输出设备及处理模式。

此软件不修改 Apple Music 本身。请仅用于有权播放和处理的音频。

## 卸载

关闭程序，先在音量混合器将 Apple Music 输出恢复为默认。双击 `Uninstall.cmd`，或从 PowerShell 执行：

```powershell
& "E:\桌面\唱歌 am\Uninstall.cmd"
```

脚本检查安装标记与目录安全性，移除专用环境、缓存、指定模型、程序文件、设置、快捷方式及应用注册信息。如果此前通过脚本安装了虚拟音频线，按提示选择 Remove Driver 并确认。脚本保留重装包（如果存在）。不建议直接在需要保留源码的 Git 工作树里执行卸载；可将源码下载到单独的运行目录。

## 模型与依赖

安装脚本会下载当前实际使用的 `models/UVR-MDX-NET-Inst_HQ_3.onnx`。卸载脚本还识别早期测试中的 `vocals_mel_band_roformer.ckpt` 等模型和配置，但当前 1.1 版引擎只加载 MDX ONNX 模型。模型、虚拟环境、音频驱动、运行缓存与个性化设备设置不纳入源代码仓库；从官方安装/下载渠道恢复。本次仅从已保存的 1.1 安装包整理源码，尚未核对原 Windows 目录中额外文件、模型体积及其分发许可，未改动原目录的任何模型。

## 当前状态

原 1.1 安装包中的九个程序及脚本均原样保留。本次只添加 README 与 .gitignore；尚未在 Windows 上重新测试音频设备、安装或卸载。若出现设备占用、没有收到声音、卡顿或延迟，可先检查音量混合器和实际输出设备，再尝试轻量模式。
