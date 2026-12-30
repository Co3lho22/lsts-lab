#!/usr/bin/env python3
"""Generate a Wireshark Lua dissector from LSTS IMC XML definitions.

Downloads IMC.xml and IMC_Addresses.xml from the LSTS/imc GitHub repo,
parses the message definitions, and generates imc.lua -- a self-contained
Wireshark Lua dissector for the IMC protocol.

Usage:
    python3 generate-dissector.py

The script caches the XML files alongside itself; delete them to
re-download. Output: imc.lua in the same directory.
"""

import xml.etree.ElementTree as ET
import urllib.request
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
OUTPUT = SCRIPT_DIR / "imc.lua"

IMC_XML_URL = "https://raw.githubusercontent.com/LSTS/imc/master/IMC.xml"
IMC_ADDR_URL = "https://raw.githubusercontent.com/LSTS/imc/master/IMC_Addresses.xml"


def fetch(url, dest):
    if dest.exists():
        return
    print(f"Fetching {url}", file=sys.stderr)
    urllib.request.urlretrieve(url, dest)


def lua_esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def crc16_ibm_table():
    t = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
        t.append(c)
    return t


def parse_values(elem):
    out = {}
    for v in elem.findall("value"):
        out[int(v.get("id"), 0)] = v.get("name", v.get("abbrev", ""))
    return out or None


def parse(imc_path, addr_path):
    root = ET.parse(imc_path).getroot()
    ver = root.get("version", "?")

    global_defs = {}
    for section in ("enumerations", "bitfields"):
        el = root.find(section)
        if el is None:
            continue
        for d in el.findall("def"):
            global_defs[d.get("abbrev")] = parse_values(d) or {}

    msgs = []
    for m in root.findall("message"):
        fields = []
        for f in m.findall("field"):
            vals = parse_values(f)
            if not vals:
                ref = f.get("enum-def") or f.get("bitfield-def") or ""
                if ref in global_defs:
                    vals = global_defs[ref]
            fields.append({
                "a": f.get("abbrev"),
                "n": f.get("name"),
                "t": f.get("type"),
                "v": vals,
            })
        msgs.append({
            "id": int(m.get("id")),
            "abbrev": m.get("abbrev"),
            "fields": fields,
        })

    addrs = {}
    if addr_path.exists():
        for e in ET.parse(addr_path).getroot().iter("address"):
            n, a = e.get("name"), e.get("id")
            if n and a:
                addrs[int(a, 0)] = n

    return msgs, addrs, ver


def generate(msgs, addrs, ver, out):
    w = out.write

    w(f"-- IMC Protocol Dissector for Wireshark\n")
    w(f"-- Generated from LSTS/imc IMC.xml v{ver}\n")
    w(f"-- https://github.com/LSTS/imc\n")
    w(f"--\n")
    w(f"-- Install: copy to ~/.local/lib/wireshark/plugins/\n")
    w(f"-- Requires Wireshark 4.0+ (Lua 5.4)\n\n")

    w('local imc = Proto("imc", "IMC Protocol")\n\n')

    w("-- CRC-16-IBM\n")
    tbl = crc16_ibm_table()
    w("local crc_t = {\n")
    for i in range(0, 256, 8):
        w("  " + ", ".join(f"0x{tbl[i+j]:04X}" for j in range(8)) + ",\n")
    w("}\n\n")

    w("local function crc16(tvb, off, len)\n")
    w("  local c = 0\n")
    w("  for i = 0, len - 1 do\n")
    w("    c = (c >> 8) ~ crc_t[((c ~ tvb(off + i, 1):uint()) & 0xFF) + 1]\n")
    w("  end\n")
    w("  return c\n")
    w("end\n\n")

    w("-- IMC system addresses\n")
    w("local sys_names = {\n")
    for a in sorted(addrs):
        w(f'  [0x{a:04X}] = "{lua_esc(addrs[a])}",\n')
    w("}\n\n")

    w("local function sname(a) return sys_names[a] or string.format('0x%04X', a) end\n\n")

    w("-- Message names\n")
    w("local msg_names = {\n")
    for m in msgs:
        w(f'  [{m["id"]}] = "{lua_esc(m["abbrev"])}",\n')
    w("}\n\n")

    w("-- Header fields\n")
    w("local hf = {\n")
    w('  sync = ProtoField.uint16("imc.sync", "Sync", base.HEX),\n')
    w('  mgid = ProtoField.uint16("imc.mgid", "Message ID", base.DEC),\n')
    w('  size = ProtoField.uint16("imc.size", "Payload Size", base.DEC),\n')
    w('  ts   = ProtoField.double("imc.timestamp", "Timestamp"),\n')
    w('  src  = ProtoField.uint16("imc.src", "Source", base.HEX),\n')
    w('  se   = ProtoField.uint8("imc.src_ent", "Source Entity", base.DEC),\n')
    w('  dst  = ProtoField.uint16("imc.dst", "Destination", base.HEX),\n')
    w('  de   = ProtoField.uint8("imc.dst_ent", "Dest Entity", base.DEC),\n')
    w('  crc  = ProtoField.uint16("imc.crc", "CRC-16", base.HEX),\n')
    w('  data = ProtoField.bytes("imc.payload", "Payload"),\n')
    w("}\n\n")

    w("-- Message definitions\n")
    w("local msg_defs = {\n")
    for m in msgs:
        mid = m["id"]
        ab = m["abbrev"]
        if not m["fields"]:
            w(f'  [{mid}] = {{ a="{ab}", f={{}} }},\n')
            continue
        w(f'  [{mid}] = {{ a="{ab}", f={{\n')
        for fd in m["fields"]:
            w(f'    {{ a="{lua_esc(fd["a"])}", n="{lua_esc(fd["n"])}", t="{fd["t"]}"')
            if fd["v"]:
                pairs_str = ", ".join(
                    f'[{k}]="{lua_esc(v)}"' for k, v in sorted(fd["v"].items())
                )
                w(f", v={{ {pairs_str} }}")
            w(" },\n")
        w("  } },\n")
    w("}\n\n")

    w(LUA_RUNTIME)


LUA_RUNTIME = r"""-- Type sizes (fixed-width)
local type_sizes = {
  int8_t=1, uint8_t=1, int16_t=2, uint16_t=2,
  int32_t=4, uint32_t=4, int64_t=8, uint64_t=8,
  fp32_t=4, fp64_t=8,
}

-- Create ProtoFields from message definitions
local all_fields = {}
for _, f in pairs(hf) do all_fields[#all_fields + 1] = f end

local msg_fields = {}
for id, def in pairs(msg_defs) do
  msg_fields[id] = {}
  for i, fd in ipairs(def.f) do
    local fa = "imc." .. def.a .. "." .. fd.a
    local pf
    local t = fd.t
    if     t == "fp64_t"       then pf = ProtoField.double(fa, fd.n)
    elseif t == "fp32_t"       then pf = ProtoField.float(fa, fd.n)
    elseif t == "int8_t"       then pf = ProtoField.int8(fa, fd.n)
    elseif t == "uint8_t"      then pf = fd.v and ProtoField.uint8(fa, fd.n, base.DEC, fd.v)
                                              or  ProtoField.uint8(fa, fd.n)
    elseif t == "int16_t"      then pf = ProtoField.int16(fa, fd.n)
    elseif t == "uint16_t"     then pf = fd.v and ProtoField.uint16(fa, fd.n, base.DEC, fd.v)
                                              or  ProtoField.uint16(fa, fd.n)
    elseif t == "int32_t"      then pf = ProtoField.int32(fa, fd.n)
    elseif t == "uint32_t"     then pf = fd.v and ProtoField.uint32(fa, fd.n, base.DEC, fd.v)
                                              or  ProtoField.uint32(fa, fd.n)
    elseif t == "int64_t"      then pf = ProtoField.int64(fa, fd.n)
    elseif t == "uint64_t"     then pf = ProtoField.uint64(fa, fd.n)
    elseif t == "plaintext"    then pf = ProtoField.string(fa, fd.n)
    elseif t == "rawdata"      then pf = ProtoField.bytes(fa, fd.n)
    elseif t == "message"      then pf = ProtoField.bytes(fa, fd.n)
    elseif t == "message-list" then pf = ProtoField.bytes(fa, fd.n)
    end
    if pf then
      msg_fields[id][i] = pf
      all_fields[#all_fields + 1] = pf
    end
  end
end

imc.fields = all_fields

-- Payload field dissection (recursive for inline messages)
local function dissect_fields(tvb, off, fields, tree, le, id, bound)
  for i, fd in ipairs(fields) do
    if off >= bound then break end
    local pf = msg_fields[id] and msg_fields[id][i]
    local sz = type_sizes[fd.t]
    if sz then
      if off + sz > bound then break end
      if pf then
        if le then tree:add_le(pf, tvb(off, sz))
        else tree:add(pf, tvb(off, sz)) end
      end
      off = off + sz
    elseif fd.t == "plaintext" then
      if off + 2 > bound then break end
      local n = le and tvb(off, 2):le_uint() or tvb(off, 2):uint()
      if off + 2 + n > bound then break end
      if pf then
        if n > 0 then tree:add(pf, tvb(off + 2, n))
        else tree:add(pf, tvb(off, 2)):append_text(" (empty)") end
      end
      off = off + 2 + n
    elseif fd.t == "rawdata" then
      if off + 2 > bound then break end
      local n = le and tvb(off, 2):le_uint() or tvb(off, 2):uint()
      if off + 2 + n > bound then break end
      if pf then tree:add(pf, tvb(off + 2, n)) end
      off = off + 2 + n
    elseif fd.t == "message" then
      if off + 2 > bound then break end
      local mid = le and tvb(off, 2):le_uint() or tvb(off, 2):uint()
      if mid == 0xFFFF then
        if pf then tree:add(pf, tvb(off, 2)):append_text(" (null)") end
        off = off + 2
      else
        local start = off
        off = off + 2
        local mname = msg_names[mid] or tostring(mid)
        local mdef = msg_defs[mid]
        if mdef then
          local sub = tree:add(tvb(start, 2), fd.n .. ": " .. mname)
          off = dissect_fields(tvb, off, mdef.f, sub, le, mid, bound)
          sub:set_len(off - start)
        else
          if pf then
            tree:add(pf, tvb(start, bound - start)):append_text(" (" .. mname .. ")")
          end
          off = bound
        end
      end
    elseif fd.t == "message-list" then
      if off + 2 > bound then break end
      local cnt = le and tvb(off, 2):le_uint() or tvb(off, 2):uint()
      local start = off
      off = off + 2
      local sub = tree:add(tvb(start, 2), string.format("%s (%d msgs)", fd.n, cnt))
      for j = 1, cnt do
        if off + 2 > bound then break end
        local mid = le and tvb(off, 2):le_uint() or tvb(off, 2):uint()
        local istart = off
        off = off + 2
        local mname = msg_names[mid] or tostring(mid)
        local mdef = msg_defs[mid]
        if mdef then
          local item = sub:add(tvb(istart, 2), string.format("[%d] %s", j, mname))
          off = dissect_fields(tvb, off, mdef.f, item, le, mid, bound)
          item:set_len(off - istart)
        else
          off = bound
          break
        end
      end
      sub:set_len(off - start)
    end
  end
  return off
end

-- Main dissector
function imc.dissector(tvb, pinfo, tree)
  if tvb:len() < 22 then return 0 end
  local sync = tvb(0, 2):uint()
  if sync ~= 0xFE54 and sync ~= 0x54FE then return 0 end

  local le = (sync == 0x54FE)
  local function u16(o) return le and tvb(o, 2):le_uint() or tvb(o, 2):uint() end

  local mgid = u16(2)
  local psz = u16(4)
  local total = 20 + psz + 2
  if tvb:len() < total then return 0 end

  local src = u16(14)
  local dst = u16(17)
  local name = msg_names[mgid] or string.format("msg_%d", mgid)

  pinfo.cols.protocol = "IMC"
  pinfo.cols.info = string.format("%s  %s -> %s", name, sname(src), sname(dst))

  local st = tree:add(imc, tvb(0, total), "IMC: " .. name)

  -- Header
  local ht = st:add(tvb(0, 20), "Header")
  local function ha(f, o, s)
    if le then return ht:add_le(f, tvb(o, s))
    else return ht:add(f, tvb(o, s)) end
  end
  ha(hf.sync, 0, 2)
  ha(hf.mgid, 2, 2):append_text(" (" .. name .. ")")
  ha(hf.size, 4, 2)
  local tsi = ha(hf.ts, 6, 8)
  local tsv = le and tvb(6, 8):le_float() or tvb(6, 8):float()
  local ok, ds = pcall(os.date, "!%Y-%m-%d %H:%M:%S", math.floor(tsv))
  if ok then tsi:append_text(" (" .. ds .. ")") end
  ha(hf.src, 14, 2):append_text(" (" .. sname(src) .. ")")
  ht:add(hf.se, tvb(16, 1))
  ha(hf.dst, 17, 2):append_text(" (" .. sname(dst) .. ")")
  ht:add(hf.de, tvb(19, 1))

  -- Payload
  if psz > 0 then
    local def = msg_defs[mgid]
    if def and #def.f > 0 then
      local pt = st:add(tvb(20, psz), "Payload: " .. name)
      dissect_fields(tvb, 20, def.f, pt, le, mgid, 20 + psz)
    else
      st:add(hf.data, tvb(20, psz))
    end
  end

  -- CRC
  local co = 20 + psz
  local ci
  if le then ci = st:add_le(hf.crc, tvb(co, 2))
  else ci = st:add(hf.crc, tvb(co, 2)) end
  local exp = crc16(tvb, 0, co)
  local act = le and tvb(co, 2):le_uint() or tvb(co, 2):uint()
  if act == exp then ci:append_text(" [valid]")
  else ci:append_text(string.format(" [BAD, want 0x%04X]", exp)) end

  return total
end

-- Heuristic dissector (decodes IMC on any UDP port)
local function heur(tvb, pinfo, tree)
  if tvb:len() < 22 then return false end
  local s = tvb(0, 2):uint()
  if s ~= 0xFE54 and s ~= 0x54FE then return false end
  imc.dissector(tvb, pinfo, tree)
  return true
end

-- Register on known IMC ports + heuristic
local ut = DissectorTable.get("udp.port")
for _, p in ipairs({6002, 30100, 30101, 30102, 30103, 30104}) do
  ut:add(p, imc)
end
imc:register_heuristic("udp", heur)
"""


def main():
    imc_xml = SCRIPT_DIR / "IMC.xml"
    addr_xml = SCRIPT_DIR / "IMC_Addresses.xml"

    fetch(IMC_XML_URL, imc_xml)
    fetch(IMC_ADDR_URL, addr_xml)

    msgs, addrs, ver = parse(imc_xml, addr_xml)
    print(f"Parsed {len(msgs)} messages, {len(addrs)} addresses, IMC v{ver}",
          file=sys.stderr)

    with open(OUTPUT, "w") as f:
        generate(msgs, addrs, ver, f)

    print(f"Generated {OUTPUT}", file=sys.stderr)
    print(f"Install: cp {OUTPUT} ~/.local/lib/wireshark/plugins/", file=sys.stderr)


if __name__ == "__main__":
    main()
