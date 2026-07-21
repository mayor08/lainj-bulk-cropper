"""
download_models.py
--------------------
Downloads the two optional MediaPipe model files that unlock:
  - face_landmarker.task              -> precise face landmarks (makeup, better auto-crop)
  - selfie_multiclass_256x256.tflite  -> faster/cleaner background removal

The app works without these (Haar cascade + GrabCut fallback), but these
give noticeably better quality and speed for high-volume batches.

Run once, with internet access:   python download_models.py
"""

import os
import urllib.request

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")

FILES = {
    "face_landmarker.task":
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
    "selfie_multiclass_256x256.tflite":
        "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite",
}


def main():
    os.makedirs(MODELS_DIR, exist_ok=True)
    for filename, url in FILES.items():
        dest = os.path.join(MODELS_DIR, filename)
        if os.path.exists(dest):
            print(f"[skip] {filename} already present.")
            continue
        print(f"[download] {filename}  <-  {url}")
        try:
            urllib.request.urlretrieve(url, dest)
            print(f"[ok] saved to {dest}")
        except Exception as e:
            print(f"[FAILED] could not download {filename}: {e}")
            print("         The app will still run using its offline fallback for this feature.")
    print("\nDone. Restart the app if it was already running.")


if __name__ == "__main__":
    main()
