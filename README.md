# Kugou Concept Music Downloader

基于酷狗概念版（Kugou Concept）API 的音乐搜索、下载工具。支持扫码登录、Hi-Res 无损下载、歌词/封面内嵌、Gofile 大文件分享。

> 加密/签名逻辑参考了 [MusicBot-Go](https://github.com/liuran001/MusicBot-Go)，用 Python 重新实现。

## ✨ 功能

- 🔍 **搜索** — 按关键词搜索酷狗音乐
- 📱 **扫码登录** — 酷狗概念版 APP 扫码，支持 Token 持久化
- 🎵 **多音质下载** — MP3 128kbps / Hi-Res FLAC 无损
- 📝 **歌词** — 自动下载 LRC 歌词，支持内嵌到音频文件
- 🖼️ **封面** — 自动获取专辑封面并内嵌
- ☁️ **Gofile 分享** — Hi-Res FLAC 上传 Gofile 生成下载链接
- 💾 **缓存** — 已下载文件自动跳过，避免重复下载
- 🔀 **默认音质切换** — MP3 / Hi-Res 随时切换

## 📦 安装

```bash
git clone <your-repo-url>
cd kugou-music-release

pip install -r requirements.txt
```

依赖：
- `pycryptodome` — AES/RSA 加密
- `mutagen` — MP3/FLAC 标签读写（歌词、封面内嵌）
- `qrcode` — 生成登录二维码

## 🚀 使用

### 1. 扫码登录

```bash
python3 -m kugou_music login    # 生成二维码
python3 -m kugou_music check    # 检查扫码状态
python3 -m kugou_music status   # 查看登录状态
```

用 **酷狗概念版 APP**（不是普通酷狗）扫描生成的二维码。登录后 Token 自动保存，下次无需重新登录。

### 2. 搜索

```bash
python3 -m kugou_music search "晴天"
```

输出带序号的搜索列表，结果自动缓存。

### 3. 下载

**从搜索列表选择下载：**
```bash
python3 -m kugou_music pick 1           # 下载第1首（默认音质）
python3 -m kugou_music pick 1 m         # 歌词内嵌
python3 -m kugou_music pick 1 h         # Hi-Res 无损
python3 -m kugou_music pick 1 h m       # Hi-Res + 歌词内嵌
```

**搜索 + 直接下载第一首：**
```bash
python3 -m kugou_music fast "稻香"       # 默认音质
python3 -m kugou_music fast "稻香" m     # 歌词内嵌
python3 -m kugou_music fast "稻香" h     # Hi-Res 无损
python3 -m kugou_music fast "稻香" h m   # Hi-Res + 歌词内嵌
```

### 4. 切换默认音质

```bash
python3 -m kugou_music quality l        # 默认 MP3 128kbps
python3 -m kugou_music quality h        # 默认 Hi-Res 无损
python3 -m kugou_music quality          # 查看当前默认
```

## 📋 参数说明

| 参数 | 说明 |
|:---:|:---|
| `m` | 歌词内嵌到音频文件（不加则存为独立 .lrc 文件） |
| `h` | 本次下载 Hi-Res 无损 FLAC（覆盖默认音质） |

## 📊 音质对比

| 音质 | 参数 | 格式 | 大小（约） | 分发方式 |
|:---:|:---:|:---:|:---:|:---:|
| 标准 | `128` | MP3 | 4 MB | 直接发送 |
| Hi-Res | `high` | FLAC | 50-115 MB | 上传 Gofile 发链接 |

> 封面始终自动内嵌。歌词根据 `m` 参数决定内嵌或独立文件。

## 📁 项目结构

```
kugou-music-release/
├── __init__.py          # 包标识
├── __main__.py          # CLI 入口，命令解析
├── kugou_crypto.py      # 酷狗概念版加密/签名（AES-CBC, RSA, MD5 签名）
├── kugou_client.py      # 酷狗客户端（搜索、登录、下载、歌词、封面）
├── requirements.txt     # Python 依赖
├── .gitignore
└── README.md
```

运行时自动生成：
```
kugou_session.json   # 登录会话（含 Token，请勿提交）
quality.json         # 默认音质设置
search_cache.json    # 搜索缓存
qrcode.png           # 登录二维码
downloads/           # 下载的音频和歌词文件
```

## 🔒 安全提示

- `kugou_session.json` 包含登录 Token，**请勿上传到 GitHub**
- `.gitignore` 已默认排除该文件
- 所有网络请求使用酷狗概念版 API，请遵守相关使用条款

## 🙏 致谢

- [MusicBot-Go](https://github.com/liuran001/MusicBot-Go) — 原始 Go 实现，加密逻辑参考来源
- [Gofile](https://gofile.io) — 大文件临时分享服务

## 📄 License

GPL-3.0
