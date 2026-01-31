# twin.py 功能更新总结

## 📹 添加的新功能

### 1. **视频流支持**
   - 添加了 `VideoStreamHandler` 类用于处理无人机摄像头的 RTSP 视频流
   - 支持实时显示、录制、多线程处理
   - 与 djiinterface.py 中的视频源获取逻辑保持一致

### 2. **新增配置参数**
```python
ENABLE_VIDEO_STREAM = False    # 设置为 True 来启用视频流
VIDEO_RTSP_URL = f"rtsp://aaa:aaa@{RC_IP}:8554/streaming/live/1"
VIDEO_DISPLAY = True           # 是否显示视频窗口（需要 OpenCV）
VIDEO_RECORD = False           # 是否录制视频到文件
```

### 3. **改进的位置信息日志**
   - 增强了 GPS 信息的输出，更清晰地显示：
     - GPS 卫星数量
     - GPS 有效性检查状态
     - 具体的 GPS 坐标（纬度、经度、高度）
     - AirSim 坐标映射结果
     - 飞行姿态信息（RPY）

## ✅ 位置信息获取验证

### 当前实现是**正确的**：

1. **卫星数检查** ✓
   ```python
   if sats < 6:
       return False  # 需要至少6个卫星获得有效GPS修复
   ```

2. **坐标有效性检查** ✓
   - 纬度范围：-90° 到 +90°
   - 经度范围：-180° 到 +180°
   - 排除空坐标（0,0）

3. **GPS到AirSim的映射** ✓
   - 使用 `GeoAirsimMapper` 类进行坐标转换
   - 首帧时建立锚点，避免坐标跳变
   - 后续帧使用映射函数进行转换

## 🎬 如何使用视频流功能

### 基础使用：
```python
# 在 twin.py 顶部启用视频流
ENABLE_VIDEO_STREAM = True

# 运行脚本
python twin.py
```

### 启用录制：
```python
ENABLE_VIDEO_STREAM = True
VIDEO_RECORD = True
# 视频将保存为 drone_video.avi
```

### 禁用显示（仅录制）：
```python
ENABLE_VIDEO_STREAM = True
VIDEO_DISPLAY = False
VIDEO_RECORD = True
```

## 📊 新增的日志输出

```
[TELEM] age=XXms sats=10 GPS_VALID=True
        GPS: lat=40.12345678, lon=-105.98765432, alt=1250.50m
        AirSim: xyz=(100.25,-50.75,30.20) rpy=(5.2,-2.1,120.5)
        Video: connected=True frames=2150
```

## 🔧 依赖包

需要额外安装：
```bash
pip install opencv-python opencv-contrib-python
```

## ⚙️ 技术细节

### VideoStreamHandler 类特性：
- **多线程处理**：视频捕获在独立线程中运行，不阻塞主线程
- **自动重连**：连接失败时自动重连（最多5次）
- **帧缓存**：保存最新帧供其他模块使用
- **优雅关闭**：Ctrl+C 时正确释放资源

### 线程安全：
- 使用 `threading.Lock` 保护共享的帧缓存
- 遥测和视频处理在独立线程中并行运行

## 🐛 调试建议

如果视频流连接失败：
1. 检查 RC_IP 和 RTSP 端口 8554 是否正确
2. 确保无人机已启动 WildBridge 服务
3. 检查网络连接和防火墙规则
4. 查看控制台日志中的 "[VIDEO]" 前缀的错误信息

## 📝 注意事项

1. 视频流处理会占用额外的 CPU 和网络带宽
2. RTSP 连接需要稳定的网络环境
3. 录制视频会产生较大的文件（建议使用 SSD）
4. 如果不需要视频功能，保持 `ENABLE_VIDEO_STREAM = False` 以节省资源
