"""Temporary public links for Instagram: upload to a private S3-compatible bucket (e.g. Backblaze B2),
hand out a presigned GET URL that expires in 15 minutes, delete afterwards."""
import os, uuid
import boto3
from botocore.config import Config


def _client():
    return boto3.client("s3", endpoint_url=os.environ["S3_ENDPOINT"],
                        aws_access_key_id=os.environ["S3_KEY_ID"], aws_secret_access_key=os.environ["S3_SECRET"],
                        config=Config(signature_version="s3v4"))


class TempLink:
    def __init__(self, path, expires=900):
        self.path, self.expires = path, expires
        self.key = f"tmp/{uuid.uuid4().hex}.mp4"

    def __enter__(self):
        self.s3 = _client()
        self.bucket = os.environ["S3_BUCKET"]
        self.s3.upload_file(self.path, self.bucket, self.key, ExtraArgs={"ContentType": "video/mp4"})
        return self.s3.generate_presigned_url("get_object", Params={"Bucket": self.bucket, "Key": self.key},
                                              ExpiresIn=self.expires)

    def __exit__(self, *exc):
        try:
            self.s3.delete_object(Bucket=self.bucket, Key=self.key)
        except Exception as e:  # never fail a publish because cleanup failed
            print("warning: could not delete temp file", self.key, e)
