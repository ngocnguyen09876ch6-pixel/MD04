import sys

from .cli import main

try:
    raise SystemExit(main())
except (OSError, ValueError, KeyError, PermissionError, RuntimeError) as e:
    # Lỗi nghiệp vụ / cấu hình: in gọn cho người dùng; đặt FINRECON_DEBUG=1 để xem traceback.
    import os
    if os.environ.get("FINRECON_DEBUG"):
        raise
    print(f"LỖI [{type(e).__name__}]: {e}", file=sys.stderr)
    raise SystemExit(2)
