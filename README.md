# Claude × CapCut — skill dựng video thành dự án CapCut

Skill cho **Claude Code**: Claude ráp clip, giọng đọc, nhạc, phụ đề thành **1 dự án CapCut thật** (mở ra là chỉnh tiếp được), thay vì render ra file video cứng.

Giống cách nhiều người đang làm với `make_draft.py`: Claude viết/chạy script Python → script ghi thẳng nháp vào thư mục dự án của CapCut → mở CapCut là thấy.

![Dự án do Claude dựng, mở trong CapCut](docs/capcut.jpg)

## Dự án tạo ra có gì
- Video dọc 1080×1920 (hoặc ngang với `--ngang`), độ dài theo giọng đọc
- Clip nối nhau, mỗi cảnh **zoom keyframe** vào/ra, **chuyển cảnh**, nền mờ khi lệch khung
- **Phụ đề tự động** từ giọng đọc (whisper.cpp), cụm ngắn, chữ vàng viền đen, hiệu ứng bật lên
- **Tiêu đề** cố định, **nhạc nền** tự lặp + nhỏ dần cuối, **tăng tốc** cả video (vd 1.15)
- Chạy lại cùng tên = ghi đè → vòng "sửa → chạy lại → xem" rất nhanh

## Cài đặt (macOS)
```bash
brew install ffmpeg whisper-cpp          # ffmpeg bắt buộc; whisper-cpp để tự làm phụ đề
mkdir -p ~/whisper-models && curl -L -o ~/whisper-models/ggml-small.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin
git clone https://github.com/hungphamwp/claude-capcut-skill.git
cd claude-capcut-skill && bash install.sh
```
`install.sh` chép skill vào `~/.claude/skills/dung-video-capcut`, tạo môi trường Python với [`pycapcut`](https://github.com/GuanYixuan/pyCapCut) và lệnh `make-capcut`.

Windows: cài Python 3.10+, `pip install pycapcut`, ffmpeg; gọi `python scripts/make_draft.py ...` (thư mục nháp tự lấy theo `%LOCALAPPDATA%`).

## Dùng
Trong Claude Code chỉ cần nói:
> Dựng CapCut từ clip trong thư mục ~/clip, giọng ~/giong.mp3, tiêu đề "3 mẹo chạy ads", tăng tốc 1.15

Hoặc chạy tay:
```bash
make-capcut --ten "1211 Meo chay ads - v1" --clips ~/clip \
  --giong ~/giong.mp3 --nhac ~/nhac.mp3 --tieu-de "3 mẹo chạy ads" --toc-do 1.15
```
Mở CapCut → mục **Projects** → dự án vừa tạo → chỉnh thêm → **Export**.

Xem đủ tuỳ chọn: `make-capcut --help` hoặc [SKILL.md](SKILL.md).

## Lưu ý
- Đã thử với **CapCut 9.9 trên macOS**. CapCut đổi định dạng nháp thì có thể phải cập nhật `pycapcut`.
- Whisper có thể sai chính tả; Claude sẽ đọc lại file `phude.srt`, sửa rồi dựng lại với `--srt`.
- Đóng CapCut trước khi ghi đè dự án đang mở.

## Giấy phép
MIT. Dùng thư viện [pyCapCut](https://github.com/GuanYixuan/pyCapCut).

---
Làm bởi **Hưng Phạm · HPB Media** — khoá *Học Claude 1 kèm 1*.
