#!/usr/bin/env bash
# Silent preflight. One line per check: OK|MISSING <name>. Never edits anything. Claude turns this into plain words.
chk(){ if command -v "$1" >/dev/null 2>&1; then echo "OK $1"; else echo "MISSING $1"; fi; }
chk ffmpeg; chk ffprobe; chk python3
python3 -c "import numpy" 2>/dev/null && echo "OK numpy" || echo "MISSING numpy"
python3 -c "import cv2" 2>/dev/null && echo "OK opencv" || echo "MISSING opencv"
free_mb=$(df -Pm . 2>/dev/null | awk 'NR==2{print $4}'); echo "DISK_FREE_MB ${free_mb:-unknown}"
if curl -s -m 8 -o /dev/null -w "%{http_code}" https://www.google.com 2>/dev/null | grep -qE '^(2|3)'; then echo "OK internet"; else echo "MISSING internet"; fi
