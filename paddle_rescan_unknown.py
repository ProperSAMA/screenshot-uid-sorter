import argparse
import csv
import re
import shutil
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageOps, ImageEnhance
from paddleocr import PaddleOCR


DEFAULT_KNOWN_UIDS = ("123456789", "987654321", "1234567890")


def longest_common_substring_length(a: str, b: str) -> int:
    if not a or not b:
        return 0
    previous = [0] * (len(b) + 1)
    best = 0
    for i in range(1, len(a) + 1):
        current = [0] * (len(b) + 1)
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                current[j] = previous[j - 1] + 1
                best = max(best, current[j])
        previous = current
    return best


def resolve_uid(text: str, min_overlap: int, known_uids: list[str]) -> tuple[str, int, str]:
    candidates = re.findall(r"\d{4,12}", text)
    if not candidates:
        return "", 0, "no_digits"

    matches: list[tuple[str, int]] = []
    for known in known_uids:
        score = 0
        for candidate in candidates:
            if candidate == known or candidate in known or known in candidate:
                score = max(score, min(len(candidate), len(known)))
            else:
                score = max(score, longest_common_substring_length(candidate, known))
        if score >= min_overlap:
            matches.append((known, score))

    if not matches:
        return "", 0, "no_known_uid_overlap"

    matches.sort(key=lambda item: item[1], reverse=True)
    best_score = matches[0][1]
    best = [item for item in matches if item[1] == best_score]
    if len(best) != 1:
        return "", best_score, "ambiguous_known_uid_overlap"
    return best[0][0], best_score, "matched_known_uid"


def crop_variants(image_path: Path, temp_dir: Path, fast: bool, corner: str) -> list[Path]:
    image = Image.open(image_path).convert("RGB")
    width, height = image.size
    ratios = ((0.50, 0.35),) if fast else (
        (0.50, 0.35),
        (0.65, 0.45),
        (0.80, 0.55),
    )

    variants: list[Path] = []
    for idx, (rw, rh) in enumerate(ratios, start=1):
        crop_width = max(1, int(width * rw))
        crop_height = max(1, int(height * rh))
        if corner == "left-bottom":
            box = (0, height - crop_height, crop_width, height)
        elif corner == "right-bottom":
            box = (width - crop_width, height - crop_height, width, height)
        else:
            raise ValueError(f"Unsupported corner: {corner}")
        crop = image.crop(box)

        modes = ("raw",) if fast else ("raw", "contrast", "invert")
        for mode in modes:
            prepared = crop
            if mode == "contrast":
                prepared = ImageEnhance.Contrast(ImageOps.grayscale(crop)).enhance(2.0).convert("RGB")
            elif mode == "invert":
                prepared = ImageOps.invert(ImageOps.grayscale(crop)).convert("RGB")

            scale = 1 if fast else 2
            prepared = prepared.resize((prepared.width * scale, prepared.height * scale), Image.Resampling.LANCZOS)
            out = temp_dir / f"{image_path.stem}.{corner}.crop{idx}.{mode}.png"
            prepared.save(out)
            variants.append(out)

    return variants


def collect_text(result) -> str:
    texts: list[str] = []
    for item in result:
        data = getattr(item, "json", None)
        if callable(data):
            data = item.json
        if isinstance(item, dict):
            res = item.get("res", item)
            texts.extend(str(x) for x in res.get("rec_texts", []) if x is not None)
            if "rec_text" in res:
                texts.append(str(res["rec_text"]))
        else:
            res = getattr(item, "res", None)
            if isinstance(res, dict):
                texts.extend(str(x) for x in res.get("rec_texts", []) if x is not None)
                if "rec_text" in res:
                    texts.append(str(res["rec_text"]))
            elif hasattr(item, "print"):
                # PaddleOCR result objects are not all plain dicts. The repr still contains rec_texts.
                texts.append(str(item))
    return " ".join(texts)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--unknown-folder", default="未识别")
    parser.add_argument("--log", default="paddle_rescan_log.csv")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--min-overlap", type=int, default=5)
    parser.add_argument("--progress-every", type=int, default=10)
    parser.add_argument("--move", action="store_true")
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--corner", choices=("right-bottom", "left-bottom"), default="right-bottom")
    parser.add_argument("--known-uids", nargs="+", default=list(DEFAULT_KNOWN_UIDS))
    args = parser.parse_args()

    root = Path(args.root).resolve()
    unknown_dir = root / args.unknown_folder
    if not unknown_dir.exists():
        raise FileNotFoundError(f"Unknown folder not found: {unknown_dir}")

    images = sorted(
        path for path in unknown_dir.iterdir()
        if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg"}
    )
    if args.limit > 0:
        images = images[:args.limit]

    print(f"Images: {len(images)}")
    print(f"Mode: {'move' if args.move else 'preview'}")
    sys.stdout.flush()

    ocr = PaddleOCR(
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        engine="paddle",
    )

    rows = []
    with tempfile.TemporaryDirectory(prefix="paddle_uid_ocr_") as tmp:
        temp_dir = Path(tmp)
        for index, image_path in enumerate(images, start=1):
            if index == 1 or index % args.progress_every == 0 or index == len(images):
                percent = index / max(1, len(images)) * 100
                print(f"Progress: {index}/{len(images)} ({percent:.1f}%) {image_path.name}")
                sys.stdout.flush()

            combined_text = ""
            resolved_uid = ""
            match_score = 0
            reason = "not_scanned"
            best_variant = ""

            try:
                for variant in crop_variants(image_path, temp_dir, args.fast, args.corner):
                    result = ocr.predict(str(variant))
                    text = collect_text(result)
                    combined_text = f"{combined_text} {text}".strip()
                    uid, score, resolve_reason = resolve_uid(text, args.min_overlap, args.known_uids)
                    if score > match_score:
                        match_score = score
                    if uid:
                        resolved_uid = uid
                        reason = resolve_reason
                        best_variant = variant.name
                        break
                if not resolved_uid:
                    reason = "no_match"
            except Exception as exc:
                reason = f"error: {exc}"

            action = "preview"
            destination = ""
            if resolved_uid and args.move:
                target_dir = root / resolved_uid
                target_dir.mkdir(exist_ok=True)
                destination_path = target_dir / image_path.name
                if destination_path.exists():
                    destination_path.unlink()
                shutil.move(str(image_path), str(destination_path))
                destination = str(destination_path)
                action = "moved"
            elif not resolved_uid:
                action = "unmatched"

            rows.append({
                "File": image_path.name,
                "ResolvedUid": resolved_uid,
                "MatchScore": match_score,
                "Reason": reason,
                "BestVariant": best_variant,
                "Action": action,
                "Destination": destination,
                "OcrText": combined_text,
            })

    log_path = root / args.log
    with log_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys() if rows else [
            "File", "ResolvedUid", "MatchScore", "Reason", "BestVariant", "Action", "Destination", "OcrText"
        ])
        writer.writeheader()
        writer.writerows(rows)

    summary: dict[str, int] = {}
    for row in rows:
        key = row["ResolvedUid"] or "未匹配"
        summary[key] = summary.get(key, 0) + 1
    print(f"Log: {log_path}")
    for key in sorted(summary):
        print(f"{key}: {summary[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

