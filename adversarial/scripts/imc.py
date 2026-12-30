#!/usr/bin/env python3

import math
import socket
import struct
import time

IMC_SPEC = "https://www.lsts.pt/docs/imc/master/Message%20Format.html"
IMC_XML = "https://github.com/LSTS/imc"

SYNC = 0xFE54
HEADER_SIZE = 20

MGID = {
    "Heartbeat": 150,
    "Announce": 151,
    "GpsFix": 253,
    "EstimatedState": 350,
    "Goto": 450,
    "PlanControl": 559,
}

CRC_TABLE = []
for i in range(256):
    crc = i
    for _ in range(8):
        if crc & 1:
            crc = (crc >> 1) ^ 0xA001
        else:
            crc >>= 1
    CRC_TABLE.append(crc)


def crc16(data):
    crc = 0
    for b in data:
        crc = CRC_TABLE[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc & 0xFFFF


def deg2rad(deg):
    return deg * math.pi / 180.0


def _plaintext(s):
    encoded = s.encode("utf-8") if s else b""
    return struct.pack("<H", len(encoded)) + encoded


def _null_message():
    return struct.pack("<H", 0xFFFF)


def _message_list_empty():
    return struct.pack("<H", 0)


def header(mgid, payload_size, src, dst=0xFFFF, src_ent=0xFF, dst_ent=0xFF, timestamp=None):
    if timestamp is None:
        timestamp = time.time()
    return struct.pack(
        "<HHHdHBHB",
        SYNC, mgid, payload_size,
        timestamp,
        src, src_ent,
        dst, dst_ent,
    )


def packet(mgid, payload, src, dst=0xFFFF, src_ent=0xFF, dst_ent=0xFF, timestamp=None):
    hdr = header(mgid, len(payload), src, dst, src_ent, dst_ent, timestamp)
    body = hdr + payload
    crc = crc16(body)
    return body + struct.pack("<H", crc)


def parse_header(data):
    if len(data) < HEADER_SIZE:
        return None
    sync, mgid, size, ts, src, se, dst, de = struct.unpack("<HHHdHBHB", data[:HEADER_SIZE])
    return {
        "sync": sync, "mgid": mgid, "size": size,
        "timestamp": ts, "src": src, "src_ent": se,
        "dst": dst, "dst_ent": de,
    }


def send(pkt, host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(pkt, (host, port))


def heartbeat():
    return b""


def estimated_state(lat=0, lon=0, height=0, x=0, y=0, z=0,
                    phi=0, theta=0, psi=0, u=0, v=0, w=0,
                    vx=0, vy=0, vz=0, p=0, q=0, r=0,
                    depth=0, alt=-1):
    return struct.pack(
        "<dd18f",
        lat, lon,
        height, x, y, z,
        phi, theta, psi,
        u, v, w,
        vx, vy, vz,
        p, q, r,
        depth, alt,
    )


def gps_fix(lat=0, lon=0, height=0, validity=0xFFFF, fix_type=1,
            utc_year=2026, utc_month=1, utc_day=1, utc_time=0,
            satellites=12, cog=0, sog=0, hdop=1.0, vdop=1.5,
            hacc=1.0, vacc=1.5):
    return struct.pack(
        "<HBHBBfddfBffffff",
        validity, fix_type,
        utc_year, utc_month, utc_day, utc_time,
        lat, lon, height,
        satellites, cog, sog,
        hdop, vdop, hacc, vacc,
    )


def plan_control(op, plan_id="", type_val=0, request_id=0, flags=0):
    payload = struct.pack("<BBH", type_val, op, request_id)
    payload += _plaintext(plan_id)
    payload += struct.pack("<H", flags)
    payload += _null_message()
    payload += _plaintext("")
    return payload


def goto_maneuver(lat=0, lon=0, z=0, z_units=1, speed=1.5, speed_units=0,
                  timeout=60, roll=0, pitch=0, yaw=0):
    payload = struct.pack(
        "<HddfBfBddd",
        timeout,
        lat, lon, z, z_units,
        speed, speed_units,
        roll, pitch, yaw,
    )
    payload += _plaintext("")
    return payload


def announce(sys_name, sys_type=1, owner=0, lat=0, lon=0, height=0, services=""):
    payload = _plaintext(sys_name)
    payload += struct.pack("<BHddf", sys_type, owner, lat, lon, height)
    payload += _plaintext(services)
    return payload


if __name__ == "__main__":
    pkt = packet(MGID["Heartbeat"], heartbeat(), src=0x0001)
    hdr = parse_header(pkt)
    print(f"Heartbeat packet: {len(pkt)} bytes")
    print(f"Header: {hdr}")

    pkt = packet(MGID["EstimatedState"],
                 estimated_state(lat=deg2rad(41.1780), lon=deg2rad(-8.5981), depth=5.0),
                 src=0x00D1)
    print(f"EstimatedState packet: {len(pkt)} bytes")

    pkt = packet(MGID["GpsFix"],
                 gps_fix(lat=deg2rad(41.1780), lon=deg2rad(-8.5981)),
                 src=0x00D1)
    print(f"GpsFix packet: {len(pkt)} bytes")

    pkt = packet(MGID["PlanControl"],
                 plan_control(op=0, plan_id="test-plan"),
                 src=0x4000)
    print(f"PlanControl packet: {len(pkt)} bytes")

    print("All packets built successfully.")
