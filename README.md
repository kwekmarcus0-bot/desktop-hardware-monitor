# 桌面硬件监控悬浮窗 · Desktop Hardware Monitor Widget

一个轻量的 Windows 桌面实时硬件监控小工具：在屏幕角落悬浮显示 **CPU / GPU 频率、电压、温度、功耗、占用、显存和内存**，支持透明背景、多套配色和阈值报警。

> 适合游戏、跑分、压测时盯硬件状态。数据全部在本机读取，不联网、不上传。
>
> 关键词：Windows 硬件监控 / CPU 温度监控 / GPU 监控 / 桌面悬浮窗 / 游戏加加替代 / MSI Afterburner 替代 / LibreHardwareMonitor / PySide6

![预览](docs/preview.png)

## 功能

- **CPU**：P 核 / E 核实时频率、P 核 / E 核请求电压（VID）、Vcore 实际输出电压、总占用、Package 功耗、Package 温度
- **GPU**：核心频率、显存频率、核心占用、功耗、核心温度、显存占用
- **内存**：系统内存占用百分比
- **阈值报警**：温度、电压、占用、功耗、显存/内存达到预警值变琥珀黄，达到危险值变红
- **背景颜色**：默认深色、透明、淡黄、淡绿、淡紫
- **数字颜色**：默认配色、彩色、绿色、蓝色、紫色、橙色、粉色
- **透明模式**：去掉背景板，文字自动加深色投影，浅色壁纸也能看清
- **无边框置顶**：可拖动，位置自动保存
- **托盘管理**：显示/隐藏、窗口置顶、背景/数字颜色、退出
- **开机自启可开关**：右键取消勾选“开机自启”后，下次开机不再启动

## 界面与操作

| 操作 | 说明 |
| --- | --- |
| 左键拖动 | 移动悬浮窗，松手自动保存位置 |
| 右键悬浮窗 | 打开菜单：窗口置顶、背景颜色、数字颜色、退出 |
| 托盘图标右键 | 同上，另有“显示 / 隐藏” |
| 右上角 × | 隐藏到托盘 |
| 双击托盘图标 | 显示 / 隐藏悬浮窗 |
| 右键 → 开机自启 | 勾选：下次开机自动运行；取消：下次开机不启动（当前窗口不受影响） |

### 背景颜色

- 默认颜色：深色半透明面板
- 透明色：去掉背景板和分隔线，只保留数据（自动加文字投影）
- 淡黄色 / 淡绿色 / 淡紫色：浅色面板，文字自动切换为深色系，保证对比度

### 数字颜色

- 默认配色：白色数字 + 绿色 Vcore
- 彩色：每个指标一种颜色（CPU 频率青色、电压橙色、占用黄绿、功耗粉色、GPU 频率蓝色、显存频率靛蓝、GPU 占用紫色、GPU 功耗玫红、显存青绿等）
- 绿色 / 蓝色 / 紫色 / 橙色 / 粉色：单色主题

> 报警色优先级最高：达到阈值时始终覆盖主题色。

## 监控指标与报警阈值

默认阈值写在 `config.json` 的 `thresholds` 中，可自行修改：

| 指标 | 黄色预警 | 红色危险 | 参考依据 |
| --- | --- | --- | --- |
| CPU 温度 | ≥85°C | ≥95°C | i5-14600KF TjMax 100°C，常规满载 70~85°C |
| CPU 占用 | ≥85% | ≥98% | 持续满载提示 |
| CPU 功耗 | ≥150W | ≥180W | 14600KF 最大睿频功耗约 181W |
| CPU VID | ≥1.40V | ≥1.50V | 13/14 代长期建议不超过约 1.45V |
| Vcore | ≥1.35V | ≥1.45V | 同上，按主板实际输出更严格一档 |
| GPU 温度 | ≥78°C | ≥85°C | RTX 4060 Ti 默认温度目标 83°C、官方最高 90°C |
| GPU 占用 | ≥90% | ≥98% | 持续满载提示 |
| GPU 功耗 | ≥140W | ≥160W | RTX 4060 Ti TGP 约 160W |
| 显存占用 | ≥85% | ≥95% | 接近爆显存 |
| 内存占用 | ≥85% | ≥95% | 接近吃满 |

## 快速开始

### 环境要求

- Windows 10 / 11（64 位）
- Python 3.10+（安装时勾选 Add Python to PATH）
- 管理员权限（安装 PawnIO 驱动和注册计划任务）
- .NET Framework 4.7.2（Windows 10/11 自带）

### 安装

1. 下载或克隆本仓库：

   ```powershell
   git clone https://github.com/kwekmarcus0-bot/desktop-hardware-monitor.git
   cd desktop-hardware-monitor
   ```

2. 右键 `setup.ps1` → **使用 PowerShell 运行**；或在 PowerShell 中执行：

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
   ```

   脚本会自动：
   - 请求管理员权限
   - 检查/安装 PawnIO 驱动
   - 创建 `.venv` 并安装 `PySide6`、`psutil`
   - 注册并启动后台数据源任务 `DesktopMonitorWidgetBridge`
   - 注册并启动悬浮窗任务 `DesktopMonitorWidget`

3. 安装完成后，悬浮窗默认出现在屏幕右上角，以后开机自动运行。右键取消勾选“开机自启”即可关闭自启。

### 手动启动

双击 `start.vbs`，会在后台拉起数据源和悬浮窗，不显示命令行窗口。

即使已经关闭“开机自启”，双击 `start.vbs` 仍然可以临时使用本次；关闭状态会保持，下次开机不会自动启动。

### 卸载

```powershell
schtasks /delete /tn DesktopMonitorWidget /f
schtasks /delete /tn DesktopMonitorWidgetBridge /f
```

然后删除整个项目文件夹即可。PawnIO 驱动可在“设置 → 应用”中卸载。

## 配置说明

首次运行会自动生成 `config.json`。仓库提供 [config.example.json](config.example.json) 作为模板。

```json
{
  "x": null,
  "y": null,
  "interval_ms": 1000,
  "opacity": 0.96,
  "always_on_top": true,
  "bg_color": "default",
  "number_color": "color",
  "thresholds": {
    "cpu_temp": { "warn": 85.0, "crit": 95.0 },
    "cpu_load": { "warn": 85.0, "crit": 98.0 },
    "cpu_power": { "warn": 150.0, "crit": 180.0 },
    "cpu_vid": { "warn": 1.40, "crit": 1.50 },
    "vcore": { "warn": 1.35, "crit": 1.45 },
    "gpu_temp": { "warn": 78.0, "crit": 85.0 },
    "gpu_load": { "warn": 90.0, "crit": 98.0 },
    "gpu_power": { "warn": 140.0, "crit": 160.0 },
    "vram": { "warn": 85.0, "crit": 95.0 },
    "memory": { "warn": 85.0, "crit": 95.0 }
  }
}
```

- `x` / `y`：悬浮窗位置，`null` 表示自动放到右上角
- `interval_ms`：刷新间隔，默认 1000 毫秒
- `opacity`：窗口透明度
- `always_on_top`：是否置顶
- `bg_color`：`default` / `transparent` / `yellow` / `green` / `purple`
- `number_color`：`default` / `color` / `green` / `blue` / `purple` / `orange` / `pink`
- `thresholds`：各指标预警值 / 危险值

修改后重启悬浮窗生效（托盘右键退出，再运行 `start.vbs`）。

## 工作原理

```text
PawnIO 驱动（内核级硬件访问）
        ↓
bridge.ps1（最高权限计划任务）
        ↓  调用 LibreHardwareMonitorLib.dll，每秒读取传感器
data/sensors.json
        ↓
app.py（PySide6 无边框悬浮窗）
```

- `bridge.ps1`：以管理员身份运行，读取 LHM 传感器并原子写入 `data/sensors.json`
- `app.py`：读取 JSON，聚合并渲染界面；数据超过 3.5 秒未更新会显示“未连接”
- `setup.ps1`：安装驱动、创建虚拟环境、注册开机自启任务
- `start.vbs`：无黑框启动入口；开机启动时若检测到“关闭自启”标记则直接退出
- `data/autostart.off`：右键取消“开机自启”时生成，删除该文件即恢复自启

## 目录结构

```text
desktop-hardware-monitor/
├─ app.py                 # 悬浮窗 UI
├─ bridge.ps1             # 后台传感器数据源
├─ setup.ps1              # 一键安装
├─ start.vbs              # 手动启动
├─ requirements.txt
├─ config.example.json
├─ vendor/LHM/            # LibreHardwareMonitor 便携版（含 PawnIO 安装器）
├─ docs/preview.png
└─ data/                  # 运行时生成：sensors.json、日志
```

## 常见问题

### 为什么同时显示 VID 和 Vcore？

- **VID**：CPU 向主板请求的电压，按核心分别上报
- **Vcore**：主板 SuperIO 实际输出给 CPU 的电压，整颗 CPU 一路

13/14 代酷睿的高电压问题来自处理器请求过高电压，修复依赖 Intel 微码和主板 BIOS。更新 BIOS 后 Vcore 仍然显示是正常的，它不是故障提示。

### 悬浮窗显示“未连接”或没有频率/电压？

1. 确认安装时同意管理员权限；
2. 打开“任务计划程序”，确认 `DesktopMonitorWidgetBridge` 正在运行；
3. 查看 `data/bridge.log`；
4. 确认 PawnIO 已安装（设置 → 应用）。

### 透明模式下文字看不清？

透明模式会自动给文字加深色投影。如果壁纸仍然干扰，可换“淡黄色 / 淡绿色 / 淡紫色”背景，或在“数字颜色”中选一个对比度更高的单色。

### 支持 AMD 处理器吗？

CPU 频率与电压的 P 核 / E 核分组是针对 Intel 混合架构设计的；AMD 平台部分指标可能显示 `--`。GPU 指标取决于 LibreHardwareMonitor 是否支持对应显卡。

### 关闭开机自启后，临时想用怎么办？

双击 `start.vbs` 即可本次启动，关闭状态不会改变。下次开机仍然不会自动启动。

### 开机自启开关存在哪里？

关闭时会在 `data/autostart.off` 生成一个标记文件；重新勾选“开机自启”会自动删除它。

## 隐私

所有数据仅在本机读取和显示，不访问网络、不上传任何信息。

## 许可证

- 本项目代码：[MIT License](LICENSE)
- `vendor/LHM` 内的 LibreHardwareMonitor：[MPL 2.0](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)，版权归其作者所有
- PawnIO 驱动版权归其作者所有

## English

A lightweight, always-on-top Windows desktop hardware monitor overlay built with Python, PySide6 and LibreHardwareMonitor. It shows per-core CPU clocks, VID/Vcore voltages, CPU load, package power and temperature, GPU core/memory clocks, GPU load, power, temperature, VRAM usage and system memory usage.

Features include transparent background, light yellow/green/purple panel themes, multiple number color themes, configurable warning/critical thresholds, drag-to-move, tray controls and a toggleable auto-start on login.

Keywords: Windows hardware monitor, CPU temperature monitor, GPU monitor overlay, desktop widget, system monitor, LibreHardwareMonitor, PySide6, Python, gaming overlay, PC performance monitor.
