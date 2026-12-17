"""Build all Quarto decks (main + extensions), then publish a clean copy to docs/slides."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRESENTATION = ROOT / "presentation"
RENDERED = PRESENTATION / "_render"
PUBLISHED = ROOT / "docs" / "slides"
LOCAL_QUARTO = ROOT / "tools" / "quarto" / "Quarto" / "bin" / "quarto.exe"

quarto = shutil.which("quarto")
if not quarto and LOCAL_QUARTO.exists():
    quarto = str(LOCAL_QUARTO)
if not quarto:
    raise SystemExit("Quarto 1.11+ is required (PATH or tools/quarto/Quarto/bin/quarto.exe)")

subprocess.run([sys.executable, str(PRESENTATION / "scripts" / "build_assets.py")], cwd=ROOT, check=True)
if RENDERED.exists():
    shutil.rmtree(RENDERED)

targets = ["index.qmd"]
if (PRESENTATION / "extensions.qmd").exists():
    targets.append("extensions.qmd")

for target in targets:
    subprocess.run([quarto, "render", str(PRESENTATION / target)], cwd=ROOT, check=True)

for target in targets:
    expected_html = RENDERED / (Path(target).stem + ".html")
    if not expected_html.exists():
        raise SystemExit(f"Quarto did not create {expected_html}")

if PUBLISHED.exists():
    shutil.rmtree(PUBLISHED)
shutil.copytree(RENDERED, PUBLISHED)

# Quarto vendors a few files with trailing spaces. Normalize generated text so
# the committed static artifact passes Git's whitespace gate reproducibly,
# while skipping vendored third-party libraries under *_files/libs (whose
# minified JS may contain \x85 NEL characters inside string literals).
text_suffixes = {".css", ".html", ".js", ".map", ".txt", ".yml"}
for path in PUBLISHED.rglob("*"):
    if not path.is_file() or path.suffix.lower() not in text_suffixes:
        continue
    rel_parts = path.relative_to(PUBLISHED).parts
    if len(rel_parts) >= 2 and rel_parts[0].endswith("_files") and rel_parts[1] == "libs":
        continue
    text = path.read_text(encoding="utf-8")
    lines = [line.rstrip(" \t") for line in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    cleaned = "\n".join(lines) + "\n"
    path.write_text(cleaned, encoding="utf-8", newline="\n")

# Rebuild synced standalone HTML speaker-notes manuals inside docs/slides.
subprocess.run([sys.executable, str(PRESENTATION / "scripts" / "build_handout.py")], cwd=ROOT, check=True)

print(f"published {PUBLISHED / 'index.html'}")
print(f"published {PUBLISHED / '演讲稿与改错详解.html'}")
if (PUBLISHED / "extensions.html").exists():
    print(f"published {PUBLISHED / 'extensions.html'}")
    print(f"published {PUBLISHED / '扩展与改错演讲稿.html'}")
print("static PDFs:")
print("  - docs/slides/index.html?print-pdf -> deliverables/CCWZ-explorable-deck.pdf (43 pages)")
if (PUBLISHED / "extensions.html").exists():
    print("  - docs/slides/extensions.html?print-pdf -> deliverables/CCWZ-extensions-corrections-deck.pdf (32 pages)")
