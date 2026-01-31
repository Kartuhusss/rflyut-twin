# AirSim 自动启动功能 - 使用说明

## 🚀 功能描述

添加了 AirSim 自动启动功能，当运行 `twin.py` 时：

1. **自动检测**：先检测 AirSim 是否已启动
2. **自动启动**：如果未启动，自动拉起 Blocks.exe 
3. **智能重试**：最多重试 30 次连接，每次间隔 2 秒

## ⚙️ 配置参数

在 twin.py 顶部可以配置：

```python
AIRSIM_EXE = r"F:\RflyUT-main\UE\Blocks.exe"  # AirSim 可执行文件路径
AIRSIM_AUTO_START = True       # 自动启动 AirSim（True/False）
AIRSIM_LAUNCH_ARGS = "-windowed -ResX=640 -ResY=480 -dx11"  # 启动参数
```

## 🎯 使用方法

### 最简单的方式（推荐）
```bash
python twin.py
```

程序会：
1. 尝试连接到 AirSim
2. 如果连接失败，自动启动 Blocks.exe
3. 启动后等待 5 秒给应用加载时间
4. 继续重试连接

### 禁用自动启动
如果想手动启动 AirSim，修改配置：
```python
AIRSIM_AUTO_START = False
```

## 📊 启动流程日志示例

```
[MAIN] Starting AirSim connection process...
[AIRSIM] Connection attempt 1/30...
[AIRSIM] Connection failed: [错误信息]
[AIRSIM] Auto-starting AirSim application...
[AIRSIM] Launching F:\RflyUT-main\UE\Blocks.exe with args: -windowed -ResX=640 -ResY=480 -dx11
[AIRSIM] Launched successfully. Waiting for startup...
[AIRSIM] Connection attempt 2/30...
[AIRSIM] Successfully connected and enabled API control
[MAIN] Starting AirSim connection process...
...
```

## ⚠️ 注意事项

1. **路径检查**：程序启动前会检查 Blocks.exe 是否存在
2. **启动时间**：首次启动 UE4 应用可能需要 5-30 秒
3. **错误处理**：如果 30 次重试都失败，程序会退出并提示错误
4. **窗口大小**：启动时固定为 640x480（可在启动参数中修改）

## 🔧 自定义启动参数

如果需要修改窗口大小或其他参数，编辑 AIRSIM_LAUNCH_ARGS：

```python
# 全屏启动
AIRSIM_LAUNCH_ARGS = "-FullScreen"

# 自定义分辨率
AIRSIM_LAUNCH_ARGS = "-windowed -ResX=1920 -ResY=1080"

# 禁用 DirectX 11
AIRSIM_LAUNCH_ARGS = "-windowed -ResX=640 -ResY=480"
```

## 🛠️ 新增函数说明

### `launch_airsim()`
- 检查 AIRSIM_AUTO_START 是否启用
- 验证 Blocks.exe 文件是否存在
- 使用 subprocess.Popen 后台启动应用
- 等待 5 秒给应用初始化时间

### `connect_to_airsim(max_retries=30)`
- 最多尝试 max_retries 次连接
- 第一次失败时自动启动 AirSim（如果启用）
- 失败后等待 2 秒再重试
- 返回 MultirotorClient 或 None
