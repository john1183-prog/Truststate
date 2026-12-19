import os
import cloudinary
import cloudinary.uploader
from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool


MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP",
    "image/gif": lambda data: data.startswith((b"GIF87a", b"GIF89a")),
}


class ImageUploadError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


# Never silently fall back to Cloudinary's demo account.
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True,
)


async def upload_image(file: UploadFile) -> str:
    """Validate and upload a bounded raster image to the configured Cloudinary account."""
    if not all(os.getenv(key) for key in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")):
        raise ImageUploadError(503, "Image uploads are not configured.")

    content_type = (file.content_type or "").lower().split(";", 1)[0].strip()
    validator = ALLOWED_IMAGE_TYPES.get(content_type)
    if validator is None:
        raise ImageUploadError(415, "Unsupported image type. Use JPEG, PNG, WebP, or GIF.")

    contents = await file.read(MAX_IMAGE_SIZE_BYTES + 1)
    if not contents:
        raise ImageUploadError(400, "The uploaded image is empty.")
    if len(contents) > MAX_IMAGE_SIZE_BYTES:
        raise ImageUploadError(413, "Image exceeds the 10 MB upload limit.")
    if not validator(contents):
        raise ImageUploadError(415, "The uploaded file does not match its declared image type.")

    response = await run_in_threadpool(cloudinary.uploader.upload, contents, folder="trust_estate")
    secure_url = response.get("secure_url")
    if not secure_url:
        raise RuntimeError("Cloudinary did not return a secure image URL")
    return secure_url


def delete_image(image_url: str) -> bool:
    """
    Delete an uploaded Trust Estate image from Cloudinary.

    Returns False when credentials or a supported URL from this Cloudinary
    account are unavailable. Database deletion remains authoritative.
    """
    from urllib.parse import urlparse
    import re

    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
    if not cloud_name or not all(os.getenv(key) for key in ("CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")):
        return False

    parsed = urlparse(image_url)
    expected_prefix = f"/{cloud_name}/image/upload/"
    if parsed.netloc.lower() != "res.cloudinary.com" or not parsed.path.startswith(expected_prefix):
        return False

    public_path = parsed.path.split("/image/upload/", 1)[1]
    segments = public_path.split("/")
    if segments and re.fullmatch(r"v[0-9]+", segments[0]):
        segments = segments[1:]
    public_id = "/".join(segments)
    if not public_id:
        return False
    public_id = public_id.rsplit(".", 1)[0]

    response = cloudinary.uploader.destroy(public_id, resource_type="image")
    return response.get("result") in {"ok", "not found"}
