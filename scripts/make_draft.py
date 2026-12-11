#!/usr/bin/env python3
"""make_draft.py — Claude dựng dự án CapCut (cách "script Python ghi thẳng nháp CapCut").

Ví dụ:
  python make_draft.py --ten "1211 Video thu" --clips ~/clip/ --giong giong.mp3 --nhac nhac.mp3 --toc-do 1.15
  python make_draft.py --ten "Gioi thieu" --clips a.mp4 b.mp4 anh.jpg --srt phude.srt --tieu-de "3 mẹo chạy ads"

Ra 1 dự án trong CapCut (mục Projects), gồm:
  - dòng video: các clip nối nhau, mỗi đoạn có zoom keyframe (vào/ra xen kẽ), chuyển cảnh, nền mờ khi lệch khung
  - dòng hiệu ứng (tuỳ chọn --hieu-ung)
  - dòng phụ đề: tự nhận giọng (whisper) hoặc lấy file .srt, chữ ngắn từng cụm có hiệu ứng vào
  - dòng giọng đọc + dòng nhạc nền (nhỏ, tự lặp, mờ dần cuối)
  - tiêu đề trên đầu (tuỳ chọn)
Chạy lại cùng --ten là ghi đè bản cũ (sửa → chạy lại → mở CapCut xem).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, unicodedata
from pathlib import Path

import pycapcut as cc
from pycapcut import (ClipSettings, KeyframeProperty as KP, TextBorder, TextStyle, Timerange,
                      TrackType, TransitionType, TextIntro, TextOutro, VideoSceneEffectType)

SEC = 1_000_000
HOME = Path.home()
IS_WIN = sys.platform.startswith("win")
# Thư mục dự án CapCut (đổi bằng biến môi trường CAPCUT_DRAFT_FOLDER nếu máy bạn khác)
_mac_draft = HOME / "Movies/CapCut/User Data/Projects/com.lveditor.draft"
_win_draft = Path(os.environ.get("LOCALAPPDATA", "")) / "CapCut/User Data/Projects/com.lveditor.draft"
DRAFT_DIR = Path(os.environ.get("CAPCUT_DRAFT_FOLDER") or (_win_draft if IS_WIN else _mac_draft))
# Nơi chép file gốc cho từng dự án (CapCut đọc thẳng từ đây, đừng xoá)
MEDIA_DIR = Path(os.environ.get("CAPCUT_MEDIA_FOLDER") or
                 (DRAFT_DIR.parent / "claude-media" if IS_WIN else HOME / "Movies/CapCut/claude-media"))
# Model whisper.cpp để tự làm phụ đề (tải: https://huggingface.co/ggerganov/whisper.cpp)
WHISPER_MODEL = Path(os.environ.get("WHISPER_MODEL") or (HOME / "whisper-models/ggml-small.bin"))
WHISPER_LANG = os.environ.get("WHISPER_LANG", "vi")
for _b in ("/opt/homebrew/bin", "/usr/local/bin", str(HOME / "homebrew/bin")):
    if os.path.isdir(_b):
        os.environ["PATH"] = _b + os.pathsep + os.environ.get("PATH", "")

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac"}

CHUYEN_CANH = {  # tên dễ đọc → hiệu ứng CapCut
    "hoa-tan": "叠化", "trai": "向左", "phai": "向右", "len": "向上", "xuong": "向下",
    "mo": "模糊" , "chop-trang": "White_Flash",
}


def khong_dau(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9 _.-]+", "", s).strip()


def thoi_luong(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True).stdout
    return float(out.strip() or 0)


def lay_enum(E, ten):
    if ten in E.__members__:
        return E[ten]
    raise SystemExit(f"Không có '{ten}' trong {E.__name__}")


# ---------- phụ đề ----------
def doc_srt(path: Path):
    """→ list (bắt đầu giây, kết thúc giây, chữ)"""
    txt = path.read_text(encoding="utf-8-sig")
    out = []
    for khoi in re.split(r"\n\s*\n", txt.strip()):
        dong = khoi.strip().splitlines()
        m = next((re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", d) for d in dong if "-->" in d), None)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        chu = " ".join(d for d in dong if "-->" not in d and not d.strip().isdigit()).strip()
        if chu:
            out.append((a, b, chu))
    return out


def tu_nhan_giong(giong: Path, tmp: Path, so_chu: int) -> Path:
    wav = tmp / "giong16k.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(giong), "-ar", "16000", "-ac", "1", str(wav)], check=True)
    ra = tmp / "phude"
    subprocess.run(["whisper-cli", "-m", str(WHISPER_MODEL), "-l", WHISPER_LANG, "-f", str(wav), "-osrt", "-of", str(ra),
                    "-ml", str(so_chu), "-sow", "-np"], check=True, capture_output=True)
    return ra.with_suffix(".srt")


def gop_cum(cau, so_chu):
    """whisper -ml đôi khi cắt quá vụn → gộp cụm ngắn cho dễ đọc"""
    out = []
    for a, b, chu in cau:
        if out and len(out[-1][2]) + len(chu) + 1 <= so_chu and a - out[-1][1] < 0.3:
            out[-1] = (out[-1][0], b, out[-1][2] + " " + chu)
        else:
            out.append((a, b, chu))
    return out


# ---------- chính ----------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ten", required=True, help="tên dự án hiện trong CapCut")
    ap.add_argument("--clips", nargs="+", required=True, help="file clip/ảnh hoặc thư mục chứa chúng")
    ap.add_argument("--giong", help="file giọng đọc (mp3/wav) — độ dài video theo giọng")
    ap.add_argument("--nhac", help="nhạc nền")
    ap.add_argument("--am-luong-nhac", type=float, default=0.15)
    ap.add_argument("--srt", help="file phụ đề có sẵn; không có mà có --giong thì tự nhận giọng")
    ap.add_argument("--khong-phu-de", action="store_true")
    ap.add_argument("--so-chu", type=int, default=24, help="số ký tự tối đa mỗi cụm phụ đề")
    ap.add_argument("--tieu-de", help="dòng tiêu đề cố định phía trên")
    ap.add_argument("--toc-do", type=float, default=1.0, help="tăng tốc cả video (vd 1.15)")
    ap.add_argument("--dai-moi-canh", type=float, default=3.0, help="giây mỗi cảnh trên timeline")
    ap.add_argument("--zoom", type=float, default=0.12, help="mức zoom keyframe mỗi cảnh, 0 = tắt")
    ap.add_argument("--chuyen-canh", default="hoa-tan", help=f"{'/'.join(CHUYEN_CANH)} hoặc tên CapCut, 'tat' = không")
    ap.add_argument("--hieu-ung", help="tên hiệu ứng cảnh CapCut phủ cả video (vd 光晕)")
    ap.add_argument("--ngang", action="store_true", help="khung 1920x1080 (mặc định dọc 1080x1920)")
    ap.add_argument("--mau-chu", default="#FFD43B")
    a = ap.parse_args()

    W, H = (1920, 1080) if a.ngang else (1080, 1920)
    sp = a.toc_do
    ten = khong_dau(a.ten) or "Claude draft"

    if not DRAFT_DIR.is_dir():
        sys.exit(f"Không thấy thư mục nháp CapCut: {DRAFT_DIR}\nMở CapCut 1 lần, hoặc đặt CAPCUT_DRAFT_FOLDER.")
    # gom file, chép vào thư mục media riêng của dự án (CapCut đọc thẳng từ đây)
    media = MEDIA_DIR / ten
    if media.exists():
        shutil.rmtree(media)
    media.mkdir(parents=True)
    clips = []
    for c in a.clips:
        p = Path(c).expanduser()
        ds = sorted(x for x in p.iterdir()) if p.is_dir() else [p]
        for x in ds:
            if x.suffix.lower() in VIDEO_EXT | IMAGE_EXT:
                dst = media / f"{len(clips):02d}_{khong_dau(x.name)}"
                shutil.copy2(x, dst)
                clips.append(dst)
    if not clips:
        sys.exit("Không thấy clip/ảnh nào")

    def chep(f):
        if not f:
            return None
        p = Path(f).expanduser()
        dst = media / khong_dau(p.name)
        shutil.copy2(p, dst)
        return dst
    giong, nhac = chep(a.giong), chep(a.nhac)

    # tổng thời lượng trên timeline
    if giong:
        tong = thoi_luong(giong) / sp
    else:
        tong = 0
        for c in clips:
            d = a.dai_moi_canh if c.suffix.lower() in IMAGE_EXT else min(thoi_luong(c) / sp, a.dai_moi_canh)
            tong += d
    tong_us = int(tong * SEC)

    folder = cc.DraftFolder(str(DRAFT_DIR))
    s = folder.create_draft(ten, W, H, allow_replace=True)
    s.add_track(TrackType.video, "video")
    s.add_track(TrackType.audio, "giong")
    s.add_track(TrackType.audio, "nhac")
    s.add_track(TrackType.text, "phu-de")

    # ---- video: lặp clip cho tới khi đủ thời lượng ----
    con_lai = {c: 0.0 for c in clips}          # vị trí đang cắt trong mỗi clip (giây nguồn)
    dai = {c: (None if c.suffix.lower() in IMAGE_EXT else thoi_luong(c)) for c in clips}
    cc_name = None if a.chuyen_canh == "tat" else CHUYEN_CANH.get(a.chuyen_canh, a.chuyen_canh)
    t, i, so_canh = 0, 0, 0
    while t < tong_us - 1000:
        c = clips[i % len(clips)]
        L = min(int(a.dai_moi_canh * SEC), tong_us - t)
        if dai[c] is None:
            seg = cc.VideoSegment(str(c), Timerange(t, L))
        else:
            can = L * sp / SEC                      # giây nguồn cần
            bd = con_lai[c]
            if bd + can > dai[c] - 0.05:
                bd = 0.0
            if can > dai[c] - 0.05:                 # clip ngắn hơn 1 cảnh → dùng hết clip
                can = dai[c] - 0.05
                L = int(can / sp * SEC)
            seg = cc.VideoSegment(str(c), Timerange(t, L),
                                  source_timerange=Timerange(int(bd * SEC), int(can * SEC)), speed=sp,
                                  volume=0.0 if giong else 1.0)
            con_lai[c] = bd + can
        seg.add_background_filling("blur", 0.0625)
        if a.zoom > 0:
            z0, z1 = (1.0, 1.0 + a.zoom) if so_canh % 2 == 0 else (1.0 + a.zoom, 1.0)
            seg.add_keyframe(KP.uniform_scale, 0, z0)
            seg.add_keyframe(KP.uniform_scale, L, z1)
        if cc_name and t + L < tong_us - 1000:
            seg.add_transition(lay_enum(TransitionType, cc_name))
        s.add_segment(seg, "video")
        t += L; i += 1; so_canh += 1

    # ---- hiệu ứng phủ ----
    if a.hieu_ung:
        s.add_effect(lay_enum(VideoSceneEffectType, a.hieu_ung), Timerange(0, tong_us))

    # ---- âm thanh ----
    if giong:
        s.add_segment(cc.AudioSegment(str(giong), Timerange(0, tong_us), speed=sp), "giong")
    if nhac:
        dn = int(thoi_luong(nhac) * SEC)
        t = 0
        while t < tong_us - 1000:
            L = min(dn, tong_us - t)
            seg = cc.AudioSegment(str(nhac), Timerange(t, L), volume=a.am_luong_nhac)
            if t + L >= tong_us - 1000:
                seg.add_fade("0s", "2s")
            s.add_segment(seg, "nhac")
            t += L

    # ---- phụ đề ----
    r, g, b = (int(a.mau_chu[k:k + 2], 16) / 255 for k in (1, 3, 5))
    so_cum = 0
    if not a.khong_phu_de and (a.srt or (giong and WHISPER_MODEL.exists())):
        with tempfile.TemporaryDirectory() as tmp:
            srt = Path(a.srt).expanduser() if a.srt else tu_nhan_giong(giong, Path(tmp), a.so_chu)
            cau = gop_cum(doc_srt(srt), a.so_chu)
            shutil.copy2(srt, media / "phude.srt")
        for k, (bd, kt, chu) in enumerate(cau):
            st, en = int(bd / sp * SEC), min(int(kt / sp * SEC), tong_us)
            if en - st < 200_000:
                continue
            ts = cc.TextSegment(chu, Timerange(st, en - st),
                                style=TextStyle(size=9, bold=True, color=(r, g, b), align=1,
                                                auto_wrapping=True, max_line_width=0.92),
                                border=TextBorder(color=(0, 0, 0), width=60),
                                clip_settings=ClipSettings(transform_y=-0.55))
            ts.add_animation(TextIntro["向上弹入"], duration="0.25s")
            s.add_segment(ts, "phu-de")
            so_cum += 1

    if a.tieu_de:
        s.add_track(TrackType.text, "tieu-de")
        ts = cc.TextSegment(a.tieu_de, Timerange(0, tong_us),
                            style=TextStyle(size=11, bold=True, color=(1, 1, 1), align=1,
                                            auto_wrapping=True, max_line_width=0.95),
                            border=TextBorder(color=(0, 0, 0), width=50),
                            clip_settings=ClipSettings(transform_y=0.72))
        ts.add_animation(TextIntro["放大"], duration="0.4s")
        s.add_segment(ts, "tieu-de")

    s.save()
    # CapCut bản Mac đọc draft_info.json (bản Windows dùng draft_content.json) → ghi cả 2
    goc = DRAFT_DIR / ten
    shutil.copy2(goc / "draft_content.json", goc / "draft_info.json")
    import time, platform as pf
    now = int(time.time() * 1_000_000)
    mac = {"os": "windows" if IS_WIN else "mac", "os_version": pf.mac_ver()[0] or pf.release(), "app_id": 359289, "app_source": "cc",
           "app_version": os.environ.get("CAPCUT_APP_VERSION", "9.9.0"), "device_id": "", "hard_disk_id": "", "mac_address": ""}
    info = json.loads((goc / "draft_info.json").read_text())
    info["platform"] = info["last_modified_platform"] = mac
    (goc / "draft_info.json").write_text(json.dumps(info, ensure_ascii=False))
    meta = goc / "draft_meta_info.json"
    m = json.loads(meta.read_text())
    m.update({"tm_duration": tong_us, "draft_name": ten, "draft_fold_path": str(goc),
              "draft_root_path": str(DRAFT_DIR), "draft_new_version": "164.0.0",
              "tm_draft_create": now, "tm_draft_modified": now, "draft_timeline_materials_size_":
              sum(f.stat().st_size for f in media.iterdir())})
    meta.write_text(json.dumps(m, ensure_ascii=False))
    print(json.dumps({"du_an": ten, "thu_muc": str(DRAFT_DIR / ten), "media": str(media), "giay": round(tong, 2),
                      "canh": so_canh, "cum_phu_de": so_cum, "khung": f"{W}x{H}", "toc_do": sp},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
