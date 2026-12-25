#!/bin/bash
cd "$(dirname "$0")/../src" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3 >/dev/null; then
    echo "请安装 Python 3.9 或更新版本"
    exit 1
fi
case "$(basename "$0")" in
    1*) python3 prepare.py --gui ;;
    2*) python3 cut.py --gui ;;
esac
