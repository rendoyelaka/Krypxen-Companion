#!/usr/bin/env python3
"""
build_stub.py — Builds a minimal resources.arsc binary directly in Python.
Preserves the EXACT resource IDs from the original so DEX bytecode references
remain valid. Only manifest-referenced resources have real values; all other
entries are empty/default placeholders.

No apktool rebuild — no dependency chains, no ID renumbering.
"""

import struct
import os
import re


# Android resources.arsc binary format constants
RES_TABLE_TYPE           = 0x0002
RES_STRING_POOL_TYPE     = 0x0001
RES_TABLE_PACKAGE_TYPE   = 0x0200
RES_TABLE_TYPE_SPEC_TYPE = 0x0202
RES_TABLE_TYPE_TYPE      = 0x0201

# Resource value types
TYPE_NULL        = 0x00
TYPE_REFERENCE   = 0x01
TYPE_STRING      = 0x03
TYPE_INT_DEC     = 0x10
TYPE_INT_BOOLEAN = 0x12


def _u16(val):
    return struct.pack('<H', val)

def _u32(val):
    return struct.pack('<I', val)


def _encode_string_utf16(s):
    """Encode a single UTF-16 string pool entry (length-prefixed + null terminated)."""
    encoded = s.encode('utf-16-le')
    char_count = len(s)
    if char_count > 0x7FFF:
        # Two u16 for length (high bit set on first)
        result = struct.pack('<HH', (char_count >> 16) | 0x8000, char_count & 0xFFFF)
    else:
        result = struct.pack('<H', char_count)
    result += encoded + b'\x00\x00'
    return result


def _build_string_pool(strings):
    """Build a complete ResStringPool chunk (UTF-16)."""
    encoded = [_encode_string_utf16(s) for s in strings]

    string_count = len(strings)
    header_size = 28
    offsets_size = string_count * 4
    strings_start = header_size + offsets_size

    # Calculate offsets
    offsets = []
    pos = 0
    for e in encoded:
        offsets.append(pos)
        pos += len(e)

    strings_data = b''.join(encoded)
    chunk_size = strings_start + len(strings_data)
    # Pad to 4 bytes
    pad = (4 - chunk_size % 4) % 4
    chunk_size += pad

    buf = struct.pack('<HHIIIIII',
        RES_STRING_POOL_TYPE, header_size, chunk_size,
        string_count, 0, 0,  # stringCount, styleCount, flags(0=UTF-16)
        strings_start, 0     # stringsStart, stylesStart
    )
    for o in offsets:
        buf += _u32(o)
    buf += strings_data
    buf += b'\x00' * pad
    return buf


def build_stub_resources(decoded_dir, output_path):
    """Build a minimal resources.arsc preserving original resource IDs."""

    public_xml = os.path.join(decoded_dir, "res", "values", "public.xml")
    if not os.path.exists(public_xml):
        raise FileNotFoundError(f"public.xml not found: {public_xml}")

    with open(public_xml, 'r', encoding='utf-8') as f:
        pub = f.read()

    # Parse all entries
    all_entries = []
    for m in re.finditer(r'<public type="(\w+)" name="([^"]+)" id="(0x[0-9a-f]+)"', pub):
        all_entries.append((m.group(1), m.group(2), int(m.group(3), 16)))

    # Group by type, ordered
    types_ordered = []
    types_map = {}
    for typ, name, rid in all_entries:
        if typ not in types_map:
            types_map[typ] = []
            types_ordered.append(typ)
        types_map[typ].append((name, rid))

    # Type IDs from resource IDs
    type_ids = {}
    for typ in types_ordered:
        type_ids[typ] = (types_map[typ][0][1] >> 16) & 0xFF

    # Manifest-referenced resources (need real values)
    manifest_res = {
        ('drawable', 'app_icon'),
        ('drawable', 'after_installation_icon'),
        ('string', 'app_name'),
        ('string', 'accessibility_service_description'),
        ('xml', 'accessibility_config'),
        ('xml', 'backup_rules'),
        ('xml', 'data_extraction_rules'),
        ('bool', 'enable_system_alarm_service_default'),
        ('bool', 'enable_system_foreground_service_default'),
        ('bool', 'enable_system_job_service_default'),
        ('integer', 'google_play_services_version'),
    }

    # Read actual values from decoded XML
    str_vals = {}
    sx = os.path.join(decoded_dir, "res", "values", "strings.xml")
    if os.path.exists(sx):
        with open(sx, 'r', encoding='utf-8') as f:
            c = f.read()
        for m in re.finditer(r'<string name="([^"]+)">(.*?)</string>', c, re.DOTALL):
            str_vals[m.group(1)] = m.group(2)

    int_vals = {}
    ix = os.path.join(decoded_dir, "res", "values", "integers.xml")
    if os.path.exists(ix):
        with open(ix, 'r', encoding='utf-8') as f:
            c = f.read()
        for m in re.finditer(r'<integer name="([^"]+)">\s*(\d+)\s*</integer>', c):
            int_vals[m.group(1)] = int(m.group(2))

    bool_vals = {}
    bx = os.path.join(decoded_dir, "res", "values", "bools.xml")
    if os.path.exists(bx):
        with open(bx, 'r', encoding='utf-8') as f:
            c = f.read()
        for m in re.finditer(r'<bool name="([^"]+)">\s*(true|false)\s*</bool>', c):
            bool_vals[m.group(1)] = m.group(2) == 'true'

    # Build global string pool
    sp_list = []
    sp_idx = {}

    def add_str(s):
        if s not in sp_idx:
            sp_idx[s] = len(sp_list)
            sp_list.append(s)
        return sp_idx[s]

    # Add all strings we'll reference as values
    for typ, name in manifest_res:
        if typ == 'string' and name in str_vals:
            add_str(str_vals[name])
        elif typ == 'drawable':
            add_str(f'res/drawable/{name}.png')
        elif typ == 'xml':
            add_str(f'res/xml/{name}.xml')

    # Build key string pool (resource names)
    key_list = []
    key_idx = {}
    for typ in types_ordered:
        for name, rid in types_map[typ]:
            k = f"{typ}:{name}"
            if k not in key_idx:
                key_idx[k] = len(key_list)
                key_list.append(name)

    # Build type string pool
    type_str_list = list(types_ordered)

    # Build TypeSpec + Type chunks
    type_chunks = b''

    for typ in types_ordered:
        entries = types_map[typ]
        tid = type_ids[typ]

        min_eid = min(rid & 0xFFFF for _, rid in entries)
        max_eid = max(rid & 0xFFFF for _, rid in entries)
        total = max_eid - min_eid + 1

        # Build entry ID set for quick lookup
        eid_map = {}
        for name, rid in entries:
            eid_map[rid & 0xFFFF] = name

        # TypeSpec chunk (16-byte header + total*4 flags)
        ts_hdr_sz = 16
        ts_sz = ts_hdr_sz + total * 4
        typespec = struct.pack('<HHIBBHI',
            RES_TABLE_TYPE_SPEC_TYPE, ts_hdr_sz, ts_sz,
            tid, 0, 0, total
        )
        typespec += b'\x00\x00\x00\x00' * total  # flags = 0
        type_chunks += typespec

        # Type chunk
        entry_data = b''
        entry_offsets = []

        for i in range(total):
            eid = min_eid + i
            name = eid_map.get(eid)

            if name is None:
                entry_offsets.append(0xFFFFFFFF)
                continue

            entry_offsets.append(len(entry_data))
            ki = key_idx.get(f"{typ}:{name}", 0)
            is_mf = (typ, name) in manifest_res

            if is_mf:
                if typ == 'string' and name in str_vals:
                    si = add_str(str_vals[name])
                    val = struct.pack('<HBBi', 8, 0, TYPE_STRING, si)
                elif typ == 'bool' and name in bool_vals:
                    v = 0xFFFFFFFF if bool_vals[name] else 0
                    val = struct.pack('<HBBI', 8, 0, TYPE_INT_BOOLEAN, v)
                elif typ == 'integer' and name in int_vals:
                    val = struct.pack('<HBBI', 8, 0, TYPE_INT_DEC, int_vals[name])
                elif typ == 'drawable':
                    si = add_str(f'res/drawable/{name}.png')
                    val = struct.pack('<HBBi', 8, 0, TYPE_STRING, si)
                elif typ == 'xml':
                    si = add_str(f'res/xml/{name}.xml')
                    val = struct.pack('<HBBi', 8, 0, TYPE_STRING, si)
                else:
                    val = struct.pack('<HBBI', 8, 0, TYPE_NULL, 0)
            else:
                val = struct.pack('<HBBI', 8, 0, TYPE_NULL, 0)

            # Entry: u16 size(8), u16 flags(0), u32 key_index + value(8)
            entry_data += struct.pack('<HHI', 8, 0, ki) + val

        # Config: 28 bytes minimal default
        config_size = 28
        t_hdr_sz = 20 + config_size  # 48
        offsets_sz = total * 4
        entries_start = t_hdr_sz + offsets_sz
        t_sz = entries_start + len(entry_data)

        type_hdr = struct.pack('<HHIBBHI',
            RES_TABLE_TYPE_TYPE, t_hdr_sz, t_sz,
            tid, 0, 0, total
        )
        type_hdr += _u32(entries_start)
        type_hdr += struct.pack('<I', config_size) + b'\x00' * (config_size - 4)

        for o in entry_offsets:
            type_hdr += _u32(o)
        type_hdr += entry_data

        type_chunks += type_hdr

    # Rebuild global string pool (may have grown)
    global_sp = _build_string_pool(sp_list)
    type_sp = _build_string_pool(type_str_list)
    key_sp = _build_string_pool(key_list)

    # Package chunk
    pkg_name = "com.skyforge.cloudsync"
    pkg_hdr_sz = 284
    pkg_name_enc = pkg_name.encode('utf-16-le')
    pkg_name_pad = pkg_name_enc + b'\x00' * (256 - len(pkg_name_enc))

    type_sp_off = pkg_hdr_sz
    key_sp_off = type_sp_off + len(type_sp)

    pkg_body = type_sp + key_sp + type_chunks
    pkg_sz = pkg_hdr_sz + len(pkg_body)

    pkg = struct.pack('<HHII', RES_TABLE_PACKAGE_TYPE, pkg_hdr_sz, pkg_sz, 0x7F)
    pkg += pkg_name_pad
    pkg += _u32(type_sp_off)
    pkg += _u32(len(type_str_list))
    pkg += _u32(key_sp_off)
    pkg += _u32(len(key_list))
    pkg += pkg_body

    # Table
    tbl_hdr_sz = 12
    tbl_body = global_sp + pkg
    tbl_sz = tbl_hdr_sz + len(tbl_body)

    table = struct.pack('<HHII', RES_TABLE_TYPE, tbl_hdr_sz, tbl_sz, 1)
    table += tbl_body

    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
    with open(output_path, 'wb') as f:
        f.write(table)

    print(f"Stub resources.arsc: {len(table)} bytes")
    print(f"  Types: {len(types_ordered)}, Entries: {sum(len(types_map[t]) for t in types_ordered)}")
    print(f"  Manifest resources with real values: {len(manifest_res)}")

    return output_path


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <decoded_dir> <output_path>")
        sys.exit(1)
    build_stub_resources(sys.argv[1], sys.argv[2])
