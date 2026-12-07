
import json
import sys
from pathlib import Path
from datetime import datetime

import requests

# Django API address
DJANGO_URL = "http://127.0.0.1:8000/api_root/Post/"

# Project paths
BASE_DIR = Path(__file__).resolve().parent
REPORT_PATH = BASE_DIR / "runs/cafelog/comparison/comparison.json"
PHOTO_DIR = BASE_DIR / "data/cafelog_photos"

def upload_comparison(first_photo, second_photo):
    # Read comparison report
    if not REPORT_PATH.exists():
        print("Comparison report not found. Run compare_photos.py first.")
        return

    with open(REPORT_PATH, "r", encoding="utf-8") as file:
        report = json.load(file)

    # Check that the report matches the requested photos
    if (report["first_photo"] != first_photo or
            report["second_photo"] != second_photo):
        print("The comparison report is for different photos.")
        print("Run compare_photos.py with the correct photo names.")
        return

    # Select actual changes
    changes = [
        result for result in report["results"]
        if result["status"] in ("APPEARED", "DISAPPEARED", "MOVED")
    ]

    if not changes:
        print("No changes detected. Nothing uploaded.")
        return

    # Create a readable description
    descriptions = []

    for change in changes:
        status = change["status"].lower()
        obj = change["object"]
        descriptions.append(f"{status.capitalize()}: {obj}")

    text = (
        f"Changes between {first_photo} and {second_photo}:\n"
        + "\n".join(descriptions)
    )

    # Find the second photo
    photo_path = PHOTO_DIR / f"{second_photo}.jpg"

    if not photo_path.exists():
        print(f"Photo not found: {photo_path}")
        return

    now = datetime.now().astimezone().isoformat()

    data = {
        "author": 1,
        "title": f"CafeLog: {first_photo} to {second_photo}",
        "text": text,
        "created_date": now,
        "published_date": now
    }

    # Upload the photo and comparison information
    with open(photo_path, "rb") as image_file:
        files = {
            "image": (
                photo_path.name,
                image_file,
                "image/jpeg"
            )
        }

        response = requests.post(
            DJANGO_URL,
            data=data,
            files=files,
            timeout=60
        )

    print("\n========== CAFELOG UPLOAD ==========")
    print("Changes detected:", len(changes))
    print("HTTP status:", response.status_code)
    print("Server response:", response.text)

    response.raise_for_status()
    print("\nCafeLog post uploaded successfully!")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python upload_comparison.py first_photo second_photo")
        sys.exit(1)

    upload_comparison(sys.argv[1], sys.argv[2])
