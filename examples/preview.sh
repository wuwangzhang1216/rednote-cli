#!/bin/sh
# Offline smoke test. Never starts Chrome or uploads a file.
set -eu
folder=$(mktemp -d)
trap 'rm -rf "$folder"' EXIT
ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=size=360x640:rate=24:duration=3' \
  -an -c:v mpeg4 "$folder/demo.mp4"
ffmpeg -nostdin -v error -ss 1 -i "$folder/demo.mp4" -frames:v 1 "$folder/demo_cover.jpg"
cat > "$folder/当日文案.md" <<'NOTE'
# 三秒看懂视频测试图

观察色块的边缘，看看压缩怎样影响细节。

#视频制作 #剪辑
NOTE
rednote publish --bundle "$folder"
