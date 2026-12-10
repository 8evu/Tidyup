"""Create a messy demo folder to try TidyUp on.

    python samples/make_messy_folder.py messy_demo
    python -m tidyup organize messy_demo --dry-run

The files are tiny placeholders with realistic names and varied modification dates.
"""

import os
import sys
import time

FILES = [
    "holiday_01.jpg", "holiday_02.jpg", "screenshot 2026-11-03.png", "logo.svg",
    "invoice_october.pdf", "resume.docx", "notes.txt", "thesis_draft.pdf", "README.md",
    "budget.xlsx", "grades.csv", "talk_slides.pptx",
    "lecture_recording.mp4", "birthday.mov",
    "song.mp3", "podcast_ep12.m4a",
    "backup.zip", "project_files.tar.gz", "photos.rar",
    "script.py", "index.html", "data.json", "query.sql",
    "setup.exe", "ubuntu.iso",
    "novel.epub", "OpenSans.ttf",
    "mystery_file", "weird.xyz",
    "movie.mp4.crdownload",  # unfinished download: TidyUp leaves it alone
    ".hidden_config",        # hidden file: TidyUp leaves it alone
]

DAY = 86400


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "messy_demo"
    os.makedirs(target, exist_ok=True)
    now = time.time()
    for i, name in enumerate(FILES):
        path = os.path.join(target, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"placeholder for {name}\n")
        age = (i * 11 % 140) * DAY  # spread over roughly the last 4-5 months
        os.utime(path, (now - age, now - age))
    print(f"Created {len(FILES)} files in {target}/")


if __name__ == "__main__":
    main()
