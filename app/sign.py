import ctypes
import os

_lib_path = os.path.join(os.path.dirname(__file__), "libsign_x64.dll")
_lib = None

if os.path.exists(_lib_path):
    try:
        _lib = ctypes.CDLL(_lib_path)
        _lib.get_a_bogus_c.argtypes = [
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
        ]
        _lib.get_a_bogus_c.restype = ctypes.c_char_p
    except Exception as e:
        _lib = None
        print(f"[警告] 加载 libsign_x64.dll 失败: {e}")


def get_a_bogus(
    param: str,
    ua: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36",
    env: str = "1227|1352|2560|1473|2560|1600|2560|1600|Windows x86_64",
) -> str:
    if _lib is None:
        return ""
    result = _lib.get_a_bogus_c(param.encode(), ua.encode(), env.encode())
    return result.decode()