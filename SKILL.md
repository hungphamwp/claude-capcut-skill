---
name: dung-video-capcut
description: Claude tự dựng dự án CapCut bằng script Python ghi thẳng nháp CapCut (pycapcut) — đưa thư mục clip/ảnh + giọng đọc + nhạc, ra dự án có tên dễ đọc, phụ đề tự nhận giọng (whisper), zoom keyframe, chuyển cảnh, tăng tốc, tiêu đề; người dùng mở CapCut chỉnh thêm rồi Export. Dùng khi người dùng nói "dựng CapCut", "làm dự án CapCut", "đưa vào CapCut", "Claude dựng video trong CapCut", "liên kết Claude với CapCut", hoặc gửi clip muốn ráp thành video dọc có phụ đề để sửa tiếp trong CapCut.
---

# Dựng video thành dự án CapCut

Cách làm: Claude chạy script Python, script ghi thẳng 1 dự án vào thư mục nháp của CapCut. Mở CapCut là thấy dự án ở mục **Projects**. Chưa ưng thì sửa lệnh/script, chạy lại (ghi đè) hoặc đổi tên v2, v3.

## Lệnh
```
make-capcut --ten "Ten du an - v1" --clips <thư mục hoặc file...> \
  [--giong giong.mp3] [--nhac nhac.mp3 --am-luong-nhac 0.15] \
  [--srt phude.srt | --khong-phu-de] [--so-chu 24] \
  [--tieu-de "Dòng tiêu đề"] [--toc-do 1.15] [--dai-moi-canh 3] \
  [--zoom 0.12] [--chuyen-canh hoa-tan|trai|phai|len|xuong|mo|chop-trang|tat] \
  [--hieu-ung <tên hiệu ứng CapCut>] [--ngang] [--mau-chu #FFD43B]
```
Chưa có lệnh `make-capcut` thì chạy `bash install.sh` trong thư mục skill này (hoặc gọi thẳng `.venv/bin/python scripts/make_draft.py`).

Ra dự án gồm: dòng video (clip lặp đủ độ dài giọng, zoom vào/ra xen kẽ, chuyển cảnh, nền mờ khi lệch khung), dòng phụ đề (cụm ngắn, vàng viền đen, hiệu ứng bật lên), tiêu đề cố định, dòng giọng, dòng nhạc nền (tự lặp, nhỏ dần cuối), dòng hiệu ứng (tuỳ chọn).

## Quy trình cho Claude
1. Hỏi/nhận: thư mục clip, file giọng (nếu có), nhạc, tiêu đề, khung dọc/ngang, tốc độ.
2. Đóng CapCut nếu đang mở dự án cùng tên (`pkill -x CapCut` trên Mac).
3. Chạy `make-capcut ...`. Có giọng mà không có `--srt` → tự nhận giọng bằng `whisper-cli`.
4. Whisper hay sai chính tả tiếng Việt: đọc file `phude.srt` trong thư mục media của dự án (đường dẫn in ra cuối lệnh, mặc định `~/Movies/CapCut/claude-media/<tên>/`), sửa chữ sai, chạy lại với `--srt <file đã sửa>`.
5. Báo tên dự án để người dùng mở CapCut xem → Export. Có công cụ chụp màn hình thì tự mở CapCut kiểm trước.
6. Muốn kiểu riêng (karaoke từng chữ, sticker, nhiều dòng video, bộ lọc…) → sửa thẳng `scripts/make_draft.py` bằng API `pycapcut` (tên hiệu ứng là enum tiếng Trung: `TransitionType`, `VideoSceneEffectType`, `TextIntro`, `TextOutro`, `FilterType`…).

## Biến môi trường
- `CAPCUT_DRAFT_FOLDER`: thư mục nháp CapCut (mặc định Mac `~/Movies/CapCut/User Data/Projects/com.lveditor.draft`, Windows `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft`).
- `CAPCUT_MEDIA_FOLDER`: nơi chép file gốc cho dự án.
- `WHISPER_MODEL` (mặc định `~/whisper-models/ggml-small.bin`), `WHISPER_LANG` (mặc định `vi`).

## Bẫy đã gặp
- CapCut **Mac** đọc `draft_info.json`, không đọc `draft_content.json` (tên bản Windows), và cần `draft_meta_info.json` có `draft_fold_path / draft_root_path / draft_name`. Script đã tự ghi đủ; thiếu thì bấm vào dự án không mở.
- Thiếu `ffprobe` (ffmpeg) thì không đo được độ dài clip.
- Phụ đề chữ to + khung hẹp làm CapCut ngắt giữa chữ → giữ cỡ 9, rộng 0.92, ≤ 24 ký tự mỗi cụm.
- File gốc được chép vào thư mục media; xoá thư mục đó thì dự án mất clip.
