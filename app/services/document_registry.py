import json
from pathlib import Path
from threading import RLock

class DocumentRegistry:
    """Small JSON metadata registry for this explicitly single-user local app."""
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        try:
            self._documents = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        except (OSError, json.JSONDecodeError):
            self._documents = {}

    def all(self):
        with self._lock: return list(self._documents.values())

    def get(self, document_id):
        with self._lock: return self._documents.get(document_id)

    def contains(self, document_id): return self.get(document_id) is not None

    def add(self, document):
        with self._lock:
            self._documents[document["document_id"]] = document
            self._save()

    def delete(self, document_id):
        with self._lock:
            self._documents.pop(document_id, None)
            self._save()

    def _save(self):
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self._documents, indent=2), encoding="utf-8")
        temp.replace(self.path)
