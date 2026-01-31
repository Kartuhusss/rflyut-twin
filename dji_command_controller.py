"""
独立的 DJI 飞机控制模块
包装 djiInterface 提供便捷的命令发送和管理功能
独立于 twin.py，可单独使用或集成
"""

import time
import threading
from typing import Optional, Dict, Any, Tuple
from djiInterface import DJIInterface


class DroneCommandController:
    """
    DJI 飞机命令控制器
    功能：
    1. 管理与飞机的连接
    2. 发送各种控制命令
    3. 获取和监控遥测数据
    4. 命令历史记录
    5. 安全检查
    """
    
    def __init__(self, rc_ip: str = "172.20.10.8"):
        """
        初始化控制器
        
        Args:
            rc_ip: RC/手机 IP 地址
        """
        self.rc_ip = rc_ip
        self.dji = DJIInterface(rc_ip)
        self.is_connected = False
        self.is_telemetry_running = False
        self.command_history = []  # 命令历史记录
        self._monitor_thread = None
        self._monitoring = False
        self._telemetry_data = {}
    
    # ==================== 连接管理 ====================
    
    def connect(self) -> Tuple[bool, str]:
        """
        连接到飞机
        
        Returns:
            (是否成功, 消息)
        """
        try:
            if not self.rc_ip:
                return False, "RC IP 未设置"
            
            self.dji.startTelemetryStream()
            self.is_telemetry_running = True
            time.sleep(1)
            
            # 检查是否能获取遥测数据
            telemetry = self.dji.getTelemetry()
            if telemetry:
                self.is_connected = True
                return True, "连接成功"
            else:
                return False, "无法获取遥测数据"
        
        except Exception as e:
            return False, f"连接失败: {str(e)}"
    
    def disconnect(self) -> Tuple[bool, str]:
        """
        断开连接
        
        Returns:
            (是否成功, 消息)
        """
        try:
            self._monitoring = False
            if self._monitor_thread:
                self._monitor_thread.join(timeout=2)
            
            self.dji.stopTelemetryStream()
            self.is_telemetry_running = False
            self.is_connected = False
            return True, "连接已断开"
        
        except Exception as e:
            return False, f"断开连接失败: {str(e)}"
    
    # ==================== 遥测数据获取 ====================
    
    def get_telemetry(self) -> Dict[str, Any]:
        """获取最新遥测数据"""
        return self.dji.getTelemetry()
    
    def get_battery(self) -> int:
        """获取电池百分比"""
        return self.dji.getBatteryLevel()
    
    def get_location(self) -> Dict[str, float]:
        """获取 GPS 位置"""
        return self.dji.getLocation()
    
    def get_speed(self) -> Dict[str, float]:
        """获取速度"""
        return self.dji.getSpeed()
    
    def get_attitude(self) -> Dict[str, float]:
        """获取姿态 (pitch, roll, yaw)"""
        return self.dji.getAttitude()
    
    def get_satellite_count(self) -> int:
        """获取 GPS 卫星数"""
        return self.dji.getSatelliteCount()
    
    def get_flight_mode(self) -> str:
        """获取飞行模式"""
        return self.dji.getFlightMode()
    
    # ==================== 基本飞行命令 ====================
    
    def takeoff(self) -> Tuple[bool, str]:
        """
        起飞
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            if not self._check_safe_to_operate("起飞"):
                return False, "不安全的环境"
            
            response = self.dji.requestSendTakeOff()
            self._record_command("TAKEOFF", {})
            return True, f"起飞命令已发送: {response}"
        
        except Exception as e:
            return False, f"起飞失败: {str(e)}"
    
    def land(self) -> Tuple[bool, str]:
        """
        降落
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            response = self.dji.requestSendLand()
            self._record_command("LAND", {})
            return True, f"降落命令已发送: {response}"
        
        except Exception as e:
            return False, f"降落失败: {str(e)}"
    
    def rth(self) -> Tuple[bool, str]:
        """
        返回家点 (RTH)
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            response = self.dji.requestSendRTH()
            self._record_command("RTH", {})
            return True, f"返回家点命令已发送: {response}"
        
        except Exception as e:
            return False, f"返回家点失败: {str(e)}"
    
    # ==================== 虚拟摇杆控制 ====================
    
    def enable_virtual_stick(self) -> Tuple[bool, str]:
        """
        启用虚拟摇杆模式
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            response = self.dji.requestSendEnableVirtualStick()
            self._record_command("ENABLE_VIRTUAL_STICK", {})
            return True, f"虚拟摇杆已启用: {response}"
        
        except Exception as e:
            return False, f"启用虚拟摇杆失败: {str(e)}"
    
    def send_stick_command(self, left_x: float = 0, left_y: float = 0, 
                          right_x: float = 0, right_y: float = 0) -> Tuple[bool, str]:
        """
        发送虚拱摇杆命令
        
        Args:
            left_x: 左摇杆水平 [-1, 1]，负=逆时针，正=顺时针
            left_y: 左摇杆竖直 [-1, 1]，负=下降，正=上升
            right_x: 右摇杆水平 [-1, 1]，负=向左，正=向右
            right_y: 右摇杆竖直 [-1, 1]，负=向后，正=向前
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            # 验证参数范围
            if not all(-1 <= v <= 1 for v in [left_x, left_y, right_x, right_y]):
                return False, "摇杆值必须在 [-1, 1] 范围内"
            
            response = self.dji.requestSendStick(left_x, left_y, right_x, right_y)
            self._record_command("STICK", {
                "left_x": left_x,
                "left_y": left_y,
                "right_x": right_x,
                "right_y": right_y
            })
            return True, f"摇杆命令已发送: {response}"
        
        except Exception as e:
            return False, f"发送摇杆命令失败: {str(e)}"
    
    # ==================== 航点导航 ====================
    
    def goto_waypoint_with_pid(self, latitude: float, longitude: float, 
                               altitude: float, yaw: float = 0, 
                               speed: float = 5.0) -> Tuple[bool, str]:
        """
        导航到指定 GPS 位置 (PID 控制)
        
        Args:
            latitude: 目标纬度
            longitude: 目标经度
            altitude: 目标高度 (米)
            yaw: 目标朝向 (度)
            speed: 飞行速度 (m/s)
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            # 验证 GPS 有效性
            sat_count = self.get_satellite_count()
            if sat_count < 6:
                return False, f"GPS 信号不足 ({sat_count} 颗卫星，需要 >= 6)"
            
            # 验证参数范围
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                return False, "纬度/经度超出范围"
            
            if altitude < 0 or altitude > 500:
                return False, "高度应在 0-500 米之间"
            
            response = self.dji.requestSendGoToWPwithPID(latitude, longitude, altitude, yaw, speed)
            self._record_command("GOTO_WAYPOINT_PID", {
                "latitude": latitude,
                "longitude": longitude,
                "altitude": altitude,
                "yaw": yaw,
                "speed": speed
            })
            return True, f"航点命令已发送: {response}"
        
        except Exception as e:
            return False, f"导航失败: {str(e)}"
    
    # ==================== 朝向和高度控制 ====================
    
    def goto_yaw(self, yaw: float) -> Tuple[bool, str]:
        """
        旋转到指定朝向
        
        Args:
            yaw: 目标朝向 (度)
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            if not 0 <= yaw < 360:
                return False, "朝向应在 0-360 度之间"
            
            self.dji.requestSendEnableVirtualStick()
            response = self.dji.requestSendGotoYaw(yaw)
            self._record_command("GOTO_YAW", {"yaw": yaw})
            return True, f"旋转命令已发送: {response}"
        
        except Exception as e:
            return False, f"旋转失败: {str(e)}"
    
    def goto_altitude(self, altitude: float) -> Tuple[bool, str]:
        """
        升降到指定高度
        
        Args:
            altitude: 目标高度 (米)
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            if altitude < 0 or altitude > 500:
                return False, "高度应在 0-500 米之间"
            
            self.dji.requestSendEnableVirtualStick()
            response = self.dji.requestSendGotoAltitude(altitude)
            self._record_command("GOTO_ALTITUDE", {"altitude": altitude})
            return True, f"高度控制命令已发送: {response}"
        
        except Exception as e:
            return False, f"高度控制失败: {str(e)}"
    
    # ==================== 云台和相机控制 ====================
    
    def set_gimbal_pitch(self, pitch: float) -> Tuple[bool, str]:
        """
        设置云台俯仰角
        
        Args:
            pitch: 俯仰角 (度，-90 到 0)
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            if not -90 <= pitch <= 0:
                return False, "俯仰角应在 -90 到 0 度之间"
            
            response = self.dji.requestSendGimbalPitch(pitch)
            self._record_command("GIMBAL_PITCH", {"pitch": pitch})
            return True, f"云台俯仰命令已发送: {response}"
        
        except Exception as e:
            return False, f"设置云台俯仰失败: {str(e)}"
    
    def set_gimbal_yaw(self, yaw: float) -> Tuple[bool, str]:
        """
        设置云台偏航角
        
        Args:
            yaw: 偏航角 (度)
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            response = self.dji.requestSendGimbalYaw(yaw)
            self._record_command("GIMBAL_YAW", {"yaw": yaw})
            return True, f"云台偏航命令已发送: {response}"
        
        except Exception as e:
            return False, f"设置云台偏航失败: {str(e)}"
    
    def set_camera_zoom(self, zoom_ratio: float) -> Tuple[bool, str]:
        """
        设置相机缩放倍率
        
        Args:
            zoom_ratio: 缩放倍率 (1-20)
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            if not 1 <= zoom_ratio <= 20:
                return False, "缩放倍率应在 1-20 之间"
            
            response = self.dji.requestSendZoomRatio(zoom_ratio)
            self._record_command("CAMERA_ZOOM", {"zoom_ratio": zoom_ratio})
            return True, f"相机缩放命令已发送: {response}"
        
        except Exception as e:
            return False, f"设置相机缩放失败: {str(e)}"
    
    def start_recording(self) -> Tuple[bool, str]:
        """
        开始录制
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            response = self.dji.requestCameraStartRecording()
            self._record_command("CAMERA_START_RECORDING", {})
            return True, f"开始录制: {response}"
        
        except Exception as e:
            return False, f"开始录制失败: {str(e)}"
    
    def stop_recording(self) -> Tuple[bool, str]:
        """
        停止录制
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            response = self.dji.requestCameraStopRecording()
            self._record_command("CAMERA_STOP_RECORDING", {})
            return True, f"停止录制: {response}"
        
        except Exception as e:
            return False, f"停止录制失败: {str(e)}"
    
    # ==================== 任务管理 ====================
    
    def abort_mission(self) -> Tuple[bool, str]:
        """
        中止任务
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            response = self.dji.requestAbortMission()
            self._record_command("ABORT_MISSION", {})
            return True, f"任务已中止: {response}"
        
        except Exception as e:
            return False, f"中止任务失败: {str(e)}"
    
    def set_rth_altitude(self, altitude: float) -> Tuple[bool, str]:
        """
        设置返回家点时的高度
        
        Args:
            altitude: 高度 (米)
        
        Returns:
            (是否成功, 响应信息)
        """
        try:
            if altitude < 0 or altitude > 500:
                return False, "高度应在 0-500 米之间"
            
            response = self.dji.requestSetRTHAltitude(altitude)
            self._record_command("SET_RTH_ALTITUDE", {"altitude": altitude})
            return True, f"RTH 高度设置完成: {response}"
        
        except Exception as e:
            return False, f"设置 RTH 高度失败: {str(e)}"
    
    # ==================== 辅助函数 ====================
    
    def _check_safe_to_operate(self, operation: str) -> bool:
        """
        检查是否安全执行操作
        
        Args:
            operation: 操作名称
        
        Returns:
            是否安全
        """
        battery = self.get_battery()
        if battery < 15:
            print(f"警告: 电池过低 ({battery}%)，不建议执行 {operation}")
            return False
        
        return True
    
    def _record_command(self, cmd_type: str, params: Dict[str, Any]):
        """记录命令历史"""
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.command_history.append({
            "timestamp": timestamp,
            "type": cmd_type,
            "params": params
        })
    
    def get_command_history(self) -> list:
        """获取命令历史"""
        return self.command_history.copy()
    
    def clear_command_history(self):
        """清空命令历史"""
        self.command_history = []
