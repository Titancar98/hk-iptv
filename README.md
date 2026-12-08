# hk-iptv

自动聚合与测活的公开免费电视频道订阅源，按地区分组：**香港频道 / 澳门频道 / 台湾频道 / 内地频道**。

> **合规声明**：本仓库仅聚合 [iptv-org/iptv](https://github.com/iptv-org/iptv) 与 [Free-TV/IPTV](https://github.com/Free-TV/IPTV) 等开源社区维护的公开、合法免费直播源，不收录、不提供任何盗版或破解的付费频道。

## 订阅链接（Raw）

将以下任一链接填入「电视直播」App 的 **订阅源 → 类型：链接** 即可使用：

| 文件 | 说明 | Raw 订阅地址 |
| :--- | :--- | :--- |
| `verified.m3u` | **最推荐（本机实测纯净版）** 仅保留实测可播的 92 个频道，按速率排序 | `https://raw.githubusercontent.com/Titancar98/hk-iptv/main/verified.m3u` |
| `playlist.m3u` | 每天自动测活的全部分组（香港 / 澳门 / 台湾 / 内地） | `https://raw.githubusercontent.com/Titancar98/hk-iptv/main/playlist.m3u` |
| `hk.m3u` | 经自动测活的纯香港频道 | `https://raw.githubusercontent.com/Titancar98/hk-iptv/main/hk.m3u` |
| `playlist_full.m3u` | 完整未过滤版本（适合部分仅限亚洲/本地网络可播的频道） | `https://raw.githubusercontent.com/Titancar98/hk-iptv/main/playlist_full.m3u` |
| `hk_full.m3u` | 纯香港完整未过滤版本 | `https://raw.githubusercontent.com/Titancar98/hk-iptv/main/hk_full.m3u` |

> 同名 `.txt` 文件（如 `verified.txt`、`playlist.txt`、`hk.txt`）也会同步生成，兼容支持 TXT 格式的播放器。

## 为什么同时提供「测活版」和「完整版」？

GitHub Actions 运行在海外服务器，部分面向香港或内地本地网络的公开台可能因地区限制在服务器上测活超时而被过滤。如果某个频道在 `playlist.m3u` 里没出现，可以改用 `playlist_full.m3u`。

## 自动更新

- 仓库内置 GitHub Actions 工作流（`.github/workflows/update.yml`），每天北京时间 **10:00** 自动运行更新。
- 也可以随时进入仓库的 **Actions → Update IPTV Playlists → Run workflow** 手动触发更新。

## 添加自定义频道

编辑 [`custom/channels.m3u`](custom/channels.m3u) 添加你自己维护的公开源，提交后会自动合并到订阅列表顶部。
