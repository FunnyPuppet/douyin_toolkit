import struct


def _decode_varint(data: bytes, offset: int):
    value = 0
    shift = 0
    while True:
        if offset >= len(data):
            raise ValueError("unexpected end of varint")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            break
        shift += 7
        if shift > 63:
            raise ValueError("varint too long")
    return value, offset


def _decode_field(data: bytes, offset: int):
    if offset >= len(data):
        return None, None, offset
    tag, offset = _decode_varint(data, offset)
    field_num = tag >> 3
    wire_type = tag & 0x07
    if wire_type == 0:
        value, offset = _decode_varint(data, offset)
        return field_num, ("varint", value), offset
    elif wire_type == 1:
        if offset + 8 > len(data):
            raise ValueError("truncated fixed64")
        value = struct.unpack("<Q", data[offset:offset + 8])[0]
        return field_num, ("fixed64", value), offset + 8
    elif wire_type == 2:
        length, offset = _decode_varint(data, offset)
        if offset + length > len(data):
            raise ValueError("truncated bytes")
        value = data[offset:offset + length]
        return field_num, ("bytes", value), offset + length
    elif wire_type == 5:
        if offset + 4 > len(data):
            raise ValueError("truncated fixed32")
        value = struct.unpack("<I", data[offset:offset + 4])[0]
        return field_num, ("fixed32", value), offset + 4
    else:
        raise ValueError(f"unknown wire type {wire_type}")


def iter_fields(data: bytes):
    offset = 0
    while offset < len(data):
        field_num, value, offset = _decode_field(data, offset)
        if field_num is None:
            break
        yield field_num, value


def parse_response(data: bytes) -> dict:
    result = {
        "cursor": "",
        "fetch_interval": 0,
        "now": 0,
        "heartbeat_duration": 0,
        "need_ack": False,
        "push_server": "",
        "push_server_v2": "",
        "messages": [],
    }
    for fn, (typ, val) in iter_fields(data):
        if fn == 1 and typ == "bytes":
            msg = _parse_message(val)
            if msg:
                result["messages"].append(msg)
        elif fn == 2 and typ == "bytes":
            result["cursor"] = val.decode("utf-8", errors="replace")
        elif fn == 3 and typ == "varint":
            result["fetch_interval"] = val
        elif fn == 4 and typ == "varint":
            result["now"] = val
        elif fn == 8 and typ == "varint":
            result["heartbeat_duration"] = val
        elif fn == 9 and typ == "varint":
            result["need_ack"] = bool(val)
        elif fn == 10 and typ == "bytes":
            result["push_server"] = val.decode("utf-8", errors="replace")
        elif fn == 14 and typ == "bytes":
            result["push_server_v2"] = val.decode("utf-8", errors="replace")
    return result


def _parse_message(data: bytes) -> dict:
    msg = {"method": "", "payload": b"", "msg_id": 0, "msg_type": 0}
    for fn, (typ, val) in iter_fields(data):
        if fn == 1 and typ == "bytes":
            msg["method"] = val.decode("utf-8", errors="replace")
        elif fn == 2 and typ == "bytes":
            msg["payload"] = val
        elif fn == 3 and typ == "varint":
            msg["msg_id"] = val
        elif fn == 4 and typ == "varint":
            msg["msg_type"] = val
    return msg


def parse_chat_message(payload: bytes, fallback_time: int = 0) -> dict:
    chat = {"user_id": 0, "nickname": "", "content": "", "event_time": fallback_time}
    for fn, (typ, val) in iter_fields(payload):
        if fn == 2 and typ == "bytes":
            user_data = val
            for ufn, (utyp, uval) in iter_fields(user_data):
                if ufn == 3 and utyp == "bytes":
                    chat["nickname"] = uval.decode("utf-8", errors="replace")
                elif ufn == 1 and utyp == "varint":
                    chat["user_id"] = uval >> 1
        elif fn == 3 and typ == "bytes":
            chat["content"] = val.decode("utf-8", errors="replace")
        elif fn == 15:
            if typ == "varint":
                chat["event_time"] = val
            elif typ == "fixed64":
                chat["event_time"] = val
    return chat