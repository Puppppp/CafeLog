import yaml
import requests
from pathlib import Path
from datetime import datetime

DJANGO_URL = "http://127.0.0.1:8000/api_root/Post/"

BASE_DIR = Path(__file__).resolve().parent
DETECTION_DIR = BASE_DIR / "runs/cafelog/cafe_test"
LABEL_DIR = DETECTION_DIR / "labels"
COCO_FILE = BASE_DIR / "data/coco.yaml"

PHOTO_NAMES = [
    "cafe",
    "cafeTable1",
    "cafeTable2",
    "table3",
    "table4"
]

# Load YOLO's COCO class names
with open(COCO_FILE, "r", encoding="utf-8") as f:
    class_names = yaml.safe_load(f)["names"]


def upload_detection(photo_name):
    image_path = DETECTION_DIR / f"{photo_name}.jpg"
    label_path = LABEL_DIR / f"{photo_name}.txt"

    if not image_path.exists():
        print(f"Image not found: {image_path}")
        return

    if not label_path.exists():
        print(f"Labels not found: {label_path}")
        return

    # Read detected object classes
    detected_objects = set()

    with open(label_path, "r", encoding="utf-8") as f:
        for line in f:
            values = line.strip().split()

            if values:
                class_id = int(values[0])
                detected_objects.add(class_names[class_id])

    object_list = sorted(detected_objects)

    if object_list:
        description = (
            "YOLOv5 detected objects:\n"
            + "\n".join(f"- {obj}" for obj in object_list)
        )
    else:
        description = "YOLOv5 did not detect any objects."

    now = datetime.now().astimezone().isoformat()

    data = {
        "author": 1,
        "title": f"YOLO Detection: {photo_name}",
        "text": description,
        "created_date": now,
        "published_date": now
    }

    with open(image_path, "rb") as image_file:
        files = {
            "image": (image_path.name, image_file, "image/jpeg")
        }

        response = requests.post(
            DJANGO_URL,
            data=data,
            files=files,
            timeout=60
        )

    print(f"\n========== {photo_name} ==========")
    print("Detected:", ", ".join(object_list) if object_list else "None")
    print("HTTP status:", response.status_code)
    print("Server response:", response.text)

    response.raise_for_status()


if __name__ == "__main__":
    print("Uploading YOLO detection images to CafeLog...")

    for name in PHOTO_NAMES:
        upload_detection(name)

    print("\nAll detection images uploaded!")
