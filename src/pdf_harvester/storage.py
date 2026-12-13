from __future__ import annotations
import json
import os
from pathlib import Path


class Storage:
    def put(self, local_path: Path, key: str) -> str: ...
    def exists(self, key: str) -> bool: ...
    def get_manifest(self) -> dict: ...
    def save_manifest(self, data: dict) -> None: ...


class LocalStorage(Storage):
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.root / "_manifest.json"

    def put(self, local_path: Path, key: str) -> str:
        dest = self.root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        if local_path.resolve() != dest.resolve():
            os.replace(local_path, dest)
        return f"file://{dest}"

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()

    def get_manifest(self) -> dict:
        if self.manifest_path.exists():
            return json.loads(self.manifest_path.read_text())
        return {"sha256": {}, "count": 0}

    def save_manifest(self, data: dict) -> None:
        data["count"] = len(data.get("sha256", {}))
        self.manifest_path.write_text(json.dumps(data, indent=2))


class S3Storage(Storage):
    """Works with Cloudflare R2, Backblaze B2, AWS S3, MinIO, etc."""

    def __init__(
        self,
        bucket: str,
        endpoint_url: str | None = None,
        key_id: str | None = None,
        app_key: str | None = None,
        region: str | None = None,
    ):
        import boto3
        self.bucket = bucket
        self.manifest_key = "_manifest.json"
        self.s3 = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=key_id or os.environ.get("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=app_key or os.environ.get("AWS_SECRET_ACCESS_KEY"),
            region_name=region or os.environ.get("AWS_REGION", "auto"),
        )

    def put(self, local_path: Path, key: str) -> str:
        self.s3.upload_file(str(local_path), self.bucket, key)
        return f"s3://{self.bucket}/{key}"

    def exists(self, key: str) -> bool:
        try:
            self.s3.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False

    def get_manifest(self) -> dict:
        try:
            obj = self.s3.get_object(Bucket=self.bucket, Key=self.manifest_key)
            return json.loads(obj["Body"].read())
        except Exception:
            return {"sha256": {}, "count": 0}

    def save_manifest(self, data: dict) -> None:
        data["count"] = len(data.get("sha256", {}))
        self.s3.put_object(
            Bucket=self.bucket,
            Key=self.manifest_key,
            Body=json.dumps(data, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
