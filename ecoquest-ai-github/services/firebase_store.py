"""Unified Database & Media Storage Layer for EcoQuest AI.

Uses Firebase Firestore and Firebase Storage via firebase-admin when credentials
are present, and automatically falls back to a thread-safe local persistent
datastore and local uploads folder so the app works immediately out of the box.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from pathlib import Path
from typing import Any, Callable

from config import Config, UPLOAD_DIR


class EcoDataStore:
    """Repository abstraction over Firebase Firestore/Storage and local JSON/disk fallback."""

    COLLECTIONS = (
        "users",
        "colleges",
        "challenges",
        "submissions",
        "quiz_attempts",
        "reward_redemptions",
    )

    def __init__(
        self,
        db_path: str | None = None,
        upload_dir: Path | None = None,
        credentials_path: str | None = None,
        storage_bucket: str | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.db_path = Path(db_path or Config.LOCAL_DB_PATH)
        self.upload_dir = Path(upload_dir or UPLOAD_DIR)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.credentials_path = credentials_path if credentials_path is not None else Config.FIREBASE_CREDENTIALS_PATH
        self.storage_bucket_name = storage_bucket if storage_bucket is not None else Config.FIREBASE_STORAGE_BUCKET

        self.mode = "local"
        self.firebase_error: str | None = None
        self._firestore = None
        self._bucket = None

        self._init_firebase_or_local()

    def _init_firebase_or_local(self) -> None:
        """Initialize Firebase Admin SDK if credentials exist; otherwise initialize local store."""
        cred_file = Path(self.credentials_path) if self.credentials_path else None
        if cred_file and cred_file.exists():
            try:
                import firebase_admin
                from firebase_admin import credentials, firestore, storage

                if not firebase_admin._apps:
                    cred = credentials.Certificate(str(cred_file))
                    options = {}
                    if self.storage_bucket_name:
                        options["storageBucket"] = self.storage_bucket_name
                    firebase_admin.initialize_app(cred, options or None)

                self._firestore = firestore.client()
                if self.storage_bucket_name:
                    self._bucket = storage.bucket(self.storage_bucket_name)
                self.mode = "firebase"
                return
            except Exception as exc:  # pragma: no cover - depends on external Firebase creds
                self.firebase_error = str(exc)

        self.mode = "local"
        if not self.db_path.exists():
            self._write_local_db({col: {} for col in self.COLLECTIONS})

    def _read_local_db(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            if not self.db_path.exists():
                data = {col: {} for col in self.COLLECTIONS}
                self._write_local_db(data)
                return data
            with self.db_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            for col in self.COLLECTIONS:
                data.setdefault(col, {})
            return data

    def _write_local_db(self, data: dict[str, dict[str, Any]]) -> None:
        with self._lock:
            tmp_path = self.db_path.with_suffix(".tmp")
            with tmp_path.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
            os.replace(tmp_path, self.db_path)

    def get_doc(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        """Retrieve a single document by ID."""
        if self.mode == "firebase" and self._firestore is not None:
            snap = self._firestore.collection(collection).document(doc_id).get()
            return snap.to_dict() if snap.exists else None

        data = self._read_local_db()
        doc = data.get(collection, {}).get(doc_id)
        return dict(doc) if doc is not None else None

    def set_doc(self, collection: str, doc_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Create or overwrite a document by ID."""
        doc = dict(payload)
        doc["id"] = doc_id
        if self.mode == "firebase" and self._firestore is not None:
            self._firestore.collection(collection).document(doc_id).set(doc)
            return doc

        with self._lock:
            data = self._read_local_db()
            data.setdefault(collection, {})[doc_id] = doc
            self._write_local_db(data)
        return dict(doc)

    def update_doc(self, collection: str, doc_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        """Partially update an existing document."""
        if self.mode == "firebase" and self._firestore is not None:
            ref = self._firestore.collection(collection).document(doc_id)
            snap = ref.get()
            if not snap.exists:
                return None
            ref.update(updates)
            return ref.get().to_dict()

        with self._lock:
            data = self._read_local_db()
            col = data.setdefault(collection, {})
            if doc_id not in col:
                return None
            col[doc_id].update(updates)
            self._write_local_db(data)
            return dict(col[doc_id])

    def list_docs(self, collection: str) -> list[dict[str, Any]]:
        """List all documents in a collection."""
        if self.mode == "firebase" and self._firestore is not None:
            return [doc.to_dict() for doc in self._firestore.collection(collection).stream()]

        data = self._read_local_db()
        return [dict(v) for v in data.get(collection, {}).values()]

    def find_one(self, collection: str, predicate: Callable[[dict[str, Any]], bool]) -> dict[str, Any] | None:
        """Return the first document matching a predicate."""
        for doc in self.list_docs(collection):
            if predicate(doc):
                return doc
        return None

    def query_docs(self, collection: str, predicate: Callable[[dict[str, Any]], bool]) -> list[dict[str, Any]]:
        """Return all documents matching a predicate."""
        return [doc for doc in self.list_docs(collection) if predicate(doc)]

    def upload_image(self, image_bytes: bytes, extension: str, folder: str = "submissions") -> dict[str, str]:
        """Store an uploaded proof image in Firebase Storage or local uploads directory."""
        clean_ext = extension.lower().lstrip(".") or "jpg"
        filename = f"{uuid.uuid4().hex}.{clean_ext}"
        object_path = f"{folder}/{filename}"

        if self.mode == "firebase" and self._bucket is not None:
            blob = self._bucket.blob(object_path)
            mime_type = f"image/{'jpeg' if clean_ext == 'jpg' else clean_ext}"
            blob.upload_from_string(image_bytes, content_type=mime_type)
            try:
                blob.make_public()
                url = blob.public_url
            except Exception:
                url = f"/uploads/{filename}"
            return {"storage_backend": "firebase_storage", "path": object_path, "url": url}

        dest = self.upload_dir / filename
        dest.write_bytes(image_bytes)
        return {
            "storage_backend": "local_disk",
            "path": str(dest),
            "url": f"/uploads/{filename}",
        }

    def status(self) -> dict[str, Any]:
        """Return storage and database connection diagnostics."""
        return {
            "database_backend": "Firebase Firestore" if self.mode == "firebase" else "Local Persistent Store (Firestore-compatible)",
            "storage_backend": "Firebase Storage" if self._bucket is not None else "Local Media Storage",
            "mode": self.mode,
            "firebase_configured": self.mode == "firebase",
            "firebase_error": self.firebase_error,
        }
