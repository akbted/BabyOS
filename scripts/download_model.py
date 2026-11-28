from pathlib import Path

import httpx

BASE_URL = "https://huggingface.co/chayuto/yamnet-mel-int8-tflm/resolve/main/"
FILES = ("yamnet.tflite", "yamnet_class_map.csv")


def main() -> None:
    output = Path("assets/models")
    output.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        for name in FILES:
            response = client.get(BASE_URL + name)
            response.raise_for_status()
            path = output / name
            path.write_bytes(response.content)
            print(f"saved {path} ({len(response.content)} bytes)")


if __name__ == "__main__":
    main()
