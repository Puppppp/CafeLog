import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, unquote

import django
import requests

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mysite.settings")
django.setup()

from blog.models import Post

API_URL = "https://neji.pythonanywhere.com/api_root/Post/"

# Keep True for the first test. This does NOT upload anything.
DRY_RUN = False


def normalize_date(value):
    if not value:
        return None

    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def image_filename(value):
    if not value:
        return ""
    path = urlparse(str(value)).path
    return os.path.basename(unquote(path))


def post_key(post):
    return (
        post.get("author"),
        post.get("title", ""),
        post.get("text", ""),
        normalize_date(post.get("created_date")),
        image_filename(post.get("image")),
    )


def get_online_posts(session):
    url = API_URL
    posts = []

    while url:
        response = session.get(url, timeout=30)
        response.raise_for_status()
        data = response.json()

        if isinstance(data, dict):
            posts.extend(data.get("results", []))
            url = data.get("next")
        else:
            posts.extend(data)
            url = None

    return posts


def main():
    session = requests.Session()

    print("Checking online posts...")
    online_posts = get_online_posts(session)
    existing_keys = {post_key(p) for p in online_posts}

    local_posts = Post.objects.all().order_by("id")

    print("Local posts:", local_posts.count())
    print("Online posts:", len(online_posts))
    print("Mode:", "DRY RUN - no uploads" if DRY_RUN else "LIVE UPLOAD")
    print()

    uploaded = 0
    skipped = 0
    failed = 0

    for post in local_posts:
        image_path = Path(post.image.path)

        local_data = {
            "author": post.author_id,
            "title": post.title,
            "text": post.text,
            "created_date": post.created_date.isoformat(),
        }

        if post.published_date:
            local_data["published_date"] = post.published_date.isoformat()

        local_key = post_key({
            **local_data,
            "image": post.image.name,
        })

        if local_key in existing_keys:
            print(f"SKIP post {post.id}: already online")
            skipped += 1
            continue

        if not image_path.is_file():
            print(f"ERROR post {post.id}: image missing")
            failed += 1
            continue

        if DRY_RUN:
            print(f"WOULD UPLOAD post {post.id}: {post.title}")
            uploaded += 1
            continue

        try:
            with image_path.open("rb") as image_file:
                response = session.post(
                    API_URL,
                    data=local_data,
                    files={
                        "image": (
                            image_path.name,
                            image_file,
                            "application/octet-stream",
                        )
                    },
                    timeout=120,
                )

            if response.status_code not in (200, 201):
                print(
                    f"ERROR post {post.id}: "
                    f"HTTP {response.status_code} - {response.text[:300]}"
                )
                failed += 1
                continue

            existing_keys.add(local_key)
            print(f"UPLOADED post {post.id}: {post.title}")
            uploaded += 1

        except Exception as error:
            print(f"ERROR post {post.id}: {error}")
            failed += 1

    print()
    print("========== SUMMARY ==========")
    print("Uploaded / would upload:", uploaded)
    print("Skipped:", skipped)
    print("Failed:", failed)

    if DRY_RUN:
        print("No online posts were changed.")
        print("If the results look correct, change DRY_RUN to False.")


if __name__ == "__main__":
    main()
