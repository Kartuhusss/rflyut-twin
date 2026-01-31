# DJI 飞机控制面板 - 使用说明

## 📋 项目概述

本项目提供了一套**独立的 DJI 飞机控制系统**，包括：

1. **dji_command_controller.py** - 控制逻辑模块（独立，可复用）
2. **drone_control_panel.py** - GUI 界面应用（基于 tkinter）

该系统完全独立于 `twin.py`，可以单独使用或集成到其他项目中。

## 🎯 主要功能

### 基本飞行控制
- ✅ 起飞 (Takeoff)
- ✅ 降落 (Land)
- ✅ 返回家点 (RTH)
- ✅ 中止任务 (Abort)

### 虚拱摇杆控制
- ✅ 实时摇杆命令发送
- ✅ 参数输入和验证
- ✅ 快捷按钮（上升/下降/旋转等）

### GPS 导航
- ✅ 航点导航 (Waypoint Navigation)
- ✅ 朝向控制 (Yaw Control)
- ✅ 高度控制 (Altitude Control)

### 云台和相机
- ✅ 云台俯仰控制 (Gimbal Pitch)
- ✅ 云台偏航控制 (Gimbal Yaw)
- ✅ 相机缩放 (Camera Zoom)
- ✅ 录制控制 (Recording Control)

### 其他功能
- ✅ 实时遥测数据监控
- ✅ 命令历史记录
- ✅ GPS 有效性检查
- ✅ 参数范围验证
- ✅ 安全确认对话框

## 🏗️ 系统架构

```
drone_control_panel.py (UI 界面)
         ↓
dji_command_controller.py (控制逻辑)
         ↓
djiInterface.py (WildBridge 接口)
         ↓
WildBridge (遥控器/手机)
         ↓
DJI 飞机
```

## 🚀 快速开始

### 1. 运行 GUI 应用

```bash
cd f:\RflyUT-main\RflysimUT_Django\DJI\airsim_bridge
python drone_control_panel.py
```

### 2. 连接到飞机

1. 在 "连接管理" 面板输入 RC IP (默认: 172.20.10.8)
2. 点击 "连接" 按钮
3. 如果连接成功，状态指示器会变为绿色并显示 "已连接"

### 3. 发送控制命令

#### 基本飞行
- 点击 "基本飞行" 标签页
- 点击 "起飞" 按钮（会弹出确认对话框）
- 等待飞机起飞完成

#### 虚拱摇杆控制
- 点击 "虚拱摇杆" 标签页
- 在参数输入框中输入摇杆值 ([-1, 1])
- 点击 "发送摇杆命令" 或使用快捷按钮
- 例如：上升 - 点击 "上升" 快捷按钮

#### GPS 导航
- 点击 "导航" 标签页
- 输入目标纬度、经度、高度、朝向、速度
- 点击 "导航到航点" 按钮

#### 云台/相机控制
- 点击 "云台/相机" 标签页
- 设置俯仰角、偏航角、缩放倍率
- 点击对应的 "设置" 按钮

### 4. 监控飞机状态

- 左侧 "飞机状态" 面板实时显示：
  - 电池百分比
  - GPS 位置 (纬度、经度、高度)
  - 速度 (X, Y, Z)
  - 姿态 (Pitch, Roll, Yaw)
  - 罗盘朝向
  - 卫星数
  - 飞行模式
  - 录制状态

### 5. 查看命令历史

- 底部 "命令历史记录" 面板显示所有已发送的命令
- 点击 "清空历史" 按钮清空记录

## 📝 使用示例

### 示例 1: 自动起飞并上升

```
1. 点击 "连接" 按钮
2. 等待显示 "已连接"
3. 点击 "基本飞行" → "起飞"
4. 等待起飞完成 (约 10 秒)
5. 点击 "虚拱摇杆" → "上升" 快捷按钮
6. 观察飞机上升
```

### 示例 2: 导航到特定位置

```
1. 确保已连接
2. 点击 "导航" 标签页
3. 输入目标坐标：
   - 纬度: 39.9
   - 经度: 116.4
   - 高度: 50 (米)
   - 朝向: 0 (度)
   - 速度: 5.0 (m/s)
4. 点击 "导航到航点"
5. 等待飞机自动导航到目标点
```

### 示例 3: 调整云台拍摄

```
1. 点击 "云台/相机" 标签页
2. 设置俯仰角: -45 (向下拍摄)
3. 点击 "设置俯仰"
4. 设置缩放: 4.0
5. 点击 "设置缩放"
6. 点击 "开始录制"
7. 拍摄完成后点击 "停止录制"
```

## 🔧 开发使用

### 导入控制器到自己的代码

```python
from dji_command_controller import DroneCommandController

# 创建控制器
controller = DroneCommandController("172.20.10.8")

# 连接
success, msg = controller.connect()
if not success:
    print(f"连接失败: {msg}")
    exit()

# 发送命令
success, msg = controller.takeoff()
print(msg)

# 获取遥测
battery = controller.get_battery()
location = controller.get_location()
print(f"电池: {battery}%, 位置: {location}")

# 断开连接
controller.disconnect()
```

### 使用虚拱摇杆

```python
controller.enable_virtual_stick()

# 上升 2 秒
import time
for i in range(20):
    controller.send_stick_command(left_y=0.5)
    time.sleep(0.1)

# 悬停
controller.send_stick_command(left_y=0, right_y=0)
```

### 导航到航点

```python
# 检查 GPS 有效性
if controller.get_satellite_count() >= 6:
    success, msg = controller.goto_waypoint_with_pid(
        latitude=39.9,
        longitude=116.4,
        altitude=50,
        yaw=0,
        speed=5.0
    )
    print(msg)
else:
    print("GPS 信号不足")
```

## ⚠️ 安全使用指南

### 重要提示

1. **确认对话框** - 所有危险操作（起飞、降落等）都会弹出确认对话框
2. **参数验证** - 所有参数都会进行范围检查
3. **GPS 检查** - GPS 导航前会检查卫星数量 (需要 >= 6)
4. **电池监控** - 低电量时会发出警告
5. **命令历史** - 所有命令都会被记录便于追踪

### 操作规范

- ✅ 在空旷安全的区域飞行
- ✅ 起飞前检查飞行空间
- ✅ 遇到紧急情况立即按 "中止任务"
- ✅ 监控电池电量，提前规划返回
- ✅ 降落时保证着陆区域安全
- ✅ 定期检查飞机状态

### 参数范围

| 参数 | 范围 | 备注 |
|------|------|------|
| 摇杆值 | -1.0 ~ 1.0 | 所有摇杆 |
| 纬度 | -90 ~ 90 | GPS 纬度 |
| 经度 | -180 ~ 180 | GPS 经度 |
| 高度 | 0 ~ 500 | 米 |
| 朝向 | 0 ~ 360 | 度 |
| 云台俯仰 | -90 ~ 0 | 度 (-90 = 向下) |
| 相机缩放 | 1 ~ 20 | 倍数 |
| 飞行速度 | 1 ~ 20 | m/s |

## 🐛 常见问题

### Q1: 连接失败？

**检查清单:**
- [ ] RC IP 地址是否正确？
- [ ] WildBridge 服务是否运行？
- [ ] WiFi 网络是否连接？
- [ ] 防火墙是否阻止了端口 8080/8081？

**解决方案:**
```bash
# 测试网络连接
ping 172.20.10.8

# 检查 WildBridge 服务
# (在遥控器/手机上检查)
```

### Q2: 摇杆命令无效？

**原因:** 未启用虚拱摇杆模式

**解决方案:**
1. 点击 "基本飞行" 标签页
2. 点击 "启用虚拱摇杆" 按钮
3. 然后发送摇杆命令

### Q3: GPS 导航失败？

**原因:** GPS 信号不足

**解决方案:**
1. 检查卫星数 (需要 >= 6)
2. 在空旷区域等待 GPS 定位
3. 重新连接并重试

### Q4: 飞机不响应命令？

**可能原因:**
1. 飞机未解锁
2. 飞机处于其他操作中
3. 网络连接断开
4. WildBridge 服务故障

**解决方案:**
1. 检查连接状态
2. 断开并重新连接
3. 重启 WildBridge 服务

## 📦 文件说明

### dji_command_controller.py
- 核心控制逻辑
- 提供所有控制接口
- 独立于 GUI，可复用
- 包含参数验证和安全检查

### drone_control_panel.py
- GUI 用户界面
- 基于 tkinter
- 分类命令标签页
- 实时遥测监控
- 命令历史记录

### 依赖文件
- djiInterface.py (WildBridge 接口)
- twin.py (不需要)

## 🔌 与 twin.py 集成

如果你想在 twin.py 中也使用控制面板：

```python
# 在 twin.py 中
from dji_command_controller import DroneCommandController

# 创建控制器实例
dji_controller = DroneCommandController("172.20.10.8")
dji_controller.connect()

# 在主循环中可以使用
# dji_controller.get_telemetry()
# dji_controller.send_stick_command()
# 等等

# twin.py 继续独立运行
```

两个系统可以并行工作，互不干扰。

## 📞 技术支持

### 调试模式

编辑 `dji_command_controller.py`:
```python
# 在 requestSend 中启用 verbose 模式
response = self.dji.requestSend(endPoint, data, verbose=True)
```

### 日志输出

所有命令都会被记录到命令历史中，可以通过 GUI 查看。

### 代码示例

更多代码示例见本文件最后的 "开发使用" 部分。

## ✅ 检查清单

- [ ] Python 3.7+ 已安装
- [ ] tkinter 已安装 (`pip install tk`)
- [ ] RC IP 地址正确
- [ ] WildBridge 正在运行
- [ ] WiFi 网络已连接
- [ ] 飞机电池充足
- [ ] 飞行区域安全

## 🎉 完成！

现在你可以通过图形界面安全地控制 DJI 飞机了！

**开始使用:**
```bash
python drone_control_panel.py
```

祝飞行愉快！✈️
