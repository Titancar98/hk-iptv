#!/usr/bin/env python3
"""Aggregate and health-check public free-to-air IPTV playlists for HK, MO, TW, and CN.

Uses only Python standard library modules so it can run anywhere (including GitHub Actions)
without installing external dependencies.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import re
import ssl
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

SOURCES: list[tuple[str, str]] = [
    # iptv-org/iptv
    ("香港频道", "https://iptv-org.github.io/iptv/countries/hk.m3u"),
    ("澳门频道", "https://iptv-org.github.io/iptv/countries/mo.m3u"),
    ("台湾频道", "https://iptv-org.github.io/iptv/countries/tw.m3u"),
    ("内地频道", "https://iptv-org.github.io/iptv/countries/cn.m3u"),
    # Free-TV/IPTV
    ("香港频道", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_hong_kong.m3u8"),
    ("澳门频道", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_macau.m3u8"),
    ("台湾频道", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_taiwan.m3u8"),
    ("内地频道", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_china.m3u8"),
]

ROOT_DIR = Path(__file__).resolve().parent.parent
CUSTOM_M3U = ROOT_DIR / "custom" / "channels.m3u"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

EXTINF_ATTR_RE = re.compile(r'([a-zA-Z0-9_-]+)="([^"]*)"')


@dataclass
class Channel:
    name: str
    url: str
    group: str
    tvg_id: str = ""
    tvg_logo: str = ""
    extra_lines: list[str] = field(default_factory=list)

    def to_m3u_lines(self) -> list[str]:
        attrs = []
        if self.tvg_id:
            attrs.append(f'tvg-id="{self.tvg_id}"')
        attrs.append(f'tvg-name="{self.name}"')
        if self.tvg_logo:
            attrs.append(f'tvg-logo="{self.tvg_logo}"')
        attrs.append(f'group-title="{self.group}"')
        header = f"#EXTINF:-1 {' '.join(attrs)},{self.name}"
        return [header, *self.extra_lines, self.url]


def fetch_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def extract_extinf_name(line: str, fallback: str = "Unknown") -> str:
    """Extract channel display name after the comma outside quoted attributes."""
    in_quotes = False
    comma_idx = -1
    for idx, ch in enumerate(line):
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == "," and not in_quotes:
            comma_idx = idx
            break
    if comma_idx == -1:
        return fallback
    name = line[comma_idx + 1 :].strip()
    return name or fallback


def parse_m3u(content: str, default_group: str) -> list[Channel]:
    channels: list[Channel] = []
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#EXTINF:"):
            attrs = dict(EXTINF_ATTR_RE.findall(line))
            name = extract_extinf_name(line, fallback="Unknown")
            group = default_group or attrs.get("group-title") or "其他频道"
            extra: list[str] = []
            i += 1
            while i < len(lines) and lines[i].startswith("#"):
                if not lines[i].startswith("#EXTINF:"):
                    extra.append(lines[i])
                i += 1
            if i < len(lines) and not lines[i].startswith("#"):
                channels.append(
                    Channel(
                        name=name,
                        url=lines[i],
                        group=group,
                        tvg_id=attrs.get("tvg-id", ""),
                        tvg_logo=attrs.get("tvg-logo", ""),
                        extra_lines=extra,
                    )
                )
        i += 1
    return channels


def parse_custom_m3u(path: Path) -> list[Channel]:
    if not path.exists():
        return []
    content = path.read_text(encoding="utf-8", errors="replace")
    channels: list[Channel] = []
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#EXTINF:"):
            attrs = dict(EXTINF_ATTR_RE.findall(line))
            name = extract_extinf_name(line, fallback="Custom")
            group = attrs.get("group-title") or "自定义频道"
            extra: list[str] = []
            i += 1
            while i < len(lines) and lines[i].startswith("#"):
                if not lines[i].startswith("#EXTINF:"):
                    extra.append(lines[i])
                i += 1
            if i < len(lines) and not lines[i].startswith("#"):
                channels.append(
                    Channel(
                        name=name,
                        url=lines[i],
                        group=group,
                        tvg_id=attrs.get("tvg-id", ""),
                        tvg_logo=attrs.get("tvg-logo", ""),
                        extra_lines=extra,
                    )
                )
        i += 1
    return channels


def check_stream(channel: Channel, timeout: int = 8) -> bool:
    if not channel.url.startswith(("http://", "https://")):
        return False
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(
        channel.url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            status = getattr(resp, "status", 200)
            if not (200 <= status < 400):
                return False
            chunk = resp.read(512)
            if not chunk:
                return False
            head = chunk.lstrip()[:32].lower()
            if head.startswith((b"<!doctype html", b"<html")):
                return False
            return True
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


def deduplicate(channels: list[Channel]) -> list[Channel]:
    seen: set[str] = set()
    result: list[Channel] = []
    for ch in channels:
        if ch.url not in seen:
            seen.add(ch.url)
            result.append(ch)
    return result


def write_m3u(path: Path, channels: list[Channel], updated_at: str) -> None:
    lines = [
        "#EXTM3U",
        f"# Updated: {updated_at} | Channels: {len(channels)}",
    ]
    for ch in channels:
        lines.extend(ch.to_m3u_lines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_txt(path: Path, channels: list[Channel]) -> None:
    grouped: dict[str, list[Channel]] = {}
    for ch in channels:
        grouped.setdefault(ch.group, []).append(ch)
    lines: list[str] = []
    for group, items in grouped.items():
        lines.append(f"{group},#genre#")
        for ch in items:
            lines.append(f"{ch.name},{ch.url}")
        lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Update public IPTV playlists.")
    parser.add_argument(
        "--no-check",
        action="store_true",
        help="Skip HTTP stream reachability checks.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=24,
        help="Number of concurrent workers for stream checks.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=8,
        help="Per-stream check timeout in seconds.",
    )
    args = parser.parse_args()

    all_channels: list[Channel] = []
    custom_channels = parse_custom_m3u(CUSTOM_M3U)
    if custom_channels:
        print(f"Loaded {len(custom_channels)} custom channels from {CUSTOM_M3U.name}")
        all_channels.extend(custom_channels)

    for group_name, url in SOURCES:
        try:
            text = fetch_text(url)
            parsed = parse_m3u(text, default_group=group_name)
            print(f"[{group_name}] Fetched {len(parsed)} channels from {url}")
            all_channels.extend(parsed)
        except Exception as exc:  # noqa: BLE001
            print(f"[{group_name}] Failed to fetch {url}: {exc}", file=sys.stderr)

    all_channels = deduplicate(all_channels)
    hk_full = [ch for ch in all_channels if ch.group == "香港频道"]

    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    write_m3u(ROOT_DIR / "playlist_full.m3u", all_channels, now_utc)
    write_txt(ROOT_DIR / "playlist_full.txt", all_channels)
    write_m3u(ROOT_DIR / "hk_full.m3u", hk_full, now_utc)
    write_txt(ROOT_DIR / "hk_full.txt", hk_full)
    print(f"Wrote full playlists: all={len(all_channels)}, hk={len(hk_full)}")

    custom_urls = {ch.url for ch in custom_channels}

    if args.no_check:
        alive_channels = all_channels
    else:
        print(f"Checking {len(all_channels)} streams with {args.workers} workers...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            future_map = {
                pool.submit(check_stream, ch, args.timeout): idx
                for idx, ch in enumerate(all_channels)
                if ch.url not in custom_urls
            }
            alive_indices: set[int] = {
                idx for idx, ch in enumerate(all_channels) if ch.url in custom_urls
            }
            for fut in concurrent.futures.as_completed(future_map):
                idx = future_map[fut]
                try:
                    if fut.result():
                        alive_indices.add(idx)
                except Exception:  # noqa: BLE001
                    pass
            alive_channels = [
                ch for idx, ch in enumerate(all_channels) if idx in alive_indices
            ]

    hk_alive = [ch for ch in alive_channels if ch.group == "香港频道"]

    write_m3u(ROOT_DIR / "playlist.m3u", alive_channels, now_utc)
    write_txt(ROOT_DIR / "playlist.txt", alive_channels)
    write_m3u(ROOT_DIR / "hk.m3u", hk_alive, now_utc)
    write_txt(ROOT_DIR / "hk.txt", hk_alive)
    print(f"Wrote checked playlists: all={len(alive_channels)}, hk={len(hk_alive)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
