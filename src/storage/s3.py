"""
S3-compatible object storage adapter (MinIO / AWS S3 / local filesystem).
"""
from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class StorageConfig:
    backend: str = "local"  # "local" or "s3"
    local_root: str = "storage/outputs"
    s3_endpoint: str = ""
    s3_bucket: str = "incubrix"
    s3_access_key: str = ""
    s3_secret_key: str = ""


class StorageAdapter:
    """
    Unified storage interface for local filesystem and S3/MinIO.
    """
    def __init__(self, config: Optional[StorageConfig] = None):
        self.config = config or StorageConfig(
            local_root=os.environ.get("STORAGE_DIR", "storage/outputs"),
            backend=os.environ.get("STORAGE_BACKEND", "local")
        )
        if self.config.backend == "local":
            Path(self.config.local_root).mkdir(parents=True, exist_ok=True)

    def store_file(self, local_path: str, key: str) -> str:
        """Store a file and return its access URL/path."""
        if self.config.backend == "local":
            dest = os.path.join(self.config.local_root, key)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(local_path, dest)
            return f"file://{os.path.abspath(dest)}"
        else:
            return self._store_s3(local_path, key)

    def retrieve_file(self, key: str, local_dest: str) -> str:
        """Retrieve a file from storage to local path."""
        if self.config.backend == "local":
            src = os.path.join(self.config.local_root, key)
            shutil.copy2(src, local_dest)
            return local_dest
        else:
            return self._retrieve_s3(key, local_dest)

    def file_exists(self, key: str) -> bool:
        if self.config.backend == "local":
            return os.path.isfile(os.path.join(self.config.local_root, key))
        return False

    def compute_hash(self, filepath: str) -> str:
        """SHA256 hash of file contents — used for source_file_hash verification."""
        sha = hashlib.sha256()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha.update(chunk)
        return sha.hexdigest()

    def _store_s3(self, local_path: str, key: str) -> str:
        try:
            from minio import Minio
            client = Minio(
                self.config.s3_endpoint,
                access_key=self.config.s3_access_key,
                secret_key=self.config.s3_secret_key,
                secure=False
            )
            if not client.bucket_exists(self.config.s3_bucket):
                client.make_bucket(self.config.s3_bucket)
            client.fput_object(self.config.s3_bucket, key, local_path)
            return f"s3://{self.config.s3_bucket}/{key}"
        except ImportError:
            raise RuntimeError("minio package required for S3 storage. pip install minio")

    def _retrieve_s3(self, key: str, local_dest: str) -> str:
        try:
            from minio import Minio
            client = Minio(
                self.config.s3_endpoint,
                access_key=self.config.s3_access_key,
                secret_key=self.config.s3_secret_key,
                secure=False
            )
            client.fget_object(self.config.s3_bucket, key, local_dest)
            return local_dest
        except ImportError:
            raise RuntimeError("minio package required for S3 storage. pip install minio")
