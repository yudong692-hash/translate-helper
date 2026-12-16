from __future__ import annotations

import sys
import traceback
from pathlib import Path


def _prepare_path() -> None:
    root = Path(__file__).resolve().parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))


def main() -> int:
    _prepare_path()
    try:
        from app.controller import App

        App().run()
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception:
        # Last-resort console visibility for first-run failures.
        traceback.print_exc()
        try:
            input("\n启动失败。按回车退出…")
        except EOFError:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
