#!/bin/sh
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for python in "${NIGHTWIRE_PYTHON:-python3}" /usr/bin/python3 /usr/local/bin/python3 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9; do
    if command -v "$python" >/dev/null 2>&1 && "$python" -c 'from PyQt5 import QtWidgets' >/dev/null 2>&1; then
        exec "$python" "$base/gui/control_center.py" "$@"
    fi
done
echo "NIGHTWIRE Control Center requires Python 3 and PyQt5 (Qt Widgets)." >&2
echo "Debian: sudo apt install python3-pyqt5" >&2
echo "FreeBSD: pkg search -x 'py[0-9]+-qt5-pyqt' and install the matching Python package." >&2
exit 1
