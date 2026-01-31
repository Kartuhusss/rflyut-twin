# twin_wildbridge_to_airsim.py
import time
import math
import airsim

from wildbridge_telemetry0 import WildBridgeTelemetryClient
from geo_mapper import GeoAirsimMapper


RC_IP = "172.20.10.8"          # 你的遥控器/手机(跑WildBridge)的IP
AIRSIM_NAME = "TwinDrone"      # settings.json 里的 vehicle name

INJECT_HZ = 30.0               # 注入频率（姿态/位置刷新）
ALPHA = 0.5                    # 姿态低通（0~1，越小越稳但越滞后）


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
    sats = int(t.get("satellites", 0) or 0)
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


def main():
    # ---- AirSim ----
    client = airsim.MultirotorClient()
    client.confirmConnection()
    try:
        client.enableApiControl(True, vehicle_name=AIRSIM_NAME)
    except TypeError:
        client.enableApiControl(True, AIRSIM_NAME)

    # 当前 AirSim 初始 pose（用于锚点对齐，避免首帧跳变）
    init_pose = client.simGetVehiclePose(AIRSIM_NAME)
    init_pos = init_pose.position

    # ---- Telemetry ----
    tel = WildBridgeTelemetryClient(RC_IP, port=8081)
    tel.start()

    mapper = None

    # attitude smooth state
    roll_f = pitch_f = yaw_f = 0.0
    yaw_prev_raw = None

    # last good position (if GPS temporarily invalid, keep last)
    last_xyz = (init_pos.x_val, init_pos.y_val, init_pos.z_val)

    dt = 1.0 / INJECT_HZ
    last_print = 0.0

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

            # ---- periodic log ----
            if now - last_print > 0.5:
                last_print = now
                age = tel.get_latest_age_s()
                sats = t.get("satellites", None)
                loc = t.get("location", None)
                print(f"[TELEM] age={None if age is None else round(age*1000)}ms sats={sats} loc={loc} | airsim_xyz=({x:.2f},{y:.2f},{z:.2f}) rpy=({roll_f:.1f},{pitch_f:.1f},{yaw_f:.1f})")

        time.sleep(dt)


if __name__ == "__main__":
    main()
