"""Fetch only the five pinned, public model files. Verify before making visible."""
import hashlib
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

REVISION = "a91318be21aeaf0879874faa161dcb40c68847e9"
ROOT = Path(__file__).resolve().parent / "models" / "smollm2-135m"
BASE = f"https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/resolve/{REVISION}/"
FILES = {
    "config.json": ("8eb740e8bbe4cff95ea7b4588d17a2432deb16e8075bc5828ff7ba9be94d982a", 65536),
    "generation_config.json": ("87b916edaaab66b3899b9d0dd0752727dff6666686da0504d89ae0a6e055a013", 65536),
    "tokenizer.json": ("9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c", 5000000),
    "tokenizer_config.json": ("4ec77d44f62efeb38d7e044a1db318f6a939438425312dfa333b8382dbad98df", 65536),
    "onnx/model_quantized.onnx": ("ecc1a19eece6494e2963cf74f78ace35916e8d0b803168ddd41db00979f18e39", 150000000),
}
for rel, (expected, maximum) in FILES.items():
    dest = ROOT / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        provisional = Path(temp) / "download"
        digest = hashlib.sha256()
        with urlopen(BASE + rel, timeout=45) as source, provisional.open("wb") as out:
            length = 0
            while block := source.read(256 * 1024):
                length += len(block)
                if length > maximum:
                    raise RuntimeError(f"Size limit: {rel}")
                digest.update(block)
                out.write(block)
        if digest.hexdigest() != expected:
            raise RuntimeError(f"SHA-256 mismatch: {rel}")
        shutil.move(provisional, dest)
        print(f"Verified {rel}: {length} bytes")
