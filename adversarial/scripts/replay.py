#!/usr/bin/env python3

import argparse
import struct
import sys
import time

import imc

PCAP_MAGIC = 0xA1B2C3D4
PCAP_MAGIC_SWAPPED = 0xD4C3B2A1
LINKTYPE_ETHERNET = 1


def read_pcap(filepath, mgid_filter=None, update_timestamps=False, update_src=None):
    with open(filepath, "rb") as f:
        ghdr = f.read(24)
        if len(ghdr) < 24:
            sys.exit("Not a valid pcap file")

        magic = struct.unpack("<I", ghdr[:4])[0]
        if magic == PCAP_MAGIC:
            endian = "<"
        elif magic == PCAP_MAGIC_SWAPPED:
            endian = ">"
        else:
            sys.exit(f"Unknown pcap magic: 0x{magic:08X}")

        _, _, _, _, _, link_type = struct.unpack(endian + "IHHiII", ghdr[4:])
        if link_type != LINKTYPE_ETHERNET:
            sys.exit(f"Unsupported link type: {link_type}")

        packets = []
        while True:
            rec_hdr = f.read(16)
            if len(rec_hdr) < 16:
                break

            ts_sec, ts_usec, incl_len, orig_len = struct.unpack(endian + "IIII", rec_hdr)
            raw = f.read(incl_len)
            if len(raw) < incl_len:
                break

            ts = ts_sec + ts_usec / 1e6

            eth_type = struct.unpack(">H", raw[12:14])[0]
            if eth_type != 0x0800:
                continue

            ip_ihl = (raw[14] & 0x0F) * 4
            ip_proto = raw[14 + 9]
            if ip_proto != 17:
                continue

            udp_offset = 14 + ip_ihl
            udp_payload = raw[udp_offset + 8:]

            if len(udp_payload) < 22:
                continue

            sync = struct.unpack("<H", udp_payload[:2])[0]
            if sync != 0xFE54:
                continue

            mgid = struct.unpack("<H", udp_payload[2:4])[0]
            if mgid_filter is not None and mgid != mgid_filter:
                continue

            payload = bytearray(udp_payload)

            if update_timestamps:
                struct.pack_into("<d", payload, 6, time.time())

            if update_src is not None:
                struct.pack_into("<H", payload, 14, update_src)

            if update_timestamps or update_src is not None:
                body = bytes(payload[:-2])
                new_crc = imc.crc16(body)
                struct.pack_into("<H", payload, len(payload) - 2, new_crc)

            packets.append((ts, mgid, bytes(payload)))

    return packets


def replay(packets, host, port, speed=1.0, loop=False, fixed_delay=None):
    total_sent = 0

    while True:
        prev_ts = None
        for ts, mgid, pkt in packets:
            if prev_ts is not None and fixed_delay is None:
                gap = (ts - prev_ts) / speed
                if gap > 0:
                    time.sleep(gap)
            elif fixed_delay is not None:
                time.sleep(fixed_delay)

            imc.send(pkt, host, port)
            total_sent += 1
            prev_ts = ts

        if not loop:
            break

    return total_sent


def main():
    parser = argparse.ArgumentParser(description="Replay IMC packets from a pcap file")
    parser.add_argument("pcap", help="Path to pcap file")
    parser.add_argument("--target", required=True, help="HOST:PORT")
    parser.add_argument("--mgid", type=int, default=None, help="Only replay this message ID")
    parser.add_argument("--speed", type=float, default=1.0, help="Time scaling factor")
    parser.add_argument("--delay", type=float, default=None, help="Fixed delay between packets (s)")
    parser.add_argument("--update-timestamps", action="store_true",
                        help="Rewrite IMC timestamps to current time")
    parser.add_argument("--update-src", default=None,
                        help="Replace source IMC address (e.g., 0x00D1)")
    parser.add_argument("--loop", action="store_true", help="Loop the capture indefinitely")

    args = parser.parse_args()
    host, port = args.target.rsplit(":", 1)
    port = int(port)

    update_src = int(args.update_src, 0) if args.update_src else None

    print(f"Reading {args.pcap}...")
    packets = read_pcap(args.pcap, args.mgid, args.update_timestamps, update_src)
    print(f"Loaded {len(packets)} IMC packets")

    if not packets:
        sys.exit("No matching packets found")

    try:
        sent = replay(packets, host, port, args.speed, args.loop, args.delay)
        print(f"Replayed {sent} packets to {host}:{port}")
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
