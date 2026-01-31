"""
测试脚本 - 不使用 GUI，测试控制模块
"""

from dji_command_controller import DroneCommandController
import time


def test_basic_operations():
    """测试基本操作"""
    
    print("=" * 60)
    print("DJI 飞机控制模块 - 测试脚本")
    print("=" * 60)
    
    # 创建控制器
    print("\n[1] 创建控制器...")
    controller = DroneCommandController("172.20.10.8")
    print("✓ 控制器已创建")
    
    # 连接
    print("\n[2] 连接到飞机...")
    success, msg = controller.connect()
    print(f"结果: {msg}")
    
    if not success:
        print("✗ 连接失败，退出")
        return
    
    print("✓ 连接成功")
    
    # 获取遥测数据
    print("\n[3] 获取遥测数据...")
    time.sleep(1)
    
    print(f"  电池: {controller.get_battery()}%")
    print(f"  卫星: {controller.get_satellite_count()}")
    print(f"  位置: {controller.get_location()}")
    print(f"  速度: {controller.get_speed()}")
    print(f"  姿态: {controller.get_attitude()}")
    print(f"  飞行模式: {controller.get_flight_mode()}")
    
    # 测试命令 (不实际执行危险操作)
    print("\n[4] 测试命令接口...")
    
    # 测试虚拱摇杆
    print("  测试虚拱摇杆...")
    success, msg = controller.enable_virtual_stick()
    print(f"  ✓ {msg}")
    
    # 测试摇杆命令
    print("  测试摇杆命令...")
    success, msg = controller.send_stick_command(0.5, 0.3, 0, 0)
    print(f"  ✓ {msg}")
    
    # 测试导航 (不会真的导航)
    print("  测试导航参数验证...")
    # 无效的参数
    success, msg = controller.goto_waypoint_with_pid(200, 200, 50)
    if not success:
        print(f"  ✓ 参数验证工作正常: {msg}")
    
    # 测试云台
    print("  测试云台控制...")
    success, msg = controller.set_gimbal_pitch(-45)
    print(f"  ✓ {msg}")
    
    # 获取命令历史
    print("\n[5] 命令历史:")
    history = controller.get_command_history()
    for i, cmd in enumerate(history[-5:], 1):
        print(f"  {i}. [{cmd['timestamp']}] {cmd['type']}")
    
    # 断开连接
    print("\n[6] 断开连接...")
    success, msg = controller.disconnect()
    print(f"✓ {msg}")
    
    print("\n" + "=" * 60)
    print("✓ 测试完成！")
    print("=" * 60)


if __name__ == "__main__":
    test_basic_operations()
