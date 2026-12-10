"""File extension to category-folder mapping."""

from pathlib import Path

CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic", ".tiff", ".ico", ".raw"},
    "Videos": {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".flv", ".webm", ".m4v"},
    "Audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".md", ".tex"},
    "Spreadsheets": {".xls", ".xlsx", ".csv", ".ods", ".tsv"},
    "Presentations": {".ppt", ".pptx", ".odp", ".key"},
    "Ebooks": {".epub", ".mobi", ".azw3"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".tgz"},
    "Code": {".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".cs", ".go", ".rs", ".php", ".rb",
             ".html", ".css", ".json", ".xml", ".yml", ".yaml", ".sh", ".sql", ".ipynb"},
    "Installers": {".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".apk", ".iso"},
    "Fonts": {".ttf", ".otf", ".woff", ".woff2"},
}

OTHER = "Other"

_LOOKUP = {ext: cat for cat, exts in CATEGORIES.items() for ext in exts}


def category_for(path: Path) -> str:
    """Return the category folder name for a file, based on its extension."""
    return _LOOKUP.get(path.suffix.lower(), OTHER)
