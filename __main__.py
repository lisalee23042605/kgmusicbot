#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
酷狗概念版音乐 CLI 工具

用法:
  python3 -m scripts.kugou_music search <关键词>        # 搜索，结果存缓存
  python3 -m scripts.kugou_music pick <序号> [m] [h]    # 从缓存取第N首下载
  python3 -m scripts.kugou_music fast <关键词> [m] [h]   # 搜索+直接下载第1首
  python3 -m scripts.kugou_music quality <h|l>          # 设置默认音质
  python3 -m scripts.kugou_music login                   # 生成二维码
  python3 -m scripts.kugou_music check                    # 检查扫码状态
  python3 -m scripts.kugou_music status                   # 查看状态

标志:
  m   = 歌词内嵌到音频文件 (MP3/FLAC 均支持)
  h   = 本次下载 Hi-Res 无损 FLAC

音质:
  h   = 高品质 (Hi-Res→无损FLAC→MP3自动降级，FLAC上传gofile发链接)
  l   = MP3 128kbps (直接发钉钉)
  默认 = l (MP3)

输出格式 (下载成功时最后一行):
  FILE|文件路径|文件名|歌曲名|歌手|歌词状态|音质|gofile链接
  - 歌词状态: (已内嵌) 或 lrc文件路径 或 空
  - gofile链接: 仅 FLAC/无损格式时有值
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from scripts.kugou_music.kugou_client import (
    search, load_session, save_session,
    create_qrcode, check_qrcode, has_usable_session,
    fetch_gateway_track_info, fetch_song_url, download_file,
)

CACHE_FILE = os.path.join(os.path.dirname(__file__), "search_cache.json")
DOWNLOAD_DIR = os.path.join(os.path.dirname(__file__), "downloads")
QUALITY_FILE = os.path.join(os.path.dirname(__file__), "quality.json")

QUALITY_MAP = {"h": "high", "l": "128"}


def load_quality():
    if os.path.exists(QUALITY_FILE):
        with open(QUALITY_FILE, "r") as f:
            return json.load(f).get("quality", "128")
    return "128"


def save_quality(quality):
    with open(QUALITY_FILE, "w") as f:
        json.dump({"quality": quality}, f)


def parse_flags(args):
    """解析标志，返回 (quality_override, embed)"""
    embed = False
    quality_override = None
    for arg in args:
        arg_lower = arg.lower()
        if arg_lower in ("m", "/m"):
            embed = True
        elif arg_lower in ("h", "/h"):
            quality_override = "high"
    return quality_override, embed


def cmd_search(keyword):
    results = search(keyword, 8)
    if not results:
        print(f"未找到 '{keyword}' 的搜索结果")
        return
    with open(CACHE_FILE, "w") as f:
        json.dump({"keyword": keyword, "results": results}, f, ensure_ascii=False)
    print(f"搜索 '{keyword}' 共 {len(results)} 条结果:\n")
    for i, s in enumerate(results):
        tags = " [无损]" if s.get("sq_hash") else ""
        print(f"{i+1}. {s['name']} - {s['artist']} | {s['album']}{tags}")


def get_lyrics(hash_val):
    import time, urllib.request, base64
    url = f"https://krcs.kugou.com/search?ver=1&man=yes&client=mobi&hash={hash_val}&duration=0&album_audio_id=0&clienttime={int(time.time()*1000)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 10)"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode())
    candidates = data.get("candidates", [])
    if not candidates:
        return ""
    c = candidates[0]
    url2 = f"http://lyrics.kugou.com/download?ver=1&client=pc&id={c['id']}&accesskey={c['accesskey']}&fmt=lrc&charset=utf8&hash={hash_val}&clienttime={int(time.time()*1000)}"
    req2 = urllib.request.Request(url2, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 10)"})
    with urllib.request.urlopen(req2, timeout=15) as resp2:
        data2 = json.loads(resp2.read().decode())
    if data2.get("status") == 200 and data2.get("content"):
        return base64.b64decode(data2["content"]).decode("utf-8")
    return ""


def get_album_cover(album_id):
    import urllib.request
    url = f"http://mobilecdnbj.kugou.com/api/v3/album/info?albumid={album_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode())
    img_url = data.get("data", {}).get("imgurl", "")
    if not img_url:
        return None
    img_url = img_url.replace("{size}", "480")
    req2 = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req2, timeout=15) as resp2:
        return resp2.read()


def embed_lyrics(filepath, lrc_text):
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".flac":
        from mutagen.flac import FLAC
        audio = FLAC(filepath)
        audio["LYRICS"] = lrc_text
        audio["UNSYNCEDLYRICS"] = lrc_text
        audio.save()
    else:
        from mutagen.id3 import ID3, USLT
        try:
            audio = ID3(filepath)
        except Exception:
            audio = ID3()
        audio.delall("USLT")
        audio.add(USLT(encoding=3, lang="chi", desc="", text=lrc_text))
        audio.save(filepath)


def embed_cover(filepath, img_data):
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".flac":
        from mutagen.flac import FLAC, Picture
        audio = FLAC(filepath)
        audio.clear_pictures()
        pic = Picture()
        pic.type = 3
        pic.mime = "image/jpeg"
        pic.desc = "Cover"
        pic.data = img_data
        audio.add_picture(pic)
        audio.save()
    else:
        from mutagen.id3 import ID3, APIC
        try:
            audio = ID3(filepath)
        except Exception:
            audio = ID3()
        audio.delall("APIC")
        audio.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=img_data))
        audio.save(filepath)


def upload_gofile(filepath, filename):
    """上传文件到 gofile.io，返回下载链接"""
    import urllib.request
    # 获取服务器
    req = urllib.request.Request("https://api.gofile.io/servers", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        servers = json.loads(resp.read().decode())["data"]["servers"]
    server = servers[0]["name"]

    boundary = "----FormBoundary7MA4YWxkTrZu0gW"
    with open(filepath, "rb") as f:
        file_data = f.read()

    body = b"--" + boundary.encode() + b"\r\n"
    body += b'Content-Disposition: form-data; name="file"; filename="' + filename.encode("utf-8") + b'"\r\n'
    body += b"Content-Type: application/octet-stream\r\n\r\n"
    body += file_data + b"\r\n"
    body += b"--" + boundary.encode() + b"--\r\n"

    url = f"https://{server}.gofile.io/uploadfile"
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "multipart/form-data; boundary=" + boundary,
        "User-Agent": "Mozilla/5.0",
    }, method="POST")
    with urllib.request.urlopen(req, timeout=600) as resp:
        result = json.loads(resp.read().decode())
    if result.get("status") == "ok":
        return result["data"]["downloadPage"]
    return ""


def do_download(song, quality, embed=False):
    """通用下载流程"""
    state = load_session()
    if not has_usable_session(state):
        print("❌ 未登录酷狗概念版，请先 login")
        return

    try:
        info = fetch_gateway_track_info(song["hash"])
        album_id = info.get("album_id", song.get("album_id", ""))
        album_audio_id = info.get("album_audio_id", "")
        song_name = info.get("name", song["name"])
        artist = info.get("artist", song["artist"])
    except Exception:
        album_id = song.get("album_id", "")
        album_audio_id = ""
        song_name = song["name"]
        artist = song["artist"]

    # 高品质：Hi-Res → 降级无损 → 降级MP3
    dl_hash = song["hash"]
    q = quality
    if quality == "high":
        if info.get("res_hash"):
            dl_hash = info["res_hash"]
        elif info.get("sq_hash"):
            dl_hash = info["sq_hash"]
            q = "lossless"
        # 都没有则保持原hash，用high质量请求（可能返回MP3）

    try:
        dl_info = fetch_song_url(state, dl_hash, album_id, album_audio_id, q)
    except Exception as e:
        print(f"❌ 获取下载链接失败: {e}")
        return

    safe_name = f"{artist} - {song_name}".replace("/", "_").replace("\\", "_").replace(":", "_").replace("、", "_")
    ext = dl_info.get("ext", "mp3")
    if not ext.startswith("."):
        ext = "." + ext
    filename = f"{safe_name}{ext}"
    filepath = os.path.join(DOWNLOAD_DIR, filename)

    # 检查本地缓存
    if os.path.exists(filepath):
        print("本地已存在，跳过下载")
    else:
        try:
            filepath = download_file(dl_info["url"], filename=filename)
        except Exception as e:
            print(f"❌ 下载失败: {e}")
            return

    # 封面始终内嵌
    if album_id:
        try:
            img_data = get_album_cover(album_id)
            if img_data:
                embed_cover(filepath, img_data)
        except Exception:
            pass

    # 歌词
    lrc_path = ""
    try:
        lrc_text = get_lyrics(song["hash"])
        if lrc_text:
            if embed:
                try:
                    embed_lyrics(filepath, lrc_text)
                except Exception:
                    pass
                lrc_path = "(已内嵌)"
            else:
                lrc_name = safe_name + ".lrc"
                lrc_path = os.path.join(DOWNLOAD_DIR, lrc_name)
                if not os.path.exists(lrc_path):
                    with open(lrc_path, "w", encoding="utf-8") as f:
                        f.write(lrc_text)
    except Exception:
        pass

    # 高品质（Hi-Res/FLAC）→ gofile；MP3 → 直接发钉钉
    gofile_link = ""
    is_high_quality = (quality == "high")
    q_label = "高品质" if is_high_quality else "MP3"
    if is_high_quality and ext in (".flac", ".ape", ".wav"):
        try:
            gofile_link = upload_gofile(filepath, filename)
        except Exception as e:
            print(f"gofile上传失败: {e}")

    print(f"FILE|{filepath}|{filename}|{song_name}|{artist}|{lrc_path}|{q_label}|{gofile_link}")


def cmd_fast(keyword, quality="128", embed=False):
    results = search(keyword, 8)
    if not results:
        print(f"未找到 '{keyword}' 的搜索结果")
        return
    with open(CACHE_FILE, "w") as f:
        json.dump({"keyword": keyword, "results": results}, f, ensure_ascii=False)
    song = results[0]
    print(f"命中: {song['name']} - {song['artist']}")
    do_download(song, quality, embed)


def cmd_pick(index_str, quality="128", embed=False):
    index = int(index_str) - 1
    if index < 0:
        print("序号从1开始")
        return
    if not os.path.exists(CACHE_FILE):
        print("没有搜索缓存，请先 search")
        return
    with open(CACHE_FILE, "r") as f:
        cache = json.load(f)
    results = cache.get("results", [])
    if index >= len(results):
        print(f"序号超出范围，共 {len(results)} 条结果")
        return
    song = results[index]
    do_download(song, quality, embed)


def cmd_quality(level):
    level = level.lower()
    if level not in ("h", "l"):
        print("用法: quality <h|l>  h=Hi-Res无损  l=MP3")
        return
    save_quality(QUALITY_MAP[level])
    label = "Hi-Res 无损 (上传gofile发链接)" if level == "h" else "MP3 128kbps (发钉钉)"
    print(f"✅ 默认音质已设为: {label}")


def cmd_login():
    state = load_session()
    print("正在生成酷狗概念版登录二维码...")
    try:
        qr = create_qrcode(state)
        print(f"\n二维码 URL: {qr['url']}")
        print(f"\n请用酷狗概念版 APP 扫码登录")
        img_path = os.path.join(os.path.dirname(__file__), "qrcode.png")
        if qr.get("base64"):
            import base64
            img_data = base64.b64decode(qr["base64"].split(",")[1])
            with open(img_path, "wb") as f:
                f.write(img_data)
            print(f"二维码图片已保存: {img_path}")
        save_session(state)
    except Exception as e:
        print(f"❌ 生成二维码失败: {e}")


def cmd_check():
    state = load_session()
    if not state.get("qr_key"):
        print("没有待扫码的二维码，请先 login")
        return
    try:
        result = check_qrcode(state)
        status_map = {0: "已过期", 1: "等待扫码", 2: "已扫码，待确认", 4: "登录成功"}
        status_text = status_map.get(result["status"], str(result["status"]))
        print(f"二维码状态: {status_text}")
        if result.get("nickname"):
            print(f"昵称: {result['nickname']}")
        if result["status"] == 4:
            print("✅ 登录成功!")
        elif result["status"] == 0:
            print("二维码已过期，请重新 login")
    except Exception as e:
        print(f"❌ 检查失败: {e}")


def cmd_status():
    state = load_session()
    q = load_quality()
    q_label = "Hi-Res 无损 (gofile)" if q == "high" else "MP3 128kbps (钉钉)"
    print("=== 酷狗概念版状态 ===")
    print(f"默认音质: {q_label}")
    if has_usable_session(state):
        print(f"登录状态: ✅ 已登录")
        if state.get("nickname"):
            print(f"昵称: {state['nickname']}")
        print(f"用户ID: {state.get('userid', '')}")
        print(f"Token: {state.get('token', '')[:20]}...")
    else:
        print(f"登录状态: ❌ 未登录")
    if state.get("vip_type"):
        print(f"VIP类型: {state['vip_type']}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    cmd = sys.argv[1]
    if cmd == "search":
        if len(sys.argv) < 3:
            print("用法: search <关键词>")
            return
        cmd_search(sys.argv[2])
    elif cmd == "fast":
        if len(sys.argv) < 3:
            print("用法: fast <关键词> [m] [h]")
            return
        quality_override, embed = parse_flags(sys.argv[3:])
        quality = quality_override or load_quality()
        cmd_fast(sys.argv[2], quality, embed)
    elif cmd == "pick":
        if len(sys.argv) < 3:
            print("用法: pick <序号> [m] [h]")
            return
        quality_override, embed = parse_flags(sys.argv[3:])
        quality = quality_override or load_quality()
        cmd_pick(sys.argv[2], quality, embed)
    elif cmd == "quality":
        if len(sys.argv) < 3:
            q = load_quality()
            q_label = "Hi-Res 无损" if q == "high" else "MP3 128kbps"
            print(f"当前默认音质: {q_label}")
            print("用法: quality <h|l>  h=Hi-Res  l=MP3")
            return
        cmd_quality(sys.argv[2])
    elif cmd == "login":
        cmd_login()
    elif cmd == "check":
        cmd_check()
    elif cmd == "status":
        cmd_status()
    else:
        print(f"未知命令: {cmd}")
        print(__doc__)


if __name__ == "__main__":
    main()
