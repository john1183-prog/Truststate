import os
import cloudinary
import cloudinary.uploader
from fastapi import UploadFile

# Configure Cloudinary
# Ensure these environment variables are set in production
cloudinary.config(
  cloud_name = os.getenv('CLOUDINARY_CLOUD_NAME', 'demo'),
  api_key = os.getenv('CLOUDINARY_API_KEY', '12345'),
  api_secret = os.getenv('CLOUDINARY_API_SECRET', '12345')
)

async def upload_image(file: UploadFile) -> str:
    """
    Uploads an image to Cloudinary and returns the secure URL.
    """
    # Cloudinary's upload is synchronous; in a high-traffic app we might use a threadpool.
    # For the MVP, we will read the file and upload directly.
    contents = await file.read()
    response = cloudinary.uploader.upload(contents, folder="trust_estate")
    return response.get("secure_url")

def delete_image(image_url: str) -> bool:
    """
    Delete an uploaded Trust Estate image from Cloudinary.

    Returns False when credentials or a supported Cloudinary URL are unavailable.
    Callers should keep database deletion authoritative and log failed cleanup.
    """
    from urllib.parse import urlparse
    import re

    if not all(os.getenv(key) for key in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")):
        return False

    parsed = urlparse(image_url)
    if parsed.netloc.lower() != f"res.cloudinary.com" or "/image/upload/" not in parsed.path:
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
