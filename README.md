# Douyin Toolkit

抖音直播间监控、弹幕采集、直播录制、作品下载一站式工具。

## 功能概览

- **直播间监控** — 多房间并行监控，自动检测直播状态（直播中/未开播/已结束）
- **弹幕采集** — WebSocket 实时接收弹幕，支持筛选导出 CSV
- **直播录制** — FLV 录制 + 自动转封装 MP4，内置 ffmpeg
- **作品下载** — 单作品/用户主页/关键词搜索三种模式，附带评论 CSV 导出
- **Cookie 管理** — 多账号独立管理，启用/禁用自由控制
- **深色主题** — 基于 QFluentWidgets 的 Fluent Design 界面

## 快速开始

### 下载运行

从 [Releases](../../releases) 下载最新版 `douyin_toolkit.exe`，双击即可运行。

### 准备 ffmpeg

录制功能依赖 ffmpeg，需自行下载并放到 `ffmpeg/` 目录：

1. 下载 [ffmpeg Windows 静态构建](https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip)
2. 解压后找到 `bin/ffmpeg.exe`，复制到项目 `ffmpeg/ffmpeg.exe`
3. 目录结构：`ffmpeg/ffmpeg.exe`

> 由于 ffmpeg 体积过大（约 120MB），不跟随仓库上传，已通过 `.gitignore` 排除。

```bash
# 1. 安装 Python 3.13+
# 2. 安装运行依赖
pip install -r requirements.txt

# 3. 打包依赖（仅构建 exe 时需要）
pip install Pillow pyinstaller

# 4. 运行
python main.py
```

### 打包为 exe

双击 `build.bat` 自动打包，输出到 `dist/douyin_toolkit.exe`。

## 技术栈

| 层级 | 选型 |
|------|------|
| 界面 | Python 3.13 + PyQt5 + QFluentWidgets |
| 数据库 | SQLite 3 |
| 视频 | ffmpeg（静态编译） |
| 签名 | a_bogus（本地 DLL） |
| 打包 | PyInstaller |

## 数据存储

- **数据库 & 配置**：`%APPDATA%\DouyinToolkit\`
- **录制/下载目录**：可在设置中自定义
- 所有数据本地存储，不上传云端

## 版本

当前版本：**v1.0.0**

版本号遵循语义化版本规范：`主版本.次版本.修订号`

## 许可

MIT License