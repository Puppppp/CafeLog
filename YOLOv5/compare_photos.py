from pathlib import Path
import json
import csv
import sys
import math

COCO_NAMES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus",
    "train", "truck", "boat", "traffic light", "fire hydrant",
    "stop sign", "parking meter", "bench", "bird", "cat", "dog",
    "horse", "sheep", "cow", "elephant", "bear", "zebra",
    "giraffe", "backpack", "umbrella", "handbag", "tie",
    "suitcase", "frisbee", "skis", "snowboard", "sports ball",
    "kite", "baseball bat", "baseball glove", "skateboard",
    "surfboard", "tennis racket", "bottle", "wine glass", "cup",
    "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog",
    "pizza", "donut", "cake", "chair", "couch", "potted plant",
    "bed", "dining table", "toilet", "tv", "laptop", "mouse",
    "remote", "keyboard", "cell phone", "microwave", "oven",
    "toaster", "sink", "refrigerator", "book", "clock", "vase",
    "scissors", "teddy bear", "hair drier", "toothbrush"
]

LABEL_DIR = Path("runs/cafelog/cafe_test/labels")
OUTPUT_DIR = Path("runs/cafelog/comparison")

# Matching settings
MAX_CENTER_DISTANCE = 0.15
MIN_IOU = 0.10
MOVE_THRESHOLD = 0.04


def load_labels(filename):
    path = LABEL_DIR / f"{filename}.txt"

    if not path.exists():
        raise FileNotFoundError(f"Label file not found: {path}")

    objects = []

    for line in path.read_text().splitlines():
        values = line.split()

        if len(values) < 5:
            continue

        class_id = int(float(values[0]))

        if class_id < 0 or class_id >= len(COCO_NAMES):
            continue

        x, y, width, height = map(float, values[1:5])
        confidence = float(values[5]) if len(values) > 5 else None

        objects.append({
            "class_id": class_id,
            "name": COCO_NAMES[class_id],
            "x": x,
            "y": y,
            "width": width,
            "height": height,
            "confidence": confidence
        })

    return objects


def get_box(obj):
    """Convert YOLO center-based coordinates to box corners."""
    x1 = obj["x"] - obj["width"] / 2
    y1 = obj["y"] - obj["height"] / 2
    x2 = obj["x"] + obj["width"] / 2
    y2 = obj["y"] + obj["height"] / 2

    return x1, y1, x2, y2


def calculate_iou(first, second):
    """Calculate Intersection over Union of two bounding boxes."""
    ax1, ay1, ax2, ay2 = get_box(first)
    bx1, by1, bx2, by2 = get_box(second)

    intersection_width = max(0, min(ax2, bx2) - max(ax1, bx1))
    intersection_height = max(0, min(ay2, by2) - max(ay1, by1))
    intersection = intersection_width * intersection_height

    area_a = first["width"] * first["height"]
    area_b = second["width"] * second["height"]

    union = area_a + area_b - intersection

    if union <= 0:
        return 0.0

    return intersection / union


def center_distance(first, second):
    return math.hypot(
        first["x"] - second["x"],
        first["y"] - second["y"]
    )


def compare_objects(first, second):
    candidates = []

    # Find possible matches of the same object category.
    for i, old in enumerate(first):
        for j, new in enumerate(second):

            if old["class_id"] != new["class_id"]:
                continue

            distance = center_distance(old, new)
            iou = calculate_iou(old, new)

            # Accept a possible match if the boxes overlap enough
            # or their centers are sufficiently close.
            if iou >= MIN_IOU or distance <= MAX_CENTER_DISTANCE:

                normalized_distance = min(
                    distance / MAX_CENTER_DISTANCE, 1.0
                )

                # Lower score means a better match.
                score = (
                    0.5 * (1 - iou)
                    + 0.5 * normalized_distance
                )

                candidates.append((score, distance, iou, i, j))

    # Best candidate matches are considered first.
    candidates.sort()

    matched_first = set()
    matched_second = set()
    results = []

    for score, distance, iou, i, j in candidates:

        if i in matched_first or j in matched_second:
            continue

        matched_first.add(i)
        matched_second.add(j)

        old = first[i]
        new = second[j]

        status = (
            "MOVED" if distance >= MOVE_THRESHOLD
            else "UNCHANGED"
        )

        results.append({
            "status": status,
            "object": old["name"],
            "distance": round(distance, 4),
            "iou": round(iou, 4),
            "first_position": [
                round(old["x"], 4), round(old["y"], 4)
            ],
            "second_position": [
                round(new["x"], 4), round(new["y"], 4)
            ],
            "first_confidence": old["confidence"],
            "second_confidence": new["confidence"]
        })

    # Objects in the first photo without a match.
    for i, obj in enumerate(first):
        if i not in matched_first:
            results.append({
                "status": "DISAPPEARED",
                "object": obj["name"],
                "first_position": [
                    round(obj["x"], 4), round(obj["y"], 4)
                ],
                "first_confidence": obj["confidence"]
            })

    # Objects in the second photo without a match.
    for j, obj in enumerate(second):
        if j not in matched_second:
            results.append({
                "status": "APPEARED",
                "object": obj["name"],
                "second_position": [
                    round(obj["x"], 4), round(obj["y"], 4)
                ],
                "second_confidence": obj["confidence"]
            })

    return results


def main():
    if len(sys.argv) != 3:
        print("Usage: python compare_photos.py PHOTO1 PHOTO2")
        return

    first_name, second_name = sys.argv[1], sys.argv[2]

    first = load_labels(first_name)
    second = load_labels(second_name)

    results = compare_objects(first, second)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    report = {
        "first_photo": first_name,
        "second_photo": second_name,
        "first_detection_count": len(first),
        "second_detection_count": len(second),
        "matching_method": "IoU and center-distance matching",
        "max_center_distance": MAX_CENTER_DISTANCE,
        "minimum_iou": MIN_IOU,
        "movement_threshold": MOVE_THRESHOLD,
        "results": results
    }

    json_path = OUTPUT_DIR / "comparison.json"
    csv_path = OUTPUT_DIR / "comparison.csv"

    json_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    with csv_path.open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        fieldnames = [
            "status", "object", "distance", "iou",
            "first_position", "second_position"
        ]

        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for item in results:
            writer.writerow({
                "status": item["status"],
                "object": item["object"],
                "distance": item.get("distance", ""),
                "iou": item.get("iou", ""),
                "first_position": item.get("first_position", ""),
                "second_position": item.get("second_position", "")
            })

    print("\n========== CAFELOG COMPARISON ==========")
    print(f"First photo:  {first_name}")
    print(f"Second photo: {second_name}")
    print(f"Detections:   {len(first)} -> {len(second)}")
    print("Matching:     IoU + center distance")

    for item in results:
        print(
            f"{item['status']:12} {item['object']}"
            f" | IoU: {item.get('iou', '-')}"
            f" | Distance: {item.get('distance', '-')}"
        )

    print("\nReports saved:")
    print(json_path)
    print(csv_path)


if __name__ == "__main__":
    main()
