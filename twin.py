# twin_wildbridge_to_airsim.py
import time
import math
import threading
import subprocess
import os
import cv2
import airsim
import numpy as np

from wildbridge_telemetry import WildBridgeTelemetryClient
from geo_mapper import GeoAirsimMapper


RC_IP = "172.20.10.8"          # 遥控器/手机(跑WildBridge)的IP
AIRSIM_NAME = "TwinDrone"      # settings.json 里的 vehicle name

INJECT_HZ = 30.0               # 注入频率（姿态/位置刷新）
ALPHA = 0.5                    # 姿态低通（0~1，越小越稳但越滞后）

# AirSim settings
AIRSIM_EXE = r"F:\RflyUT-main\UE\Blocks.exe"  # AirSim 可执行文件路径
AIRSIM_AUTO_START = True       # 自动启动 AirSim
AIRSIM_LAUNCH_ARGS = "-windowed -ResX=640 -ResY=480 -dx11"  # 启动参数

# Video stream settings
ENABLE_VIDEO_STREAM = True    # 设置为 True 来启用视频流
VIDEO_RTSP_URL = f"rtsp://aaa:aaa@{RC_IP}:8554/streaming/live/1"
VIDEO_DISPLAY = True           # 是否显示视频窗口
VIDEO_RECORD = False           # 是否录制视频

# Sensor settings (must match settings.json)
CAMERA_NAME = "0"             # 摄像头名称
CAMERA_IMG_TYPE = airsim.ImageType.Scene  # 摄像头图像类型
LIDAR_NAME = "LidarSensor1"    # 雷达名称

# Sensor loop rates
CAM_HZ = 20.0                  # 摄像头更新频率
LIDAR_HZ = 10.0                # 雷达更新频率

# LiDAR visualization
LIDAR_CANVAS = 800
LIDAR_CENTER = LIDAR_CANVAS // 2
LIDAR_SCALE = 5.0  # pixels per meter


def deg2rad(d: float) -> float:
    return d * math.pi / 180.0


def unwrap_deg(prev: float, curr: float) -> float:
    d = curr - prev
    if d > 180.0:
        curr -= 360.0
    elif d < -180.0:
        curr += 360.0
    return curr


def is_valid_gps(t: dict) -> bool:
    # Use satelliteCount which matches DJI djiInterface.py getSatelliteCount()
    sats = int(t.get("satelliteCount", 0) or 0)
    loc = t.get("location") or {}
    lat = float(loc.get("latitude", 0) or 0)
    lon = float(loc.get("longitude", 0) or 0)

    if sats < 6:
        return False
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return False
    if abs(lat) < 1e-9 and abs(lon) < 1e-9:
        return False
    return True


def draw_lidar_2d(points_xyz: np.ndarray) -> np.ndarray:
    """
    points_xyz: (N, 3) in meters, assumed in vehicle frame.
    Draw a top-down XY projection.
    """
    img = np.zeros((LIDAR_CANVAS, LIDAR_CANVAS, 3), dtype=np.uint8)
    if points_xyz.size == 0:
        return img

    x = points_xyz[:, 0]
    y = points_xyz[:, 1]

    px = (LIDAR_CENTER + x * LIDAR_SCALE).astype(np.int32)
    py = (LIDAR_CENTER - y * LIDAR_SCALE).astype(np.int32)

    mask = (px >= 0) & (px < LIDAR_CANVAS) & (py >= 0) & (py < LIDAR_CANVAS)
    px = px[mask]
    py = py[mask]

    img[py, px] = (255, 255, 255)

    # Crosshair at origin
    cv2.line(img, (LIDAR_CENTER, 0), (LIDAR_CENTER, LIDAR_CANVAS - 1), (80, 80, 80), 1)
    cv2.line(img, (0, LIDAR_CENTER), (LIDAR_CANVAS - 1, LIDAR_CENTER), (80, 80, 80), 1)
    return img


def launch_airsim():
    """启动 AirSim（Blocks.exe）应用程序"""
    if not AIRSIM_AUTO_START:
        print("[AIRSIM] Auto-start disabled, skipping launch")
        return
    
    if not os.path.exists(AIRSIM_EXE):
        print(f"[AIRSIM] ERROR: Executable not found at {AIRSIM_EXE}")
        return False
    
    try:
        print(f"[AIRSIM] Launching {AIRSIM_EXE} with args: {AIRSIM_LAUNCH_ARGS}")
        subprocess.Popen(
            f'"{AIRSIM_EXE}" {AIRSIM_LAUNCH_ARGS}',
            shell=True
        )
        print("[AIRSIM] Launched successfully. Waiting for startup...")
        time.sleep(5)  # 给 AirSim 启动时间
        return True
    except Exception as e:
        print(f"[AIRSIM] Launch error: {e}")
        return False


def connect_to_airsim(max_retries: int = 30):
    """
    连接到 AirSim，支持自动重试和启动
    
    Args:
        max_retries: 最多重试次数
    
    Returns:
        airsim.MultirotorClient 或 None
    """
    client = None
    retry_count = 0
    airsim_started = False
    
    while retry_count < max_retries:
        try:
            print(f"[AIRSIM] Connection attempt {retry_count + 1}/{max_retries}...")
            client = airsim.MultirotorClient()
            client.confirmConnection()
            
            # 尝试启用 API 控制
            try:
                client.enableApiControl(True, vehicle_name=AIRSIM_NAME)
            except TypeError:
                client.enableApiControl(True, AIRSIM_NAME)
            
            print("[AIRSIM] Successfully connected and enabled API control")
            return client
            
        except Exception as e:
            retry_count += 1
            print(f"[AIRSIM] Connection failed: {e}")
            
            # 第一次失败时尝试启动 AirSim
            if retry_count == 1 and AIRSIM_AUTO_START and not airsim_started:
                print("[AIRSIM] Auto-starting AirSim application...")
                launch_airsim()
                airsim_started = True
                time.sleep(2)  # 额外等待时间
            else:
                time.sleep(2)  # 失败后等待，然后重试
    
    print(f"[AIRSIM] Failed to connect after {max_retries} attempts")
    return None


class VideoStreamHandler:
    """处理无人机视频流的类"""
    
    def __init__(self, rtsp_url: str, display: bool = True, record: bool = False, output_path: str = "drone_video.avi"):
        self.rtsp_url = rtsp_url
        self.display = display
        self.record = record
        self.output_path = output_path
        
        self._running = False
        self._thread = None
        self._cap = None
        self._writer = None
        self._frame_count = 0
        self._lock = threading.Lock()
        self._latest_frame = None
        self._connected = False
        self._last_error = None
        
    def start(self):
        """启动视频流线程"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._stream_loop, daemon=True)
        self._thread.start()
        print(f"[VIDEO] Starting RTSP stream: {self.rtsp_url}")
    
    def stop(self):
        """停止视频流"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        if self._cap:
            try:
                self._cap.release()
            except:
                pass
        if self._writer:
            try:
                self._writer.release()
            except:
                pass
        cv2.destroyAllWindows()
        status = "✓ Connected" if self._connected else "✗ Disconnected"
        print(f"[VIDEO] Stopped. Status: {status}, Frames: {self._frame_count}")
    
    def get_latest_frame(self):
        """获取最新的视频帧"""
        with self._lock:
            return self._latest_frame.copy() if self._latest_frame is not None else None
    
    def _stream_loop(self):
        """视频流循环（在独立线程中运行）"""
        reconnect_count = 0
        max_reconnects = 20
        
        while self._running:
            try:
                reconnect_count += 1
                print(f"[VIDEO] Connection attempt {reconnect_count}/{max_reconnects}...")
                
                self._cap = cv2.VideoCapture(self.rtsp_url)
                self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                
                # Try to read first frame to verify connection
                ret, frame = self._cap.read()
                
                if not ret or frame is None:
                    self._cap.release()
                    self._connected = False
                    
                    if reconnect_count > max_reconnects:
                        print(f"[VIDEO] ✗ Failed to connect after {max_reconnects} attempts")
                        print(f"[VIDEO] Diagnostics:")
                        print(f"[VIDEO]   • RTSP URL: {self.rtsp_url}")
                        print(f"[VIDEO]   • Check:")
                        print(f"[VIDEO]     1. Is WildBridge service running?")
                        print(f"[VIDEO]     2. Is RC_IP correct?")
                        print(f"[VIDEO]     3. Is drone powered on?")
                        print(f"[VIDEO]     4. Is WiFi connection stable?")
                        print(f"[VIDEO]   • Skipping video stream, other functions will continue")
                        break
                    
                    wait_time = 2 + (reconnect_count // 10)
                    print(f"[VIDEO] Connection failed, waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                    continue
                
                # Connection successful!
                reconnect_count = 0
                self._connected = True
                self._frame_count = 1
                self._last_error = None
                print(f"[VIDEO] Stream connected! Receiving frames...")
                
                if self.record:
                    try:
                        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                        fps = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
                        width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                        height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        
                        if width > 0 and height > 0:
                            self._writer = cv2.VideoWriter(self.output_path, fourcc, fps, (width, height))
                            print(f"[VIDEO] Recording to {self.output_path} ({width}x{height}@{fps}fps)")
                    except Exception as e:
                        print(f"[VIDEO] Warning: Recording init failed: {e}")
                
                with self._lock:
                    self._latest_frame = frame
                
                if self.record and self._writer:
                    self._writer.write(frame)
                
                if self.display:
                    cv2.imshow("Drone Video Stream", frame)
                
                while self._running and self._connected:
                    ret, frame = self._cap.read()
                    
                    if not ret or frame is None:
                        print("[VIDEO] Stream disconnected")
                        self._connected = False
                        break
                    
                    self._frame_count += 1
                    
                    with self._lock:
                        self._latest_frame = frame
                    
                    if self.record and self._writer:
                        try:
                            self._writer.write(frame)
                        except:
                            pass
                    
                    if self.display:
                        cv2.imshow("Drone Video Stream", frame)
                        key = cv2.waitKey(1) & 0xFF
                        if key == ord('q'):
                            print("[VIDEO] User pressed 'q', stopping")
                            self._running = False
                            break
                    else:
                        cv2.waitKey(1)
                    
                    if self._frame_count % 200 == 0:
                        print(f"[VIDEO] ✓ Streaming: {self._frame_count} frames received")
                
                self._cap.release()
                self._connected = False
                    
            except Exception as e:
                self._connected = False
                self._last_error = str(e)
                print(f"[VIDEO] Exception: {type(e).__name__}: {e}")
                try:
                    if self._cap:
                        self._cap.release()
                except:
                    pass
                time.sleep(2)
    
    def is_connected(self) -> bool:
        """检查是否已连接到视频流"""
        return self._connected


def main():
    # ---- AirSim connection with auto-start ----
    print("[MAIN] Starting AirSim connection process...")
    client = connect_to_airsim(max_retries=30)
    
    if client is None:
        print("[MAIN] ERROR: Could not connect to AirSim. Please check if the application is running.")
        return
    
    # 当前 AirSim 初始 pose（用于锚点对齐，避免首帧跳变）
    init_pose = client.simGetVehiclePose(AIRSIM_NAME)
    init_pos = init_pose.position

    # ---- Telemetry ----
    tel = WildBridgeTelemetryClient(RC_IP, port=8081)
    tel.start()

    # ---- Video Stream (optional) ----
    video_handler = None
    if ENABLE_VIDEO_STREAM:
        video_handler = VideoStreamHandler(
            rtsp_url=VIDEO_RTSP_URL,
            display=VIDEO_DISPLAY,
            record=VIDEO_RECORD,
            output_path="drone_video.avi"
        )
        video_handler.start()

    # ---- Setup OpenCV windows for sensors ----
    cv2.namedWindow("TwinDrone Camera", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("TwinDrone Camera", 640, 480)

    cv2.namedWindow("TwinDrone LiDAR", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("TwinDrone LiDAR", LIDAR_CANVAS, LIDAR_CANVAS)

    mapper = None

    # attitude smooth state
    roll_f = pitch_f = yaw_f = 0.0
    yaw_prev_raw = None

    # last good position (if GPS temporarily invalid, keep last)
    last_xyz = (init_pos.x_val, init_pos.y_val, init_pos.z_val)

    dt = 1.0 / INJECT_HZ
    last_print = 0.0

    # Sensor scheduling
    cam_dt = 1.0 / CAM_HZ
    lidar_dt = 1.0 / LIDAR_HZ
    next_cam_t = 0.0
    next_lidar_t = 0.0

    print("[INFO] started. waiting for telemetry + GPS fix...")

    while True:
        t = tel.get_latest()
        now = time.time()

        if t is not None:
            # ---- attitude ----
            att = t.get("attitude") or {}
            roll = float(att.get("roll", 0.0) or 0.0)
            pitch = float(att.get("pitch", 0.0) or 0.0)
            yaw = float(att.get("yaw", 0.0) or 0.0)

            # unwrap yaw
            if yaw_prev_raw is None:
                yaw_prev_raw = yaw
            else:
                yaw = unwrap_deg(yaw_prev_raw, yaw)
                yaw_prev_raw = yaw

            # low-pass
            roll_f += ALPHA * (roll - roll_f)
            pitch_f += ALPHA * (pitch - pitch_f)
            yaw_f += ALPHA * (yaw - yaw_f)

            # ---- GPS -> AirSim xyz ----
            if is_valid_gps(t):
                loc = t.get("location") or {}
                lat = float(loc.get("latitude", 0.0) or 0.0)
                lon = float(loc.get("longitude", 0.0) or 0.0)
                alt = float(loc.get("altitude", 0.0) or 0.0)

                if mapper is None:
                    # 把“当前 GPS”绑定到“当前 AirSim pos”，避免首帧跳变
                    mapper = GeoAirsimMapper(
                        lat0=lat, lon0=lon, alt0=alt,
                        airsim_x0=init_pos.x_val,
                        airsim_y0=init_pos.y_val,
                        airsim_z0=init_pos.z_val
                    )
                    print(f"[ANCHOR] gps=({lat:.8f},{lon:.8f},{alt:.2f}) -> airsim=({init_pos.x_val:.2f},{init_pos.y_val:.2f},{init_pos.z_val:.2f})")

                x, y, z = mapper.gps_to_airsim(lat, lon, alt)
                last_xyz = (x, y, z)

            # ---- inject pose ----
            q = airsim.to_quaternion(deg2rad(pitch_f), deg2rad(roll_f), deg2rad(yaw_f))
            x, y, z = last_xyz
            pose = airsim.Pose(airsim.Vector3r(x, y, z), q)

            # ignore_collision=True 更稳
            client.simSetVehiclePose(pose, True, AIRSIM_NAME)

            # ---- Sensor: Camera ----
            if now >= next_cam_t:
                next_cam_t = now + cam_dt
                try:
                    responses = client.simGetImages(
                        [airsim.ImageRequest(CAMERA_NAME, CAMERA_IMG_TYPE, False, False)],
                        vehicle_name=AIRSIM_NAME
                    )
                    if responses and responses[0].width > 0 and responses[0].height > 0:
                        img1d = np.frombuffer(responses[0].image_data_uint8, dtype=np.uint8)
                        img_rgb = img1d.reshape(responses[0].height, responses[0].width, 3)
                        cv2.imshow("TwinDrone Camera", img_rgb)
                    else:
                        empty = np.zeros((240, 320, 3), dtype=np.uint8)
                        cv2.putText(empty, "No camera image", (20, 120),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                        cv2.imshow("TwinDrone Camera", empty)
                except Exception as e:
                    empty = np.zeros((240, 320, 3), dtype=np.uint8)
                    cv2.putText(empty, f"Camera error: {type(e).__name__}", (10, 120),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                    cv2.imshow("TwinDrone Camera", empty)

            # ---- Sensor: LiDAR ----
            if now >= next_lidar_t:
                next_lidar_t = now + lidar_dt
                try:
                    lidar_data = client.getLidarData(lidar_name=LIDAR_NAME, vehicle_name=AIRSIM_NAME)
                    if lidar_data and len(lidar_data.point_cloud) >= 3:
                        pts = np.array(lidar_data.point_cloud, dtype=np.float32).reshape(-1, 3)
                        lidar_img = draw_lidar_2d(pts)
                        cv2.imshow("TwinDrone LiDAR", lidar_img)
                    else:
                        lidar_img = np.zeros((LIDAR_CANVAS, LIDAR_CANVAS, 3), dtype=np.uint8)
                        cv2.putText(lidar_img, "No LiDAR data", (20, 40),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
                        cv2.imshow("TwinDrone LiDAR", lidar_img)
                except Exception as e:
                    lidar_img = np.zeros((LIDAR_CANVAS, LIDAR_CANVAS, 3), dtype=np.uint8)
                    cv2.putText(lidar_img, f"LiDAR error: {type(e).__name__}", (20, 40),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
                    cv2.imshow("TwinDrone LiDAR", lidar_img)

            # ---- periodic log ----
            if now - last_print > 0.5:
                last_print = now
                age = tel.get_latest_age_s()
                sats = t.get("satelliteCount", None)  # Use satelliteCount from DJI telemetry
                loc = t.get("location", None)
                speed = t.get("speed", None)
                gps_valid = is_valid_gps(t)
                
                # 位置信息详细日志
                if gps_valid and loc:
                    lat = float(loc.get("latitude", 0) or 0)
                    lon = float(loc.get("longitude", 0) or 0)
                    alt = float(loc.get("altitude", 0) or 0)
                    print(f"[TELEM] age={None if age is None else round(age*1000)}ms sats={sats} GPS_VALID={gps_valid}")
                    print(f"        GPS: lat={lat:.8f}, lon={lon:.8f}, alt={alt:.2f}m")
                else:
                    print(f"[TELEM] age={None if age is None else round(age*1000)}ms sats={sats} GPS_VALID={gps_valid} (waiting for GPS fix...)")
                
                # 速度信息
                if speed:
                    vx = float(speed.get("x", 0) or 0)
                    vy = float(speed.get("y", 0) or 0)
                    vz = float(speed.get("z", 0) or 0)
                    speed_magnitude = math.sqrt(vx*vx + vy*vy + vz*vz)
                    print(f"        Speed: x={vx:.2f}, y={vy:.2f}, z={vz:.2f} m/s (magnitude={speed_magnitude:.2f}m/s)")
                
                print(f"        AirSim: xyz=({x:.2f},{y:.2f},{z:.2f}) rpy=({roll_f:.1f},{pitch_f:.1f},{yaw_f:.1f})")
                
                if video_handler:
                    video_status = "✓ Connected" if video_handler.is_connected() else "✗ Disconnected"
                    print(f"        Video: {video_status}, Frames: {video_handler._frame_count}")

        # Key handling (make OpenCV windows responsive)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == 27:  # q or ESC
            break

        time.sleep(dt)
    
    # ---- Cleanup ----
    print("\n[INFO] Shutting down...")
    if video_handler:
        video_handler.stop()
    tel.stop()
    cv2.destroyAllWindows()
    print("[INFO] Done.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[INFO] Interrupted by user")
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()