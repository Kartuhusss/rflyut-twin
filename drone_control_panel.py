"""
DJI 飞机控制 UI 界面
基于 tkinter 的图形界面，用于安全地发送控制指令
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import time
import subprocess
import sys
import os
from dji_command_controller import DroneCommandController


class DroneControlGUI:
    """DJI 飞机控制图形界面"""
    
    def __init__(self, root):
        """
        初始化 GUI
        
        Args:
            root: tkinter root window
        """
        self.root = root
        self.root.title("DJI 飞机控制面板")
        self.root.geometry("1200x800")
        
        # 控制器
        self.controller = None
        self.monitoring = False
        self.monitor_thread = None
        self._stick_repeat_job = None
        self._stick_repeat_active = False
        self._stick_repeat_started = False
        self._stick_repeat_delay_ms = 200
        self._stick_repeat_interval_ms = 50
        # twin.py process management
        self._twin_process = None
        self._twin_thread = None
        self._twin_running = False
        # virtual stick state
        self._virtual_stick_enabled = False
        
        # 创建 UI
        self._create_ui()
    
    def _create_ui(self):
        """创建用户界面"""
        
        # ==================== 连接面板 ====================
        connection_frame = ttk.LabelFrame(self.root, text="连接管理", padding=10)
        connection_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=5)
        
        ttk.Label(connection_frame, text="RC IP:").pack(side=tk.LEFT, padx=5)
        self.ip_entry = ttk.Entry(connection_frame, width=20)
        self.ip_entry.insert(0, "172.20.10.8")
        self.ip_entry.pack(side=tk.LEFT, padx=5)
        
        self.connect_btn = ttk.Button(connection_frame, text="连接", 
                                      command=self._on_connect)
        self.connect_btn.pack(side=tk.LEFT, padx=5)
        
        self.disconnect_btn = ttk.Button(connection_frame, text="断开连接", 
                                         command=self._on_disconnect, state=tk.DISABLED)
        self.disconnect_btn.pack(side=tk.LEFT, padx=5)
        
        # 状态指示器
        self.status_label = ttk.Label(connection_frame, text="未连接", 
                                      foreground="red", font=("Arial", 12, "bold"))
        self.status_label.pack(side=tk.LEFT, padx=20)

        # twin.py start/stop
        twin_frame = ttk.Frame(connection_frame)
        twin_frame.pack(side=tk.LEFT, padx=5)
        self._start_twin_btn = ttk.Button(twin_frame, text="启动 twin.py",
                          command=self._safe_command(self._start_twin))
        self._start_twin_btn.pack(side=tk.LEFT, padx=2)
        self._stop_twin_btn = ttk.Button(twin_frame, text="停止 twin.py", state=tk.DISABLED,
                         command=self._safe_command(self._stop_twin))
        self._stop_twin_btn.pack(side=tk.LEFT, padx=2)
        
        # ==================== 遥测数据显示 ====================
        telemetry_frame = ttk.LabelFrame(self.root, text="飞机状态 (实时)", padding=10)
        telemetry_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        
        # 创建显示面板
        self.telemetry_text = scrolledtext.ScrolledText(telemetry_frame, height=20, width=50)
        self.telemetry_text.pack(fill=tk.BOTH, expand=True)
        
        # 更新遥测按钮
        ttk.Button(telemetry_frame, text="刷新状态", 
                  command=self._update_telemetry).pack(pady=5)
        
        # ==================== 命令发送面板 ====================
        command_frame = ttk.LabelFrame(self.root, text="控制命令", padding=10)
        command_frame.grid(row=1, column=1, sticky="nsew", padx=10, pady=5)
        
        # 创建笔记本控件用于分类命令
        notebook = ttk.Notebook(command_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # 基本飞行命令标签页
        self._create_basic_flight_tab(notebook)
        
        # 虚拱摇杆标签页
        self._create_stick_tab(notebook)
        
        # 导航标签页
        self._create_navigation_tab(notebook)
        
        # 云台/相机标签页
        self._create_gimbal_camera_tab(notebook)
        
        # 其他命令标签页
        self._create_misc_tab(notebook)
        
        # ==================== 命令历史 ====================
        history_frame = ttk.LabelFrame(self.root, text="命令历史记录", padding=10)
        history_frame.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=10, pady=5)
        
        self.history_text = scrolledtext.ScrolledText(history_frame, height=8, width=100)
        self.history_text.pack(fill=tk.BOTH, expand=True)
        
        # 清空历史按钮
        ttk.Button(history_frame, text="清空历史", 
                  command=self._clear_history).pack(pady=5)
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(1, weight=1)
    
    def _create_basic_flight_tab(self, notebook):
        """创建基本飞行命令标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="基本飞行")
        
        button_frame = ttk.Frame(frame)
        button_frame.pack(pady=20)
        
        # 起飞
        ttk.Button(button_frame, text="起飞", width=15,
                  command=self._safe_command(self._takeoff)).grid(row=0, column=0, padx=5, pady=5)
        
        # 降落
        ttk.Button(button_frame, text="降落", width=15,
                  command=self._safe_command(self._land)).grid(row=0, column=1, padx=5, pady=5)
        
        # 返回家点
        ttk.Button(button_frame, text="返回家点 (RTH)", width=15,
                  command=self._safe_command(self._rth)).grid(row=0, column=2, padx=5, pady=5)
        
        # 中止任务
        ttk.Button(button_frame, text="中止任务", width=15,
                  command=self._safe_command(self._abort)).grid(row=1, column=0, padx=5, pady=5)
        
        # 启用虚拱摇杆
        ttk.Button(button_frame, text="启用虚拱摇杆", width=15,
                  command=self._safe_command(self._enable_stick)).grid(row=1, column=1, padx=5, pady=5)
    
    def _create_stick_tab(self, notebook):
        """创建虚拱摇杆标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="虚拱摇杆")
        
        scroll_container, content_frame = self._create_scrollable_container(frame)
        scroll_container.pack(padx=20, pady=20, fill=tk.BOTH, expand=True)
        
        # 说明
        info_text = """虚拱摇杆控制 (实时)
摇杆值范围: -1.0 到 1.0

左摇杆:
  X: 负=逆时针，正=顺时针 (旋转)
  Y: 负=下降，正=上升 (升降)

右摇杆:
  X: 负=向左，正=向右 (左右移动)
  Y: 负=向后，正=向前 (前后移动)
"""
        ttk.Label(content_frame, text=info_text, justify=tk.LEFT, 
                 foreground="gray").pack(anchor="w", pady=10)

        # 显示虚拟摇杆启用按钮与状态（醒目位置）
        status_frame = ttk.Frame(content_frame)
        status_frame.pack(fill=tk.X, pady=8)

        self._enable_vs_btn = ttk.Button(status_frame, text="启用虚拟摇杆", width=20,
                         command=self._safe_command(self._enable_virtual_stick_ui))
        self._enable_vs_btn.pack(side=tk.LEFT, padx=5)

        self._vs_status_label = ttk.Label(status_frame, text="虚拟摇杆: 未启用", foreground="red",
                         font=("Arial", 11, "bold"))
        self._vs_status_label.pack(side=tk.RIGHT, padx=5)
        
        # 参数输入
        params_frame = ttk.LabelFrame(content_frame, text="摇杆参数", padding=10)
        params_frame.pack(fill=tk.X, pady=10)
        
        # 左摇杆 X
        ttk.Label(params_frame, text="左摇杆 X (旋转):").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.left_x_var = tk.StringVar(value="0.0")
        ttk.Entry(params_frame, textvariable=self.left_x_var, width=15).grid(row=0, column=1, padx=5, pady=5)
        
        # 左摇杆 Y
        ttk.Label(params_frame, text="左摇杆 Y (升降):").grid(row=0, column=2, sticky="w", padx=5, pady=5)
        self.left_y_var = tk.StringVar(value="0.0")
        ttk.Entry(params_frame, textvariable=self.left_y_var, width=15).grid(row=0, column=3, padx=5, pady=5)
        
        # 右摇杆 X
        ttk.Label(params_frame, text="右摇杆 X (左右):").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.right_x_var = tk.StringVar(value="0.0")
        ttk.Entry(params_frame, textvariable=self.right_x_var, width=15).grid(row=1, column=1, padx=5, pady=5)
        
        # 右摇杆 Y
        ttk.Label(params_frame, text="右摇杆 Y (前后):").grid(row=1, column=2, sticky="w", padx=5, pady=5)
        self.right_y_var = tk.StringVar(value="0.0")
        ttk.Entry(params_frame, textvariable=self.right_y_var, width=15).grid(row=1, column=3, padx=5, pady=5)
        
        # 快捷按钮
        quick_frame = ttk.LabelFrame(content_frame, text="快捷操作", padding=10)
        quick_frame.pack(fill=tk.X, pady=10)
        
        ttk.Button(quick_frame, text="上升", width=10,
              command=self._stick_up).grid(row=0, column=0, padx=5, pady=5)
        ttk.Button(quick_frame, text="下降", width=10,
              command=self._stick_down).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(quick_frame, text="向前", width=10,
              command=self._stick_forward).grid(row=0, column=2, padx=5, pady=5)
        ttk.Button(quick_frame, text="向后", width=10,
              command=self._stick_back).grid(row=0, column=3, padx=5, pady=5)
        ttk.Button(quick_frame, text="向左", width=10,
              command=self._stick_left).grid(row=1, column=0, padx=5, pady=5)
        ttk.Button(quick_frame, text="向右", width=10,
              command=self._stick_right).grid(row=1, column=1, padx=5, pady=5)
        ttk.Button(quick_frame, text="顺时针旋转", width=10,
              command=self._stick_clockwise).grid(row=1, column=2, padx=5, pady=5)
        ttk.Button(quick_frame, text="逆时针旋转", width=10,
              command=self._stick_counterclockwise).grid(row=1, column=3, padx=5, pady=5)
        ttk.Button(quick_frame, text="悬停", width=10,
              command=self._stick_hover).grid(row=2, column=0, padx=5, pady=5)
        
        # 发送/连续发送按钮
        send_frame = ttk.Frame(content_frame)
        send_frame.pack(pady=10)
        ttk.Button(send_frame, text="发送摇杆命令", width=20,
              command=self._safe_command(self._send_stick)).grid(row=0, column=0, padx=5)
        self._continuous_send_btn = ttk.Button(send_frame, text="开始连续发送", width=20,
              command=self._safe_command(self._start_continuous_send))
        self._continuous_send_btn.grid(row=0, column=1, padx=5)
        self._stop_send_btn = ttk.Button(send_frame, text="停止发送", width=15,
              command=self._safe_command(self._stop_continuous_send), state=tk.DISABLED)
        self._stop_send_btn.grid(row=0, column=2, padx=5)

    def _create_scrollable_container(self, parent):
        """创建带垂直滚动条的容器"""
        container = ttk.Frame(parent)
        canvas = tk.Canvas(container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient=tk.VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        content_frame = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=content_frame, anchor="nw")

        def on_frame_configure(_event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def on_canvas_configure(event):
            canvas.itemconfigure(window_id, width=event.width)

        content_frame.bind("<Configure>", on_frame_configure)
        canvas.bind("<Configure>", on_canvas_configure)

        return container, content_frame
    
    def _create_navigation_tab(self, notebook):
        """创建导航标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="导航")
        
        content_frame = ttk.Frame(frame)
        content_frame.pack(padx=20, pady=20, fill=tk.BOTH, expand=True)
        
        # GPS 航点导航
        waypoint_frame = ttk.LabelFrame(content_frame, text="GPS 航点导航", padding=10)
        waypoint_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(waypoint_frame, text="纬度:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.wp_lat_var = tk.StringVar(value="39.9")
        ttk.Entry(waypoint_frame, textvariable=self.wp_lat_var, width=20).grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(waypoint_frame, text="经度:").grid(row=0, column=2, sticky="w", padx=5, pady=5)
        self.wp_lon_var = tk.StringVar(value="116.4")
        ttk.Entry(waypoint_frame, textvariable=self.wp_lon_var, width=20).grid(row=0, column=3, padx=5, pady=5)
        
        ttk.Label(waypoint_frame, text="高度 (m):").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.wp_alt_var = tk.StringVar(value="50")
        ttk.Entry(waypoint_frame, textvariable=self.wp_alt_var, width=20).grid(row=1, column=1, padx=5, pady=5)
        
        ttk.Label(waypoint_frame, text="朝向 (度):").grid(row=1, column=2, sticky="w", padx=5, pady=5)
        self.wp_yaw_var = tk.StringVar(value="0")
        ttk.Entry(waypoint_frame, textvariable=self.wp_yaw_var, width=20).grid(row=1, column=3, padx=5, pady=5)
        
        ttk.Label(waypoint_frame, text="速度 (m/s):").grid(row=2, column=0, sticky="w", padx=5, pady=5)
        self.wp_speed_var = tk.StringVar(value="5.0")
        ttk.Entry(waypoint_frame, textvariable=self.wp_speed_var, width=20).grid(row=2, column=1, padx=5, pady=5)
        
        ttk.Button(waypoint_frame, text="导航到航点", width=20,
                  command=self._safe_command(self._goto_waypoint)).grid(row=3, column=0, columnspan=4, pady=10)
        
        # 朝向控制
        yaw_frame = ttk.LabelFrame(content_frame, text="朝向控制", padding=10)
        yaw_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(yaw_frame, text="目标朝向 (度):").pack(side=tk.LEFT, padx=5)
        self.yaw_var = tk.StringVar(value="0")
        ttk.Entry(yaw_frame, textvariable=self.yaw_var, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(yaw_frame, text="旋转", width=15,
                  command=self._safe_command(self._goto_yaw)).pack(side=tk.LEFT, padx=5)
        
        # 高度控制
        altitude_frame = ttk.LabelFrame(content_frame, text="高度控制", padding=10)
        altitude_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(altitude_frame, text="目标高度 (m):").pack(side=tk.LEFT, padx=5)
        self.alt_var = tk.StringVar(value="50")
        ttk.Entry(altitude_frame, textvariable=self.alt_var, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(altitude_frame, text="升/降", width=15,
                  command=self._safe_command(self._goto_altitude)).pack(side=tk.LEFT, padx=5)
    
    def _create_gimbal_camera_tab(self, notebook):
        """创建云台/相机标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="云台/相机")
        
        content_frame = ttk.Frame(frame)
        content_frame.pack(padx=20, pady=20, fill=tk.BOTH, expand=True)
        
        # 云台控制
        gimbal_frame = ttk.LabelFrame(content_frame, text="云台控制", padding=10)
        gimbal_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(gimbal_frame, text="俯仰角 (度, -90 到 0):").pack(side=tk.LEFT, padx=5)
        self.pitch_var = tk.StringVar(value="-45")
        ttk.Entry(gimbal_frame, textvariable=self.pitch_var, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(gimbal_frame, text="设置俯仰", width=15,
                  command=self._safe_command(self._set_gimbal_pitch)).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(gimbal_frame, text="偏航角 (度):").pack(side=tk.LEFT, padx=5)
        self.gimbal_yaw_var = tk.StringVar(value="0")
        ttk.Entry(gimbal_frame, textvariable=self.gimbal_yaw_var, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(gimbal_frame, text="设置偏航", width=15,
                  command=self._safe_command(self._set_gimbal_yaw)).pack(side=tk.LEFT, padx=5)
        
        # 相机缩放
        zoom_frame = ttk.LabelFrame(content_frame, text="相机缩放", padding=10)
        zoom_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(zoom_frame, text="缩放倍率 (1-20):").pack(side=tk.LEFT, padx=5)
        self.zoom_var = tk.StringVar(value="1.0")
        ttk.Entry(zoom_frame, textvariable=self.zoom_var, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(zoom_frame, text="设置缩放", width=15,
                  command=self._safe_command(self._set_zoom)).pack(side=tk.LEFT, padx=5)
        
        # 录制控制
        record_frame = ttk.LabelFrame(content_frame, text="录制控制", padding=10)
        record_frame.pack(fill=tk.X, pady=10)
        
        ttk.Button(record_frame, text="开始录制", width=15,
                  command=self._safe_command(self._start_recording)).pack(side=tk.LEFT, padx=5)
        ttk.Button(record_frame, text="停止录制", width=15,
                  command=self._safe_command(self._stop_recording)).pack(side=tk.LEFT, padx=5)
    
    def _create_misc_tab(self, notebook):
        """创建其他命令标签页"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="其他")
        
        content_frame = ttk.Frame(frame)
        content_frame.pack(padx=20, pady=20, fill=tk.BOTH, expand=True)
        
        # RTH 高度设置
        rth_alt_frame = ttk.LabelFrame(content_frame, text="返回家点高度设置", padding=10)
        rth_alt_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(rth_alt_frame, text="RTH 高度 (m):").pack(side=tk.LEFT, padx=5)
        self.rth_alt_var = tk.StringVar(value="30")
        ttk.Entry(rth_alt_frame, textvariable=self.rth_alt_var, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(rth_alt_frame, text="设置", width=15,
                  command=self._safe_command(self._set_rth_altitude)).pack(side=tk.LEFT, padx=5)
    
    # ==================== 命令回调函数 ====================
    
    def _on_connect(self):
        """连接到飞机"""
        rc_ip = self.ip_entry.get().strip()
        if not rc_ip:
            messagebox.showerror("错误", "请输入 RC IP 地址")
            return
        
        # 创建控制器
        self.controller = DroneCommandController(rc_ip)
        success, message = self.controller.connect()
        
        if success:
            messagebox.showinfo("成功", message)
            self.status_label.config(text="已连接", foreground="green")
            self.connect_btn.config(state=tk.DISABLED)
            self.disconnect_btn.config(state=tk.NORMAL)
            self._start_monitoring()
        else:
            messagebox.showerror("连接失败", message)
            self.controller = None
    
    def _on_disconnect(self):
        """断开连接"""
        if not self.controller:
            return
        
        self._stop_monitoring()
        success, message = self.controller.disconnect()
        
        if success:
            messagebox.showinfo("成功", message)
        else:
            messagebox.showerror("错误", message)

    # ==================== twin.py 管理 ====================
    def _start_twin(self):
        """启动 twin.py 子进程并将输出写入命令历史"""
        if self._twin_running:
            return

        twin_path = os.path.join(os.path.dirname(__file__), "twin.py")
        if not os.path.isfile(twin_path):
            messagebox.showerror("错误", f"未找到 twin.py: {twin_path}")
            return

        try:
            # 启动子进程
            proc = subprocess.Popen([sys.executable, twin_path], cwd=os.path.dirname(__file__),
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    bufsize=1, universal_newlines=True)
        except Exception as e:
            messagebox.showerror("错误", f"启动 twin.py 失败: {e}")
            return

        self._twin_process = proc
        self._twin_running = True
        self._start_twin_btn.config(state=tk.DISABLED)
        self._stop_twin_btn.config(state=tk.NORMAL)

        # 启动线程读取输出
        def reader():
            try:
                for line in proc.stdout:
                    text = line.rstrip() + "\n"
                    # Sanitize characters that can't be encoded in GBK to avoid
                    # "'gbk' codec can't encode" errors on Windows consoles/locales.
                    try:
                        safe = text.encode('gbk', errors='strict').decode('gbk')
                    except Exception:
                        safe = text.encode('gbk', errors='replace').decode('gbk')
                    self.root.after(0, lambda t=safe: (self.history_text.insert(tk.END, t), self.history_text.see(tk.END)))
            except Exception:
                pass
            finally:
                # 进程退出，更新状态
                self._twin_running = False
                self._twin_process = None
                self.root.after(0, lambda: (self._start_twin_btn.config(state=tk.NORMAL), self._stop_twin_btn.config(state=tk.DISABLED)))

        self._twin_thread = threading.Thread(target=reader, daemon=True)
        self._twin_thread.start()

    def _stop_twin(self):
        """停止 twin.py 子进程"""
        if not self._twin_running or not self._twin_process:
            return

        proc = self._twin_process
        try:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except Exception:
                proc.kill()
        except Exception as e:
            # 非致命错误，仅记录
            self.history_text.insert(tk.END, f"停止 twin.py 失败: {e}\n")
            self.history_text.see(tk.END)

        # reader thread will detect EOF and update UI
        
        self.status_label.config(text="未连接", foreground="red")
        self.connect_btn.config(state=tk.NORMAL)
        self.disconnect_btn.config(state=tk.DISABLED)
        self.controller = None
        # 断开时重置虚拟摇杆状态
        try:
            self._update_virtual_stick_status(False)
        except Exception:
            pass
    
    def _start_monitoring(self):
        """启动遥测监控"""
        self.monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
    
    def _stop_monitoring(self):
        """停止遥测监控"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2)
    
    def _monitor_loop(self):
        """遥测监控循环"""
        while self.monitoring and self.controller:
            try:
                self._update_telemetry()
                time.sleep(1)
            except:
                pass
    
    def _update_telemetry(self):
        """更新遥测数据显示"""
        if not self.controller:
            return
        
        try:
            telemetry = self.controller.get_telemetry()
            if not telemetry:
                return
            
            # 格式化遥测数据
            text = "=== 飞机状态 ===\n\n"
            
            battery = telemetry.get("batteryLevel", "N/A")
            text += f"电池: {battery}%\n"
            
            location = telemetry.get("location", {})
            text += f"位置: {location.get('latitude', 'N/A'):.8f}, {location.get('longitude', 'N/A'):.8f}\n"
            text += f"高度: {location.get('altitude', 'N/A'):.2f} m\n"
            
            speed = telemetry.get("speed", {})
            text += f"速度: X={speed.get('x', 0):.2f}, Y={speed.get('y', 0):.2f}, Z={speed.get('z', 0):.2f} m/s\n"
            
            attitude = telemetry.get("attitude", {})
            text += f"姿态: Pitch={attitude.get('pitch', 0):.1f}°, Roll={attitude.get('roll', 0):.1f}°, Yaw={attitude.get('yaw', 0):.1f}°\n"
            
            heading = telemetry.get("heading", "N/A")
            text += f"罗盘: {heading}°\n"
            
            sats = telemetry.get("satelliteCount", 0)
            text += f"卫星: {sats}\n"
            
            flight_mode = telemetry.get("flightMode", "N/A")
            text += f"飞行模式: {flight_mode}\n"
            
            is_recording = telemetry.get("isRecording", False)
            text += f"录制状态: {'正在录制' if is_recording else '未录制'}\n"
            
            # 更新显示
            self.telemetry_text.config(state=tk.NORMAL)
            self.telemetry_text.delete(1.0, tk.END)
            self.telemetry_text.insert(1.0, text)
            self.telemetry_text.config(state=tk.DISABLED)
        
        except Exception as e:
            print(f"更新遥测失败: {e}")
    
    def _safe_command(self, command_func):
        """创建安全的命令执行包装器"""
        def wrapper():
            if not self.controller or not self.controller.is_connected:
                messagebox.showerror("错误", "未连接到飞机")
                return
            command_func()
        return wrapper

    # ==================== 虚拟摇杆 UI 状态管理 ====================
    def _update_virtual_stick_status(self, enabled: bool):
        """更新 GUI 中的虚拟摇杆启用状态显示"""
        self._virtual_stick_enabled = bool(enabled)
        if hasattr(self, "_vs_status_label"):
            if self._virtual_stick_enabled:
                self._vs_status_label.config(text="虚拟摇杆: 已启用", foreground="green")
            else:
                self._vs_status_label.config(text="虚拟摇杆: 未启用", foreground="red")
        if hasattr(self, "_enable_vs_btn"):
            try:
                self._enable_vs_btn.config(state=(tk.DISABLED if self._virtual_stick_enabled else tk.NORMAL))
            except Exception:
                pass

    def _enable_virtual_stick_ui(self):
        """通过 UI 启用虚拟摇杆并更新状态显示"""
        try:
            if not self._ensure_connected(show_dialog=True):
                return
            success, msg = self.controller.enable_virtual_stick()
            self._show_result(success, msg)
            if success:
                self._update_virtual_stick_status(True)
        except Exception as e:
            messagebox.showerror("错误", f"启用虚拟摇杆异常: {e}")

    def _ensure_connected(self, show_dialog: bool = True) -> bool:
        """检查是否已连接到飞机"""
        if not self.controller or not self.controller.is_connected:
            if show_dialog:
                messagebox.showerror("错误", "未连接到飞机")
            return False
        return True

    def _cancel_stick_repeat_job(self):
        if self._stick_repeat_job is not None:
            try:
                self.root.after_cancel(self._stick_repeat_job)
            except Exception:
                pass
            self._stick_repeat_job = None

    def _start_continuous_send(self):
        """开始连续发送摇杆命令"""
        if not self._ensure_connected(show_dialog=True):
            return
        if self._stick_repeat_active:
            return
        self._stick_repeat_active = True
        self._stick_repeat_started = True
        if hasattr(self, "_continuous_send_btn"):
            self._continuous_send_btn.config(state=tk.DISABLED)
        if hasattr(self, "_stop_send_btn"):
            self._stop_send_btn.config(state=tk.NORMAL)
        self._schedule_stick_repeat()

    def _schedule_stick_repeat(self):
        if not self._stick_repeat_active:
            return
        self._send_stick(show_result=False)
        self._stick_repeat_job = self.root.after(
            self._stick_repeat_interval_ms, self._schedule_stick_repeat
        )

    def _stop_continuous_send(self):
        """停止连续发送摇杆命令"""
        if not self._stick_repeat_active:
            return
        self._stick_repeat_active = False
        self._stick_repeat_started = False
        self._cancel_stick_repeat_job()
        if hasattr(self, "_continuous_send_btn"):
            self._continuous_send_btn.config(state=tk.NORMAL)
        if hasattr(self, "_stop_send_btn"):
            self._stop_send_btn.config(state=tk.DISABLED)

        # 关键：停止时发送一次“悬停/零摇杆”
        self.left_x_var.set("0.0")
        self.left_y_var.set("0.0")
        self.right_x_var.set("0.0")
        self.right_y_var.set("0.0")
        self._send_stick(show_result=False)
    
    def _takeoff(self):
        """起飞"""
        if messagebox.askyesno("确认", "确认起飞？"):
            success, msg = self.controller.takeoff()
            self._show_result(success, msg)
    
    def _land(self):
        """降落"""
        if messagebox.askyesno("确认", "确认降落？"):
            success, msg = self.controller.land()
            self._show_result(success, msg)
    
    def _rth(self):
        """返回家点"""
        if messagebox.askyesno("确认", "确认返回家点？"):
            success, msg = self.controller.rth()
            self._show_result(success, msg)
    
    def _abort(self):
        """中止任务"""
        if messagebox.askyesno("确认", "确认中止任务？"):
            success, msg = self.controller.abort_mission()
            self._show_result(success, msg)
    
    def _enable_stick(self):
        """启用虚拱摇杆"""
        success, msg = self.controller.enable_virtual_stick()
        self._show_result(success, msg)
    
    def _send_stick(self, show_result: bool = True):
        """发送摇杆命令"""
        try:
            if not self._ensure_connected(show_dialog=show_result):
                return
            left_x = float(self.left_x_var.get())
            left_y = float(self.left_y_var.get())
            right_x = float(self.right_x_var.get())
            right_y = float(self.right_y_var.get())
            
            success, msg = self.controller.send_stick_command(left_x, left_y, right_x, right_y)
            if show_result:
                self._show_result(success, msg)
        except ValueError:
            messagebox.showerror("错误", "参数必须是数字")
    
    def _stick_up(self):
        """快捷: 上升"""
        self.left_y_var.set("0.5")
    
    def _stick_down(self):
        """快捷: 下降"""
        self.left_y_var.set("-0.5")
    
    def _stick_forward(self):
        """快捷: 向前"""
        self.right_y_var.set("0.3")
    
    def _stick_back(self):
        """快捷: 向后"""
        self.right_y_var.set("-0.3")
    
    def _stick_left(self):
        """快捷: 向左"""
        self.right_x_var.set("-0.3")
    
    def _stick_right(self):
        """快捷: 向右"""
        self.right_x_var.set("0.3")
    
    def _stick_clockwise(self):
        """快捷: 顺时针旋转"""
        self.left_x_var.set("0.3")
    
    def _stick_counterclockwise(self):
        """快捷: 逆时针旋转"""
        self.left_x_var.set("-0.3")
    
    def _stick_hover(self):
        """快捷: 悬停"""
        self.left_x_var.set("0.0")
        self.left_y_var.set("0.0")
        self.right_x_var.set("0.0")
        self.right_y_var.set("0.0")
    
    def _goto_waypoint(self):
        """导航到航点"""
        try:
            lat = float(self.wp_lat_var.get())
            lon = float(self.wp_lon_var.get())
            alt = float(self.wp_alt_var.get())
            yaw = float(self.wp_yaw_var.get())
            speed = float(self.wp_speed_var.get())
            
            if messagebox.askyesno("确认", f"确认导航到 ({lat}, {lon}, {alt}m)?"):
                success, msg = self.controller.goto_waypoint_with_pid(lat, lon, alt, yaw, speed)
                self._show_result(success, msg)
        except ValueError:
            messagebox.showerror("错误", "参数必须是数字")
    
    def _goto_yaw(self):
        """旋转到指定朝向"""
        try:
            yaw = float(self.yaw_var.get())
            success, msg = self.controller.goto_yaw(yaw)
            self._show_result(success, msg)
        except ValueError:
            messagebox.showerror("错误", "参数必须是数字")
    
    def _goto_altitude(self):
        """升降到指定高度"""
        try:
            alt = float(self.alt_var.get())
            success, msg = self.controller.goto_altitude(alt)
            self._show_result(success, msg)
        except ValueError:
            messagebox.showerror("错误", "参数必须是数字")
    
    def _set_gimbal_pitch(self):
        """设置云台俯仰"""
        try:
            pitch = float(self.pitch_var.get())
            success, msg = self.controller.set_gimbal_pitch(pitch)
            self._show_result(success, msg)
        except ValueError:
            messagebox.showerror("错误", "参数必须是数字")
    
    def _set_gimbal_yaw(self):
        """设置云台偏航"""
        try:
            yaw = float(self.gimbal_yaw_var.get())
            success, msg = self.controller.set_gimbal_yaw(yaw)
            self._show_result(success, msg)
        except ValueError:
            messagebox.showerror("错误", "参数必须是数字")
    
    def _set_zoom(self):
        """设置相机缩放"""
        try:
            zoom = float(self.zoom_var.get())
            success, msg = self.controller.set_camera_zoom(zoom)
            self._show_result(success, msg)
        except ValueError:
            messagebox.showerror("错误", "参数必须是数字")
    
    def _start_recording(self):
        """开始录制"""
        success, msg = self.controller.start_recording()
        self._show_result(success, msg)
    
    def _stop_recording(self):
        """停止录制"""
        success, msg = self.controller.stop_recording()
        self._show_result(success, msg)
    
    def _set_rth_altitude(self):
        """设置 RTH 高度"""
        try:
            alt = float(self.rth_alt_var.get())
            success, msg = self.controller.set_rth_altitude(alt)
            self._show_result(success, msg)
        except ValueError:
            messagebox.showerror("错误", "参数必须是数字")
    
    def _show_result(self, success: bool, message: str):
        """显示命令结果"""
        # 更新命令历史
        history = self.controller.get_command_history()
        if history:
            last_cmd = history[-1]
            history_text = f"[{last_cmd['timestamp']}] {last_cmd['type']}: {last_cmd['params']}\n"
            
            self.history_text.config(state=tk.NORMAL)
            self.history_text.insert(1.0, history_text)
            self.history_text.config(state=tk.DISABLED)
        
        # 显示结果对话框
        if success:
            messagebox.showinfo("成功", message)
        else:
            messagebox.showerror("失败", message)
    
    def _clear_history(self):
        """清空历史"""
        if messagebox.askyesno("确认", "确认清空命令历史？"):
            self.history_text.config(state=tk.NORMAL)
            self.history_text.delete(1.0, tk.END)
            self.history_text.config(state=tk.DISABLED)
            if self.controller:
                self.controller.clear_command_history()


def main():
    """主函数"""
    root = tk.Tk()
    gui = DroneControlGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
