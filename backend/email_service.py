import os

import httpx


class EmailDeliveryUnavailable(RuntimeError):
    """Raised when the configured email provider cannot deliver a message."""


def is_configured() -> bool:
    return bool(
        os.getenv("RESEND_API_KEY", "").strip()
        and os.getenv("EMAIL_FROM", "").strip()
    )


def build_password_reset_url(token: str) -> str:
    base_url = os.getenv(
        "PUBLIC_APP_URL",
        "https://trustestate-ng.vercel.app",
    ).strip().rstrip("/")
    return f"{base_url}/reset-password?token={token}"


async def send_password_reset_email(recipient: str, reset_url: str) -> None:
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("EMAIL_FROM", "").strip()
    if not api_key or not sender:
        raise EmailDeliveryUnavailable("Password recovery email is not configured")

    html = f"""
    <div style="font-family:Arial,sans-serif;line-height:1.6;color:#171717">
      <h2>Reset your Trust Estate password</h2>
      <p>We received a request to reset the password for your Trust Estate account.</p>
      <p><a href="{reset_url}" style="display:inline-block;padding:12px 18px;background:#C9A84C;color:#0A0A0A;text-decoration:none;font-weight:bold;border-radius:8px">Reset password</a></p>
      <p>This link expires in 30 minutes and can only be used once.</p>
      <p>If you did not request this change, you can ignore this email.</p>
    </div>
    """

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "from": sender,
                    "to": [recipient],
                    "subject": "Reset your Trust Estate password",
                    "html": html,
                },
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise EmailDeliveryUnavailable("Password recovery email could not be delivered") from exc
