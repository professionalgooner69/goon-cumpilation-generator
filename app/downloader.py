import os
import re
import sys
import time
import subprocess
import tempfile
import requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed


COOMER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/css"
}

REDDIT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) RedditDownloader/1.0"
}

VIDEO_EXTENSIONS = (".mp4", ".webm", ".mov", ".mkv")
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")

MAX_VIDEO_SECONDS = 30


# =====================================================================
#  VIDEO DURATION CHECK  (via ffprobe)
# =====================================================================

def get_video_duration(filepath):
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                filepath
            ],
            capture_output=True, text=True, timeout=10
        )
        return float(result.stdout.strip())
    except Exception:
        return None


def get_video_duration_from_url(url, headers):
    try:
        range_headers = {**headers, "Range": "bytes=0-524287"}
        r = requests.get(url, headers=range_headers, timeout=15, stream=True)

        suffix = ".mp4" if "mp4" in url.lower() else ".webm"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            for chunk in r.iter_content(chunk_size=65536):
                tmp.write(chunk)
            tmp_path = tmp.name

        duration = get_video_duration(tmp_path)
        os.unlink(tmp_path)
        return duration
    except Exception:
        return None


# =====================================================================
#  COOMER
# =====================================================================

def coomer_get_all_media_urls(service, creator_id, count, include_videos=True):
    media = []
    offset = 0

    while len(media) < count:
        response = requests.get(
            f"https://coomer.st/api/v1/{service}/user/{creator_id}/posts?o={offset}",
            headers=COOMER_HEADERS
        )
        if response.status_code != 200:
            print(f"  [X] Error: Status {response.status_code}")
            break

        posts = response.json()
        if not posts:
            print(f"  [!] No more posts at offset {offset}.")
            break

        for post in posts:
            entries = []

            file_entry = post.get("file")
            if file_entry and file_entry.get("path") and file_entry.get("name"):
                entries.append(file_entry)

            entries.extend(post.get("attachments", []))

            for entry in entries:
                name = entry.get("name", "").lower()
                path = entry.get("path", "")
                if not path:
                    continue
                url = "https://coomer.st/data" + path

                if name.endswith(IMAGE_EXTENSIONS):
                    media.append((url, False))
                elif include_videos and name.endswith(VIDEO_EXTENSIONS):
                    media.append((url, True))

                if len(media) >= count:
                    break

            if len(media) >= count:
                break

        print(f"  [NET] Offset {offset} -> {len(media)} media collected...")
        offset += 50
        time.sleep(0.2)

    seen = set()
    unique = []
    for item in media:
        if item[0] not in seen:
            seen.add(item[0])
            unique.append(item)

    return unique[:count]


def coomer_download_one(args):
    i, total, url, is_video, download_folder = args
    filename = os.path.basename(url.split("?")[0].replace("\\", "/"))  # v2: no path tricks
    filepath = os.path.join(download_folder, filename)

    if os.path.exists(filepath):
        return f"  [>>] [{i}/{total}] Already exists: {filename}"

    try:
        r = requests.get(url, headers=COOMER_HEADERS, timeout=60, stream=True)
        r.raise_for_status()   # v2: never save error pages as images
        if "text/html" in r.headers.get("Content-Type", ""):
            raise ValueError("server returned a web page instead of media")
        with open(filepath, "wb") as f:
            for chunk in r.iter_content(chunk_size=65536):
                f.write(chunk)

        tag = "[VID]" if is_video else "[IMG]"
        return f"  [OK] {tag} [{i}/{total}] {filename}"
    except Exception as e:
        if os.path.exists(filepath):
            try: os.remove(filepath)
            except: pass
        return f"  [X] [{i}/{total}] Error: {e}"


def download_from_coomer(service, creator_id, count, download_folder, include_videos=True):
    print(f"\n  [NET] [Coomer] Collecting media for {creator_id} ({service})...")
    media_list = coomer_get_all_media_urls(service, creator_id, count, include_videos)

    if not media_list:
        print("  [!] No media found.")
        return

    videos = sum(1 for _, v in media_list if v)
    images = len(media_list) - videos
    print(f"  [IMG] {images} image(s), [VID] {videos} video(s) -- downloading with 8 threads...\n")

    args = [(i + 1, len(media_list), url, is_vid, download_folder)
            for i, (url, is_vid) in enumerate(media_list)]

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(coomer_download_one, arg): arg for arg in args}
        for future in as_completed(futures):
            print(future.result())


# =====================================================================
#  COOMER  - Single post
# =====================================================================

def coomer_parse_post_url(url_or_id):
    url_or_id = url_or_id.strip().rstrip("/")

    if "coomer.st" in url_or_id or "/" in url_or_id:
        parts = url_or_id.replace("https://", "").replace("http://", "").split("/")
        try:
            post_idx   = parts.index("post")
            post_id    = parts[post_idx + 1]
            user_idx   = parts.index("user")
            creator_id = parts[user_idx + 1]
            service    = parts[user_idx - 1]
            return service, creator_id, post_id
        except (ValueError, IndexError):
            return None

    return None


def download_single_coomer_post(service, creator_id, post_id, download_folder, include_videos=True):
    api_url = f"https://coomer.st/api/v1/{service}/user/{creator_id}/post/{post_id}"
    print(f"\n  [NET] [Coomer] Loading post {post_id} from {service}/{creator_id} ...")

    try:
        response = requests.get(api_url, headers=COOMER_HEADERS, timeout=15)
        if response.status_code == 404:
            print(f"  [X] Post not found: {post_id}")
            return
        if response.status_code != 200:
            print(f"  [X] Error: Status {response.status_code}")
            return

        post = response.json()

        entries = []
        file_entry = post.get("file")
        if file_entry and file_entry.get("path") and file_entry.get("name"):
            entries.append(file_entry)
        entries.extend(post.get("attachments", []))

        if not entries:
            print("  [!] No media found in this post.")
            return

        media_list = []
        for entry in entries:
            name = entry.get("name", "").lower()
            path = entry.get("path", "")
            if not path:
                continue
            url = "https://coomer.st/data" + path
            if name.endswith(IMAGE_EXTENSIONS):
                media_list.append((url, False))
            elif include_videos and name.endswith(VIDEO_EXTENSIONS):
                media_list.append((url, True))

        if not media_list:
            print("  [!] No downloadable media found (videos may be disabled).")
            return

        videos = sum(1 for _, v in media_list if v)
        images = len(media_list) - videos
        print(f"  Found: [IMG] {images} image(s), [VID] {videos} video(s) -- downloading...\n")

        args = [(i + 1, len(media_list), url, is_vid, download_folder)
                for i, (url, is_vid) in enumerate(media_list)]

        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {executor.submit(coomer_download_one, arg): arg for arg in args}
            for future in as_completed(futures):
                print(future.result())

    except Exception as e:
        print(f"  [X] Error: {e}")


# =====================================================================
#  REDDIT  - helpers
# =====================================================================

def reddit_get_file_extension(url, is_video=False, content_type=None):
    url_lower = url.split('?')[0].lower()

    for ext in ['.jpg', '.jpeg', '.png', '.gif', '.mp4', '.webm']:
        if url_lower.endswith(ext):
            return ext

    if url_lower.endswith('.gifv'):
        return '.mp4'

    if content_type:
        mapping = {
            'image/jpeg': '.jpg', 'image/png': '.png',
            'image/gif':  '.gif', 'video/mp4': '.mp4', 'video/webm': '.webm',
        }
        result = mapping.get(content_type.split(';')[0].strip())
        if result:
            return result

    if is_video:
        return '.mp4'

    return '.jpg'


_redgifs_token = None


def get_redgifs_token():
    global _redgifs_token
    if _redgifs_token:
        return _redgifs_token
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer":    "https://www.redgifs.com/",
        }
        r = requests.get("https://api.redgifs.com/v2/auth/temporary",
                         headers=headers, timeout=10)
        if r.status_code == 200:
            _redgifs_token = r.json().get("token")
            return _redgifs_token
        print(f"  [!] Could not get Redgifs token: HTTP {r.status_code}")
        return None
    except Exception as e:
        print(f"  [!] Redgifs auth failed: {e}")
        return None


def resolve_redgifs_url(page_url):
    try:
        gif_id = page_url.rstrip("/").split("/")[-1].split("?")[0].lower()
        if not gif_id:
            return None, None

        token = get_redgifs_token()
        if not token:
            print(f"  [!] No Redgifs token available -- skipping {gif_id}")
            return None, None

        api_url = f"https://api.redgifs.com/v2/gifs/{gif_id}"
        headers = {
            "User-Agent":    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer":       "https://www.redgifs.com/",
            "Authorization": f"Bearer {token}",
        }
        response = requests.get(api_url, headers=headers, timeout=15)
        if response.status_code != 200:
            print(f"  [!] Redgifs API returned {response.status_code} for {gif_id}")
            return None, None

        data     = response.json()
        gif_data = data.get("gif", {})
        urls     = gif_data.get("urls", {})
        duration = gif_data.get("duration")

        mp4_url = urls.get("hd") or urls.get("sd")
        if not mp4_url:
            print(f"  [!] No MP4 URL found in Redgifs response for {gif_id}")
            return None, None

        return mp4_url, duration

    except Exception as e:
        print(f"  [!] Redgifs resolve failed: {e}")
        return None, None


def reddit_extract_media_urls(post):
    results    = []
    url        = post.get('url', '')
    media      = post.get('media') or {}
    media_type = media.get('type', '')

    oembed_url = media.get('oembed', {}).get('url', '')
    is_redgifs = (
        'redgifs.com/watch/' in url.lower() or
        media_type == 'redgifs.com' or
        'redgifs.com/watch/' in oembed_url.lower()
    )

    if is_redgifs:
        redgifs_page = (
            url if 'redgifs.com' in url.lower()
            else oembed_url if 'redgifs.com' in oembed_url.lower()
            else None
        )
        if redgifs_page:
            print("  [NET] Resolving Redgifs embed...")
            mp4_url, duration = resolve_redgifs_url(redgifs_page)
            if mp4_url:
                results.append((mp4_url, True, duration))
        return results

    if any(url.lower().endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif']):
        results.append((url, False, None))
    elif any(url.lower().endswith(ext) for ext in ['.mp4', '.webm']):
        results.append((url, True, None))
    elif url.lower().endswith('.gifv'):
        results.append((url.replace('.gifv', '.mp4'), True, None))

    media        = post.get('media') or {}
    reddit_video = media.get('reddit_video', {})
    if reddit_video.get('fallback_url'):
        duration = reddit_video.get('duration')
        results.append((reddit_video['fallback_url'], True, duration))

    if post.get('is_gallery') and post.get('media_metadata'):
        for item in post['media_metadata'].values():
            if item.get('status') == 'valid' and item.get('e') == 'Image':
                s       = item.get('s', {})
                img_url = s.get('u') or s.get('gif', '')
                if img_url:
                    results.append((img_url.replace('&amp;', '&'), False, None))

    if not results:
        preview        = post.get('preview', {})
        preview_images = preview.get('images', [])
        if preview_images:
            source = preview_images[0].get('source', {})
            if source.get('url'):
                results.append((source['url'].replace('&amp;', '&'), False, None))

    return results


def reddit_download_file(url, filepath):
    try:
        if os.path.exists(filepath):
            print(f"  [>>] Already exists: {os.path.basename(filepath)}")
            return True
        response = requests.get(url, headers=REDDIT_HEADERS, stream=True, timeout=60)
        response.raise_for_status()
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"  [OK] Saved: {os.path.basename(filepath)}")
        return True
    except Exception as e:
        print(f"  [X] Download failed: {e}")
        return False


def reddit_process_post(post, label, download_folder, include_videos=True):
    title     = post.get('title', 'untitled')[:50]
    post_id   = post.get('id', 'unknown')
    subreddit = post.get('subreddit', 'reddit')

    print(f"\n  [>] {label}: {title}")

    if post.get('is_self'):
        print("  [>>] Text post -- no media.")
        return 0

    media_list = reddit_extract_media_urls(post)
    if not media_list:
        print("  [!] No downloadable media found.")
        return 0

    saved = 0
    for i, (media_url, is_video, known_duration) in enumerate(media_list):

        if is_video:
            if not include_videos:
                print("  [>>] Video skipped (videos disabled).")
                continue

            if known_duration is not None:
                duration = known_duration
            else:
                print("  [>] Checking video duration...")
                duration = get_video_duration_from_url(media_url, REDDIT_HEADERS)

            if duration is None:
                print("  [!] Could not read video duration -- skipped.")
                continue
            if duration > MAX_VIDEO_SECONDS:
                print(f"  [>>] Video too long ({duration:.1f}s > {MAX_VIDEO_SECONDS}s) -- skipped.")
                continue
            print(f"  [VID] Video OK ({duration:.1f}s) -- downloading.")

        ext      = reddit_get_file_extension(media_url, is_video=is_video)
        suffix   = f"_{i+1}" if len(media_list) > 1 else ""
        filename = f"reddit_{subreddit}_{post_id}{suffix}{ext}"
        filepath = os.path.join(download_folder, filename)

        if reddit_download_file(media_url, filepath):
            saved += 1

    return 1 if saved > 0 else 0


# =====================================================================
#  REDDIT  - Single post by URL
# =====================================================================

def reddit_parse_post_id(url_or_id):
    if "/" not in url_or_id:
        return url_or_id.strip()
    parts = url_or_id.rstrip("/").split("/")
    try:
        idx = parts.index("comments")
        return parts[idx + 1]
    except (ValueError, IndexError):
        return None


def download_single_reddit_post(url_or_id, download_folder, include_videos=True):
    post_id = reddit_parse_post_id(url_or_id)
    if not post_id:
        print(f"  [X] Could not extract post ID from '{url_or_id}'.")
        return

    api_url = f"https://www.reddit.com/comments/{post_id}.json"
    print(f"\n  [NET] [Reddit] Loading single post: {post_id} ...")

    try:
        response = requests.get(api_url, headers=REDDIT_HEADERS, timeout=15)
        response.raise_for_status()
        data = response.json()
        post = data[0]['data']['children'][0]['data']
        reddit_process_post(post, "Post", download_folder, include_videos)

    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response else 0
        if status == 404:
            print(f"  [X] Post not found (ID: {post_id})")
        else:
            print(f"  [X] HTTP error: {e}")
    except Exception as e:
        print(f"  [X] Error: {e}")


# =====================================================================
#  X / TWITTER  - single post (images, videos, GIFs)
# =====================================================================

def twitter_parse_status_id(url):
    m = re.search(r"status(?:es)?/(\d+)", url or "")
    if m:
        return m.group(1)
    m = re.search(r"^(\d{5,25})$", (url or "").strip())
    return m.group(1) if m else None


def _twitter_media_fxtwitter(status_id):
    """[(kind, url, duration_seconds_or_None)] via api.fxtwitter.com, or None on failure."""
    r = requests.get(f"https://api.fxtwitter.com/status/{status_id}",
                     headers={"User-Agent": REDDIT_HEADERS.get("User-Agent", "Mozilla/5.0")}, timeout=20)
    if r.status_code != 200:
        return None
    media = (r.json().get("tweet") or {}).get("media") or {}
    out = []
    for m in media.get("all") or []:
        kind = m.get("type")
        url = m.get("url")
        if url:
            out.append((kind, url, m.get("duration")))
    return out


def _twitter_media_syndication(status_id):
    """Same result via Twitter's own embed endpoint."""
    import math
    n = (int(status_id) / 1e15) * math.pi
    ip, fp = int(n), n - int(n)
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    def b36(x):
        s = ""
        while x:
            s = digits[x % 36] + s
            x //= 36
        return s or "0"
    frac = ""
    for _ in range(12):
        fp *= 36
        d = int(fp)
        frac += digits[d]
        fp -= d
    token = (b36(ip) + frac).replace("0", "").replace(".", "")
    r = requests.get("https://cdn.syndication.twimg.com/tweet-result",
                     params={"id": status_id, "token": token or "a", "lang": "en"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    if r.status_code != 200:
        return None
    out = []
    for m in r.json().get("mediaDetails") or []:
        if m.get("type") == "photo":
            out.append(("photo", m.get("media_url_https"), None))
        else:
            vs = [v for v in (m.get("video_info") or {}).get("variants", [])
                  if v.get("content_type") == "video/mp4"]
            if vs:
                best = max(vs, key=lambda v: v.get("bitrate", 0))
                dur = ((m.get("video_info") or {}).get("duration_millis") or 0) / 1000.0 or None
                out.append(("gif" if m.get("type") == "animated_gif" else "video", best["url"], dur))
    return out


def download_single_twitter_post(url, download_folder, include_videos=True):
    status_id = twitter_parse_status_id(url)
    if not status_id:
        print(f"  [X] Could not find a post ID in '{url}'.")
        return
    print(f"\n  [NET] [X/Twitter] Loading post {status_id} ...")
    media = None
    for fn in (_twitter_media_fxtwitter, _twitter_media_syndication):
        try:
            media = fn(status_id)
        except Exception as e:
            print(f"  [!] {fn.__name__} failed: {e}")
            media = None
        if media:
            break
    if not media:
        print("  [X] No media found (post deleted, private, or without images/videos).")
        return
    os.makedirs(download_folder, exist_ok=True)
    saved = 0
    for i, (kind, murl, dur) in enumerate(media, 1):
        if kind in ("video", "gif") and not include_videos:
            print("  [>>] Video skipped (videos are switched off).")
            continue
        if kind in ("video", "gif") and MAX_VIDEO_SECONDS and dur and dur > MAX_VIDEO_SECONDS:
            print(f"  [>>] Video too long ({dur:.0f}s) -- skipped.")
            continue
        if kind == "photo":
            base = murl.split("?")[0]
            ext = os.path.splitext(base)[1] or ".jpg"
            dl_url = base + "?name=orig" if "twimg.com" in base else murl
        else:
            ext = ".mp4"
            dl_url = murl
        name = f"twitter_{status_id}_{i}{ext}"
        if reddit_download_file(dl_url, os.path.join(download_folder, name)):
            saved += 1
    print(f"  Done: {saved} file(s) from X/Twitter.")


# =====================================================================
#  REDDIT  - User top posts
# =====================================================================

def download_reddit_user_top(username, max_posts, timeframe, download_folder, include_videos=True):
    api_url = f"https://www.reddit.com/user/{username}/submitted/top.json"
    params  = {"t": timeframe, "limit": min(max_posts, 100)}

    print(f"\n  [NET] [Reddit] Loading top posts from u/{username} ({timeframe}) ...")

    try:
        response = requests.get(api_url, headers=REDDIT_HEADERS,
                                params=params, timeout=15)
        response.raise_for_status()
        data  = response.json()
        posts = data.get('data', {}).get('children', [])

        if not posts:
            print(f"  [!] No posts found for u/{username}.")
            return

        print(f"  Found: {len(posts)} posts")
        downloaded = 0

        for idx, child in enumerate(posts, 1):
            post = child.get('data', {})
            downloaded += reddit_process_post(
                post, f"Post {idx}/{len(posts)}", download_folder, include_videos
            )
            time.sleep(0.5)

        print(f"\n  [OK] Done -- {downloaded} post(s) downloaded.")

    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response else 0
        if status == 403:
            print(f"  [X] Access denied -- u/{username} may be private or suspended.")
        elif status == 404:
            print(f"  [X] User not found: u/{username}")
        else:
            print(f"  [X] HTTP error: {e}")
    except Exception as e:
        print(f"  [X] Error: {e}")


# =====================================================================
#  REDDIT  - Subreddit top posts
# =====================================================================

def download_from_reddit(subreddit, max_posts, download_folder, include_videos=True):
    api_url = f"https://www.reddit.com/r/{subreddit}/top.json"
    params  = {"t": "month", "limit": min(max_posts, 100)}

    print(f"\n  [NET] [Reddit] Loading top posts from r/{subreddit}...")

    try:
        response = requests.get(api_url, headers=REDDIT_HEADERS,
                                params=params, timeout=15)
        response.raise_for_status()
        data  = response.json()
        posts = data.get('data', {}).get('children', [])

        if not posts:
            print("  [!] No posts found or subreddit does not exist.")
            return

        print(f"  Found: {len(posts)} posts")
        downloaded, skipped = 0, 0

        for idx, child in enumerate(posts, 1):
            post   = child.get('data', {})
            result = reddit_process_post(
                post, f"Post {idx}/{len(posts)}", download_folder, include_videos
            )
            if result:
                downloaded += 1
            else:
                skipped += 1
            time.sleep(0.5)

        print(f"\n  [OK] Reddit done -- Downloaded: {downloaded} | Skipped: {skipped}")

    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response else 0
        if status == 403:
            print(f"  [X] Access denied -- r/{subreddit} may be private or quarantined.")
        elif status == 404:
            print(f"  [X] Subreddit not found: r/{subreddit}")
        else:
            print(f"  [X] HTTP error: {e}")
    except Exception as e:
        print(f"  [X] Error: {e}")


# =====================================================================
#  MAIN LOOP
# =====================================================================

def ask_source():
    print("\n  Where do you want to download from?")
    print("  [1] Coomer  (OnlyFans, Fanbox, Patreon, Fansly -- all posts)")
    print("  [2] Coomer  (Single post by URL)")
    print("  [3] Reddit  (Subreddit top posts)")
    print("  [4] Reddit  (Single post by URL/ID)")
    print("  [5] Reddit  (User top posts)")
    while True:
        choice = input("  Choice (1-5): ").strip()
        if choice in ("1", "2", "3", "4", "5"):
            return choice
        print("  [!] Please enter 1, 2, 3, 4 or 5.")


def ask_include_videos():
    val = input("  Include videos? [y/n, default: y]: ").strip().lower()
    return val not in ("n", "no")


def ask_timeframe():
    print("\n  Time range:")
    print("  [1] Today       (day)")
    print("  [2] This week   (week)")
    print("  [3] This month  (month)")
    print("  [4] This year   (year)")
    print("  [5] All time    (all)")
    mapping = {"1": "day", "2": "week", "3": "month", "4": "year", "5": "all"}
    while True:
        choice = input("  Choice [default: 3 / month]: ").strip()
        if not choice:
            return "month"
        if choice in mapping:
            return mapping[choice]
        print("  [!] Please enter 1-5.")


def run_downloader(download_folder):
    print("\n" + "=" * 50)
    print("  DOWNLOAD")
    print("=" * 50)

    os.makedirs(download_folder, exist_ok=True)

    while True:
        source = ask_source()

        if source == "1":
            service = input("  Service (OnlyFans, Fanbox, Patreon, Fansly): ").strip().lower()
            if service == "fansly":
                print("  [i] Fansly requires a numeric ID -- find it in the URL: coomer.st/fansly/user/USER_ID")
            creator_id     = input("  Creator ID / Name: ").strip()
            include_videos = ask_include_videos()
            while True:
                try:
                    val   = input("  How many media files? [default: 20]: ").strip()
                    count = int(val) if val else 20
                    break
                except ValueError:
                    print("  [!] Please enter a number.")
            print(f"  -> Downloading {count} file(s) from {service}/{creator_id}")
            download_from_coomer(service, creator_id, count, download_folder, include_videos)

        elif source == "2":
            print("  Tip: Paste the full post URL, e.g.:")
            print("       https://coomer.st/onlyfans/user/creatorname/post/123456")
            raw = input("  Coomer post URL: ").strip()
            if not raw:
                print("  [!] No input -- skipped.")
            else:
                parsed = coomer_parse_post_url(raw)
                if parsed:
                    svc, cid, pid = parsed
                    print(f"  -> Service: {svc} | Creator: {cid} | Post: {pid}")
                    download_single_coomer_post(svc, cid, pid, download_folder, include_videos=True)
                else:
                    print("  [!] Could not parse URL. Please enter the details manually.")
                    svc = input("  Service (OnlyFans, Fanbox, Patreon, Fansly): ").strip().lower()
                    cid = input("  Creator ID / Name: ").strip()
                    pid = input("  Post ID: ").strip()
                    if svc and cid and pid:
                        download_single_coomer_post(svc, cid, pid, download_folder, include_videos=True)
                    else:
                        print("  [!] Incomplete input -- skipped.")

        elif source == "3":
            subreddit      = input("  Subreddit name (without r/): ").strip()
            include_videos = ask_include_videos()
            while True:
                try:
                    val       = input(f"  How many top posts from r/{subreddit}? [default: 20]: ").strip()
                    max_posts = int(val) if val else 20
                    break
                except ValueError:
                    print("  [!] Please enter a number.")
            print(f"  -> Downloading top {max_posts} post(s) from r/{subreddit}")
            download_from_reddit(subreddit, max_posts, download_folder, include_videos)

        elif source == "4":
            print("  Tip: Enter the full URL or just the post ID.")
            url_or_id = input("  Reddit post URL or ID: ").strip()
            if not url_or_id:
                print("  [!] No input -- skipped.")
            else:
                download_single_reddit_post(url_or_id, download_folder, include_videos=True)

        elif source == "5":
            username = input("  Reddit username (without u/): ").strip()
            if not username:
                print("  [!] No username entered -- skipped.")
            else:
                include_videos = ask_include_videos()
                timeframe      = ask_timeframe()
                while True:
                    try:
                        val       = input(f"  How many top posts from u/{username}? [default: 20]: ").strip()
                        max_posts = int(val) if val else 20
                        break
                    except ValueError:
                        print("  [!] Please enter a number.")
                print(f"  -> Downloading top {max_posts} post(s) from u/{username} ({timeframe})")
                download_reddit_user_top(username, max_posts, timeframe, download_folder, include_videos)

        more = input("\n  Add another source? (y/n): ").strip().lower()
        if more not in ("y", "yes"):
            break
        print()

    total_files = len([
        f for f in os.listdir(download_folder)
        if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".webm"))
    ])
    print(f"\n  [OK] Download complete! {total_files} file(s) in: {download_folder}/")
    return total_files > 0


if __name__ == "__main__":
    DEFAULT_FOLDER = "content"
    os.makedirs(DEFAULT_FOLDER, exist_ok=True)
    print(f"  Saving to: {DEFAULT_FOLDER}/")
    run_downloader(DEFAULT_FOLDER)