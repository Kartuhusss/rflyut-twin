"""
DJI 飞机控制面板 - 启动脚本
直接运行此文件启动 GUI 控制面板
"""

import sys
import os

# 确保在正确的目录
if __name__ == "__main__":
    try:
        # 检查依赖
        import tkinter as tk
        print("✓ tkinter 已安装")
    except ImportError:
        print("✗ 错误: tkinter 未安装")
        print("  请运行: pip install tk")
        sys.exit(1)
    
    try:
        import requests
        print("✓ requests 已安装")
    except ImportError:
        print("✗ 错误: requests 未安装")
        print("  请运行: pip install requests")
        sys.exit(1)
    
    # 检查必要文件
    required_files = ["djiInterface.py", "dji_command_controller.py", "drone_control_panel.py"]
    for file in required_files:
        if not os.path.exists(file):
            print(f"✗ 错误: 文件不存在 - {file}")
            sys.exit(1)
    
    print("✓ 所有文件已找到")
    print("\n启动 DJI 飞机控制面板...\n")
    
    # 导入并启动
    from drone_control_panel import main
    main()
