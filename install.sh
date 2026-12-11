#!/usr/bin/env bash
# Cài skill vào Claude Code: ~/.claude/skills/dung-video-capcut + lệnh make-capcut
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
DEST="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/dung-video-capcut"
mkdir -p "$(dirname "$DEST")"
if [ "$DIR" != "$DEST" ]; then rm -rf "$DEST"; cp -R "$DIR" "$DEST"; fi
cd "$DEST"
PY=$(command -v python3.12 || command -v python3.11 || command -v python3)
"$PY" -m venv .venv
.venv/bin/pip install -q -r requirements.txt
mkdir -p "$HOME/.local/bin"
cat > "$HOME/.local/bin/make-capcut" <<EOS
#!/usr/bin/env bash
exec "$DEST/.venv/bin/python" "$DEST/scripts/make_draft.py" "\$@"
EOS
chmod +x "$HOME/.local/bin/make-capcut"
echo "✔ Đã cài skill vào $DEST"
echo "✔ Lệnh: make-capcut --help   (nhớ có ~/.local/bin trong PATH)"
command -v ffprobe >/dev/null || echo "⚠ Chưa có ffmpeg: brew install ffmpeg"
command -v whisper-cli >/dev/null || echo "ℹ Muốn tự làm phụ đề từ giọng: brew install whisper-cpp + tải model ggml-small.bin vào ~/whisper-models/"
